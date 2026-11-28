#!/usr/bin/env python3
"""Presentation-only focus and evolution summary; no scientific write authority."""
from __future__ import annotations

import argparse
import json

from rn_core import (ResearchError, SCHEMA_VERSION, atomic_json, item_by_id, load,
                     paths, read_json, validate_state, workspace_lock)

SCHEMA = "research-focus-v1"


def focus_path(root):
    return paths(root)["root"] / "research" / "evolution" / "focus.json"


def read_focus(root, state):
    project_id = state["project"]["project_id"]
    default = {"schema_version": SCHEMA, "project_id": project_id,
               "revision": 0, "route_id": None}
    path = focus_path(root)
    if not path.exists():
        return default
    doc = read_json(path)
    if (not isinstance(doc, dict) or set(doc) != set(default)
            or doc["schema_version"] != SCHEMA or doc["project_id"] != project_id
            or type(doc["revision"]) is not int or doc["revision"] < 0
            or (doc["route_id"] is not None and not isinstance(doc["route_id"], str))):
        raise ResearchError("Invalid or foreign research focus")
    return doc


def set_focus(root, route_id, *, expected_revision, confirmed=False):
    if confirmed is not True:
        raise ResearchError("Explicit choice of work focus required")
    with workspace_lock(root):
        state = load(root)
        validate_state(state, strict=True)
        if state["project"]["schema_version"] != SCHEMA_VERSION:
            raise ResearchError("Explicit existing schema migration required")
        doc = read_focus(root, state)
        if type(expected_revision) is not int or doc["revision"] != expected_revision:
            raise ResearchError("Stale focus selection; inspect again")
        if route_id is not None:
            route = item_by_id(state, route_id)
            if (route["type"] != "ResearchBranch" or route["lifecycle_status"] != "active"
                    or route["review_status"] == "rejected"):
                raise ResearchError("Focus must be an active non-rejected research route")
        if doc["route_id"] != route_id:
            doc["route_id"] = route_id
            doc["revision"] += 1
            atomic_json(focus_path(root), doc)
        return doc


def summary(root, state=None):
    """Optional display data; malformed sidecars do not block science tools.

    Never include scratchpad text or full historical snapshots in Canvas.
    """
    state = state if state is not None else load(root)
    by_id = {i["id"]: i for i in state["items"]}
    warnings = []
    try:
        focus = read_focus(root, state)
    except (ResearchError, OSError, ValueError, KeyError, TypeError):
        focus = None
        warnings.append("Focus metadata unavailable; inspect project-local file")
    route = by_id.get(focus["route_id"]) if focus else None
    usable = bool(route and route["type"] == "ResearchBranch"
                  and route["lifecycle_status"] == "active" and route["review_status"] != "rejected")
    if focus and focus["route_id"] is not None and not usable:
        warnings.append("Previous focus is no longer active; choose another route")
    try:
        from research_checkpoint import list_checkpoints
        checkpoints = list_checkpoints(root)
    except (ResearchError, OSError, ValueError, KeyError, TypeError):
        checkpoints = []
        warnings.append("Checkpoint index unavailable; inspect checkpoint integrity")
    # A display-only count avoids exposing unpromoted private draft content.
    try:
        from research_scratchpad import inspect
        drafts = inspect(root)["drafts"]
        draft_count = sum(row["promoted_item_id"] is None for row in drafts)
    except (ResearchError, OSError, ValueError, KeyError, TypeError):
        draft_count = None
        warnings.append("Scratchpad metadata unavailable")
    lineage = []
    for event in state["events"]:
        if event.get("action") != "research-evolution-created":
            continue
        lineage.append({"event_id": event["event_id"], "candidate_id": event["item_id"],
                        "mode": event.get("evolution_mode"), "anchors": event.get("anchors", []),
                        "reason": event.get("reason"), "timestamp": event.get("timestamp"),
                        "target_route": (event.get("request") or {}).get("target_route")})
    return {"focus": focus, "active_focus_id": route["id"] if usable else None,
            "draft_count": draft_count, "checkpoints": checkpoints,
            "lineage": lineage, "warnings": warnings,
            "presentation_only": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    a = sub.add_parser("focus")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--route")
    g.add_argument("--clear", action="store_true")
    a.add_argument("--expected-revision", type=int, required=True)
    a.add_argument("--confirm", action="store_true")
    args = p.parse_args()
    try:
        if args.command == "focus":
            set_focus(args.root, args.route, expected_revision=args.expected_revision,
                      confirmed=args.confirm)
            from canvas_lifecycle import report_after_mutation
            report_after_mutation(args.root)
        print(json.dumps(summary(args.root), ensure_ascii=False, indent=2))
    except (ResearchError, OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
