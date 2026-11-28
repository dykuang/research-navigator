#!/usr/bin/env python3
"""Deterministic semantic-field comparison, not inferred scientific validity."""
from __future__ import annotations

import argparse
import json

from canvas_opportunity import digest
from rn_core import ResearchError, dependents, load, workspace_lock
from research_checkpoint import capture, read as read_checkpoint

# Mechanical timestamps and revision counters are not scientific changes.
IGNORED = {"revision", "updated_at", "created_at"}


def fields(before, after):
    return {k: {"before": before.get(k), "after": after.get(k)}
            for k in sorted((set(before) | set(after)) - IGNORED)
            if before.get(k) != after.get(k)}


def collection(before, after, key="id"):
    a = {row[key]: row for row in before}
    b = {row[key]: row for row in after}
    return {"added": sorted(b.keys() - a.keys()), "removed": sorted(a.keys() - b.keys()),
            "changed": {i: d for i in sorted(a.keys() & b.keys())
                        if (d := fields(a[i], b[i]))}}


def relation_key(r):
    return (r["from"], r["type"], r["to"])


def impact_preview(state, roots):
    """Known recorded forward dependencies only; never writes review status."""
    items = {i["id"] for i in state["items"]}
    sources = {i["id"] for i in state["sources"]}
    roots = set(roots)
    if not roots <= items | sources:
        raise ResearchError("Impact roots must be known current scientific IDs")
    seen = set(roots)
    queue = sorted(roots)
    while queue:
        current = queue.pop(0)
        for nxt in sorted(dependents(state, current)):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return {"roots": sorted(roots), "potential_review": sorted((seen - roots) & items),
            "not_reached": sorted(items - seen), "automatic_status_change": False,
            "warning": "Recorded dependency traversal only; not proof of scientific invalidity or independence."}


def compare(before, after):
    a, b = before["state"], after["state"]
    if a["project"]["project_id"] != b["project"]["project_id"]:
        raise ResearchError("Cannot compare different projects")
    changes = {k: collection(a[k], b[k]) for k in
               ("items", "sources", "evidence_links", "session_refs")}
    project = fields(a["project"], b["project"])
    old_edges = {relation_key(r) for r in a["relations"]}
    new_edges = {relation_key(r) for r in b["relations"]}
    edges = {"added": sorted(new_edges - old_edges), "removed": sorted(old_edges - new_edges)}
    # Review changed endpoints and changed items/sources. Do not mark shared
    # upstream prerequisites invalid merely because one branch was edited.
    roots = set(changes["items"]["changed"]) | set(changes["sources"]["changed"])
    removed = set(changes["items"]["removed"]) | set(changes["sources"]["removed"])
    roots.update(x for x, _, _ in edges["removed"])
    roots.update(x for x, _, _ in edges["added"])
    current_ids = {x["id"] for x in b["items"] + b["sources"]}
    preview = impact_preview(b, roots & current_ids)
    if removed:
        old_impact = impact_preview(a, removed)
        preview["historical_dependents"] = sorted(set(old_impact["potential_review"]) & current_ids)
    interview_before, interview_after = before["interview"], after["interview"]
    interview = collection((interview_before or {}).get("questions", []),
                           (interview_after or {}).get("questions", []))
    # An entirely different interview can reuse question IDs. Do not conflate.
    if (interview_before and interview_after
            and interview_before["interview_id"] != interview_after["interview_id"]):
        interview = {"replaced_interview": True,
                     "before_id": interview_before["interview_id"],
                     "after_id": interview_after["interview_id"]}
    return {"from_revision": a["project"]["revision"], "to_revision": b["project"]["revision"],
            "project": project, **changes, "relations": edges,
            "interview_questions": interview,
            "interview_metadata": fields({k:v for k,v in (interview_before or {}).items() if k != "questions"},
                                         {k:v for k,v in (interview_after or {}).items() if k != "questions"}),
            "context_links": collection(before["context"]["links"], after["context"]["links"]),
            "impact": preview,
            "scope_review_required": "research_question" in project,
            "scope_warning": ("Project question changed; explicit scope review is required. "
                              "Missing links do not prove unrelatedness."),
            "comparison_digest": digest({"before": before, "after": after}),
            "read_only": True}


def preview(root, from_id, to_id=None):
    with workspace_lock(root):
        before = read_checkpoint(root, from_id)["payload"]["snapshot"]
        after = (read_checkpoint(root, to_id)["payload"]["snapshot"]
                 if to_id else capture(root))
        return compare(before, after)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    p.add_argument("--from-checkpoint", required=True)
    p.add_argument("--to-checkpoint", help="Omit to compare against current committed research")
    a = p.parse_args()
    try:
        print(json.dumps(preview(a.root, a.from_checkpoint, a.to_checkpoint),
                         ensure_ascii=False, indent=2))
    except (ResearchError, OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
