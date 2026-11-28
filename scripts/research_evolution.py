#!/usr/bin/env python3
"""Controlled research evolution; preview first, apply against exact input digest."""
from __future__ import annotations

import argparse
import copy
import json

from canvas_opportunity import digest
from rn_core import (ARCHIVED, ResearchError, item_by_id, load, new_item, now,
                     validate_state, workspace_lock, write)
from research_checkpoint import read as read_checkpoint
from research_diff import impact_preview
from research_scratchpad import bounded

MODES = ("revise", "fallback", "fork", "cherry-pick", "recombine")
REVISABLE = {"ResearchQuestion", "Hypothesis", "Idea", "Method", "ExperimentPath"}
COMPONENTS = {"Idea", "Hypothesis", "Method", "Concept", "ExperimentPath"}
SHARED = {"Baseline", "DatasetOrMaterial", "PriorWork"}
SCOPE = {"ResearchQuestion", "Hypothesis", "Idea", "Method", "ExperimentPath",
         "Experiment", "ResearchBranch", "Claim", "Milestone", "Task", "Decision"}


def _list(value, name):
    if not isinstance(value, list) or any(not isinstance(i, str) or not i for i in value):
        raise ResearchError("Invalid " + name)
    if len(set(value)) != len(value):
        raise ResearchError("Duplicate " + name)
    return sorted(value)


def normalize(spec):
    if not isinstance(spec, dict):
        raise ResearchError("Evolution request must be an object")
    allowed = {"mode", "parents", "checkpoint", "title", "description", "reason",
               "goal", "stop_conditions", "shared_ids", "replace_project_question",
               "new_conditions", "target_route"}
    if set(spec) - allowed:
        raise ResearchError("Unknown evolution request fields")
    mode = spec.get("mode")
    if mode not in MODES:
        raise ResearchError("Unknown evolution mode")
    parents = _list(spec.get("parents", []), "parents")
    if len(parents) != 1 and mode != "recombine":
        raise ResearchError("Operation requires one parent")
    if mode == "recombine" and len(parents) < 2:
        raise ResearchError("Recombine requires at least two distinct routes")
    checkpoint = spec.get("checkpoint")
    if checkpoint is not None and not isinstance(checkpoint, str):
        raise ResearchError("Invalid checkpoint")
    if mode == "fallback" and not checkpoint:
        raise ResearchError("Historical fallback requires a pinned checkpoint")
    if mode in ("revise", "cherry-pick") and checkpoint:
        raise ResearchError("Use current reviewed source for revision/cherry-pick")
    replace = spec.get("replace_project_question", False)
    if type(replace) is not bool or (replace and mode != "revise"):
        raise ResearchError("Core question change requires explicit current revision")
    goal = spec.get("goal", "")
    stops = _list(spec.get("stop_conditions", []), "stop conditions")
    shared = _list(spec.get("shared_ids", []), "shared IDs")
    if mode in ("fork", "recombine"):
        goal = bounded(goal, "branch goal")
        if not stops:
            raise ResearchError("Branch requires explicit stop conditions")
        stops = [bounded(s, "stop condition") for s in stops]
    elif goal or stops or shared:
        raise ResearchError("Branch-only options in non-branch request")
    conditions = spec.get("new_conditions", "")
    if mode == "cherry-pick":
        conditions = bounded(conditions, "new test conditions")
    elif conditions:
        raise ResearchError("new_conditions is for selective revival")
    target = spec.get("target_route")
    if target is not None and (mode != "cherry-pick" or not isinstance(target, str) or not target):
        raise ResearchError("Target route is only supported for selective revival")
    return {"mode": mode, "parents": parents, "checkpoint": checkpoint,
            "target_route": target,
            "title": bounded(spec.get("title"), "title", 300),
            "description": bounded(spec.get("description"), "candidate description"),
            "reason": bounded(spec.get("reason"), "decision rationale"),
            "goal": goal, "stop_conditions": stops, "shared_ids": shared,
            "replace_project_question": replace, "new_conditions": conditions}


