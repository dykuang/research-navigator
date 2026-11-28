#!/usr/bin/env python3
"""Capture explicit historical research anchors; never restore old science."""
from __future__ import annotations

import argparse
import json
import re

from canvas_opportunity import digest
from rn_core import (ResearchError, SCHEMA_VERSION, atomic_json, load, now, paths,
                     read_json, validate_state, workspace_lock)
from rn_interview import interview_path, read as read_interview
from unified_graph import read_context, unified_graph

SCHEMA = "research-checkpoint-v1"
IDENT = re.compile(r"^CP-[0-9a-f]{64}$")


def directory(root):
    return paths(root)["root"] / "research" / "evolution" / "checkpoints"


def capture(root):
    """Caller holds workspace lock; capture only existing authoritative data."""
    state = load(root)
    validate_state(state, strict=True)
    interview = read_interview(root) if interview_path(root).exists() else None
    context = read_context(root, state)
    # Validate cross-domain references using the same existing projector.
    graph = unified_graph(root)
    if graph["project_revision"] != state["project"]["revision"]:
        raise ResearchError("Research changed during capture")
    return {"state": state, "interview": interview, "context": context}


def _path(root, ident):
    if not isinstance(ident, str) or not IDENT.fullmatch(ident):
        raise ResearchError("Invalid checkpoint identifier")
    return directory(root) / (ident + ".json")


def _read(root, ident, project_id):
    row = read_json(_path(root, ident))
    if (not isinstance(row, dict) or set(row) != {"id", "payload"}
            or row["id"] != ident or not isinstance(row["payload"], dict)
            or "CP-" + digest(row["payload"]) != ident):
        raise ResearchError("Checkpoint content integrity mismatch")
    p = row["payload"]
    if (set(p) != {"schema_version", "project_id", "label", "created_at", "snapshot"}
            or p["schema_version"] != SCHEMA or p["project_id"] != project_id):
        raise ResearchError("Foreign or unsupported checkpoint")
    s = p["snapshot"]
    if (not isinstance(s, dict) or set(s) != {"state", "interview", "context"}
            or s["state"]["project"]["project_id"] != project_id
            or s["context"]["project_id"] != project_id
            or (s["interview"] is not None and s["interview"]["project_id"] != project_id)):
        raise ResearchError("Checkpoint project mismatch")
    validate_state(s["state"], strict=True)
    return row


def summary(row):
    p = row["payload"]
    s = p["snapshot"]
    return {"id": row["id"], "label": p["label"], "created_at": p["created_at"],
            "project_revision": s["state"]["project"]["revision"],
            "interview_revision": s["interview"]["revision"] if s["interview"] else None,
            "context_revision": s["context"]["revision"],
            "item_count": len(s["state"]["items"]),
            "not_a_restore_point": True}


def create(root, label, *, confirmed=False):
    if confirmed is not True or not isinstance(label, str) or not label.strip() or len(label) > 300:
        raise ResearchError("Explicit checkpoint consent and label required")
    with workspace_lock(root):
        data = capture(root)
        project = data["state"]["project"]
        if project["schema_version"] != SCHEMA_VERSION:
            raise ResearchError("Explicit schema migration required")
        payload = {"schema_version": SCHEMA, "project_id": project["project_id"],
                   "label": label.strip(), "created_at": now(), "snapshot": data}
        ident = "CP-" + digest(payload)
        path = _path(root, ident)
        if path.exists():
            return summary(_read(root, ident, project["project_id"]))
        row = {"id": ident, "payload": payload}
        atomic_json(path, row)
        return summary(row)


def read(root, ident):
    project = load(root)["project"]
    return _read(root, ident, project["project_id"])


def list_checkpoints(root):
    project = load(root)["project"]
    return sorted((summary(_read(root, p.stem, project["project_id"]))
                   for p in directory(root).glob("*.json")),
                  key=lambda x: (x["project_revision"], x["created_at"], x["id"]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    a = sub.add_parser("create")
    a.add_argument("--label", required=True)
    a.add_argument("--confirm", action="store_true")
    a = sub.add_parser("show")
    a.add_argument("id")
    a.add_argument("--full", action="store_true", help="Include private historical research data")
    args = p.parse_args()
    try:
        if args.command == "create":
            result = create(args.root, args.label, confirmed=args.confirm)
            from canvas_lifecycle import report_after_mutation
            report_after_mutation(args.root)
        elif args.command == "list":
            result = list_checkpoints(args.root)
        else:
            row = read(args.root, args.id)
            result = row if args.full else summary(row)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ResearchError, OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