def _parent_versions(root, state, spec):
    historical = (read_checkpoint(root, spec["checkpoint"])["payload"]["snapshot"]["state"]
                  if spec["checkpoint"] else state)
    current = [item_by_id(state, i) for i in spec["parents"]]
    pinned = [item_by_id(historical, i) for i in spec["parents"]]
    mode = spec["mode"]
    for old, source in zip(current, pinned):
        if old["type"] != source["type"]:
            raise ResearchError("Historical/current parent type mismatch")
        if mode == "cherry-pick":
            review = old.get("revival")
            if (old["type"] not in COMPONENTS or old["lifecycle_status"] != "under-revival-review"
                    or not review or review["new_conditions"] != spec["new_conditions"]):
                raise ResearchError("Component requires existing scoped revival review and matching new conditions")
        elif old["lifecycle_status"] != "active" or source["lifecycle_status"] != "active":
            raise ResearchError("Archived parent cannot bypass revival review")
        if mode in ("fork", "recombine") and old["type"] != "ResearchBranch":
            raise ResearchError("Fork/recombine parents must be research routes")
        if mode in ("revise", "fallback") and old["type"] not in REVISABLE:
            raise ResearchError("Unsupported revised entity type")
    if spec["replace_project_question"] and (current[0]["type"] != "ResearchQuestion"
            or current[0]["title"] != state["project"]["research_question"]):
        raise ResearchError("Explicit core replacement requires matching current ResearchQuestion title")
    return current, pinned, historical


def _shared(state, historical, spec):
    members = {r["from"] for r in historical["relations"]
               if r["type"] == "member-of" and r["to"] in spec["parents"]}
    for ident in spec["shared_ids"]:
        old = item_by_id(historical, ident)
        live = item_by_id(state, ident)
        if (ident not in members or live["type"] not in SHARED or old["type"] != live["type"]
                or live["lifecycle_status"] != "active" or live["impact_status"] != "current"
                or old["revision"] != live["revision"]):
            raise ResearchError("Shared resource must be an unchanged active source-route member: " + ident)
    return spec["shared_ids"]


def _preview(root, state, spec):
    validate_state(state, strict=True)
    current, pinned, historical = _parent_versions(root, state, spec)
    shared = _shared(state, historical, spec)
    target = None
    if spec["target_route"]:
        route = item_by_id(state, spec["target_route"])
        if (route["type"] != "ResearchBranch" or route["lifecycle_status"] != "active"
                or route["impact_status"] != "current" or route["review_status"] == "rejected"):
            raise ResearchError("Target must be an active, current, non-rejected research route")
        target = {"id": route["id"], "revision": route["revision"], "title": route["title"],
                  "goal": route["branch"]["goal"], "stop_conditions": route["branch"]["stop_conditions"]}
    mode = spec["mode"]
    review = set()
    if mode == "revise":
        review.update(spec["parents"])
        review.update(impact_preview(state, spec["parents"])["potential_review"])
    if spec["replace_project_question"]:
        # Unknown/missing graph links are not evidence of independence.
        review.update(i["id"] for i in state["items"] if i["type"] in SCOPE
                      and i["lifecycle_status"] == "active")
    review = sorted(i["id"] for i in state["items"] if i["id"] in review
                    and i["lifecycle_status"] == "active"
                    and i["type"] not in SHARED | {"Result", "ExperimentRun", "Artifact"})
    anchors = [{"id": a["id"], "type": a["type"], "revision": a["revision"],
                "project_revision": historical["project"]["revision"],
                "content_sha256": digest(a), "checkpoint": spec["checkpoint"],
                "current_revision": b["revision"]} for b, a in zip(current, pinned)]
    # Bind all canonical inputs, including event history and relationship changes.
    approval_digest = digest({"state": state, "request": spec, "anchors": anchors})
    return {"request": spec, "project_revision": state["project"]["revision"],
            "approval_digest": approval_digest, "anchors": anchors,
            "review_candidates": review, "shared_references": shared, "target_route": target,
            "conflicts": [{"id": a["id"], "goal": a.get("branch", {}).get("goal"),
                           "stop_conditions": a.get("branch", {}).get("stop_conditions")}
                          for a in pinned if a["type"] == "ResearchBranch"],
            "candidate_epistemic_status": "hypothesis",
            "candidate_review_status": "needs-user-confirmation",
            "inherits_evidence": False, "execution_approved": False,
            "read_only": True}


def preview(root, spec):
    spec = normalize(spec)
    with workspace_lock(root):
        return _preview(root, load(root), spec)


def apply(root, spec, *, approval_digest, confirmed=False):
    if confirmed is not True:
        raise ResearchError("Actual user approval of exact preview required")
    spec = normalize(spec)
    with workspace_lock(root):
        state = load(root)
        plan = _preview(root, state, spec)
        if approval_digest != plan["approval_digest"]:
            raise ResearchError("Stale or mismatched preview; review again")
        current, pinned, historical = _parent_versions(root, state, spec)
        mode = spec["mode"]
        kind = "ResearchBranch" if mode in ("fork", "recombine") else pinned[0]["type"]
        candidate = new_item(state, kind, spec["title"], pinned[0]["module"],
                             description=spec["description"], actor="user",
                             epistemic="hypothesis", review="needs-user-confirmation",
                             derived_from=pinned[0]["id"] if len(pinned) == 1 else None)
        if kind == "ResearchBranch":
            candidate["branch"] = {"goal": spec["goal"], "stop_conditions": spec["stop_conditions"],
                                   "created_at": now()}
        for anchor in plan["anchors"]:
            state["relations"].append({"from": candidate["id"], "to": anchor["id"],
                                       "type": "derived-from"})
        for ident in plan["shared_references"]:
            state["relations"].append({"from": ident, "to": candidate["id"], "type": "member-of"})
        if plan["target_route"]:
            state["relations"].append({"from": candidate["id"], "to": plan["target_route"]["id"], "type": "member-of"})
        event = {"action": "research-evolution-created", "actor": "user",
                 "item_id": candidate["id"], "reason": spec["reason"],
                 "evolution_mode": mode, "anchors": plan["anchors"],
                 "request": spec, "approval_digest": approval_digest,
                 "after": copy.deepcopy(candidate)}
        events = [event]
        if mode == "cherry-pick":
            old = current[0]
            prior = old["revival"]["original_lifecycle"]
            if prior not in ARCHIVED:
                raise ResearchError("Invalid original archive state")
            old["lifecycle_status"] = prior
            old["revival"] = None
            old["revision"] += 1
            old["updated_at"] = now()
            state["relations"].append({"from": candidate["id"], "to": old["id"], "type": "revives"})
            events.append({"action": "revival-candidate-created", "actor": "user",
                           "item_id": candidate["id"], "reason": spec["reason"],
                           "before": {"parent_id": old["id"], "parent_lifecycle": "under-revival-review"},
                           "after": {"candidate_id": candidate["id"], "parent_lifecycle": prior,
                                     "new_conditions": spec["new_conditions"]}})
        if spec["replace_project_question"]:
            old_question = state["project"]["research_question"]
            state["project"]["research_question"] = spec["title"]
            events.append({"action": "project-updated", "actor": "user", "reason": spec["reason"],
                           "before": {"research_question": old_question},
                           "after": {"research_question": spec["title"]}})
        for ident in plan["review_candidates"]:
            obj = item_by_id(state, ident)
            if obj["impact_status"] != "current":
                continue
            obj["impact_status"] = "needs-review"
            obj["revision"] += 1
            obj["updated_at"] = now()
            events.append({"action": "impact-propagated", "actor": "user", "item_id": ident,
                           "reason": "Explicit evolution scope review: " + candidate["id"],
                           "before": {"impact_status": "current"}, "after": {"impact_status": "needs-review"}})
        write(root, state, events, expected_revision=plan["project_revision"])
        return {"candidate": candidate, "anchors": plan["anchors"],
                "shared_references": plan["shared_references"],
                "review_candidates": plan["review_candidates"], "project_revision": state["project"]["revision"],
                "execution_approved": False}


def compare_routes(root, route_ids):
    ids = _list(route_ids, "routes")
    if len(ids) < 2:
        raise ResearchError("Compare at least two research routes")
    state = load(root)
    validate_state(state, strict=True)
    routes = [item_by_id(state, ident) for ident in ids]
    if any(r["type"] != "ResearchBranch" for r in routes):
        raise ResearchError("Compare only research routes")
    members = {i: {r["from"] for r in state["relations"] if r["type"] == "member-of" and r["to"] == i}
               for i in ids}
    common = set.intersection(*members.values())
    return {"project_revision": state["project"]["revision"], "shared_members": sorted(common),
            "routes": [{"id": r["id"], "title": r["title"], "goal": r["branch"]["goal"],
                        "stop_conditions": r["branch"]["stop_conditions"],
                        "lifecycle_status": r["lifecycle_status"], "impact_status": r["impact_status"],
                        "members": [item_by_id(state, i) for i in sorted(members[r["id"]])],
                        "exclusive_members": sorted(members[r["id"]] - common)} for r in routes],
            "read_only": True, "warning": "Recorded membership is not comparable experimental evidence."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("preview", "apply"):
        a = sub.add_parser(name)
        a.add_argument("--request-json", required=True)
        if name == "apply":
            a.add_argument("--approval-digest", required=True)
            a.add_argument("--confirm", action="store_true")
    a = sub.add_parser("compare")
    a.add_argument("--route", action="append", required=True)
    args = p.parse_args()
    try:
        if args.command == "compare":
            result = compare_routes(args.root, args.route)
        elif args.command == "preview":
            result = preview(args.root, json.loads(args.request_json))
        else:
            result = apply(args.root, json.loads(args.request_json),
                           approval_digest=args.approval_digest, confirmed=args.confirm)
            from canvas_lifecycle import report_after_mutation
            report_after_mutation(args.root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ResearchError, OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
