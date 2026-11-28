#!/usr/bin/env python3
"""Project-local draft inbox; only explicit promotion writes canonical science."""
from __future__ import annotations

import argparse
import json
import re
import uuid

from rn_core import (ResearchError, SCHEMA_VERSION, atomic_json, load, new_item,
                     now, paths, read_json, validate_state, workspace_lock, write)

SCHEMA = "research-scratchpad-v1"
ID = re.compile(r"^DRAFT-[0-9a-f]{32}$")
KINDS = ("Idea", "Hypothesis", "ResearchQuestion", "Method")


def inbox_path(root):
    return paths(root)["root"] / "research" / "evolution" / "scratchpad.json"


def bounded(value, name, limit=12000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ResearchError("Invalid " + name)
    return value.strip()


def _state(root):
    s = load(root)
    validate_state(s, strict=True)
    return s


def _writable(s):
    if s["project"]["schema_version"] != SCHEMA_VERSION:
        raise ResearchError("Explicit existing schema migration required before mutation")


def _read(root, s):
    path = inbox_path(root)
    default = {"schema_version": SCHEMA, "project_id": s["project"]["project_id"],
               "revision": 0, "drafts": []}
    if not path.exists():
        return default
    doc = read_json(path)
    if (not isinstance(doc, dict) or set(doc) != set(default)
            or doc["schema_version"] != SCHEMA or doc["project_id"] != default["project_id"]
            or type(doc["revision"]) is not int or doc["revision"] < 0
            or not isinstance(doc["drafts"], list)):
        raise ResearchError("Invalid or foreign scratchpad; inspect backup")
    ids = set()
    for row in doc["drafts"]:
        if (not isinstance(row, dict)
                or set(row) != {"id", "text", "revision", "created_at", "updated_at"}
                or not isinstance(row["id"], str) or not ID.fullmatch(row["id"])
                or row["id"] in ids or type(row["revision"]) is not int or row["revision"] < 1
                or not isinstance(row["created_at"], str) or not isinstance(row["updated_at"], str)):
            raise ResearchError("Invalid or duplicate scratchpad draft")
        bounded(row["text"], "draft")
        ids.add(row["id"])
    return doc


def _promotions(s):
    # Canonical events, not a second sidecar write, are the promotion authority.
    results = {}
    for event in s["events"]:
        if event.get("action") != "scratchpad-promoted":
            continue
        origin = event.get("draft_id")
        if not isinstance(origin, str) or not ID.fullmatch(origin) or origin in results:
            raise ResearchError("Invalid or duplicate canonical draft promotion")
        results[origin] = event["item_id"]
    return results


def _view(doc, s):
    promoted = _promotions(s)
    return {**doc, "drafts": [{**row, "promoted_item_id": promoted.get(row["id"])}
                              for row in doc["drafts"]]}


def inspect(root):
    s = _state(root)
    return _view(_read(root, s), s)


def _find(doc, ident):
    row = next((x for x in doc["drafts"] if x["id"] == ident), None)
    if row is None:
        raise ResearchError("Unknown draft")
    return row


def _check_revision(row, expected):
    if type(expected) is not int or expected != row["revision"]:
        raise ResearchError("Stale draft revision; inspect again")


def add(root, text):
    text = bounded(text, "draft")
    with workspace_lock(root):
        s = _state(root)
        _writable(s)
        doc = _read(root, s)
        stamp = now()
        row = {"id": "DRAFT-" + uuid.uuid4().hex, "text": text,
               "revision": 1, "created_at": stamp, "updated_at": stamp}
        doc["drafts"].append(row)
        doc["revision"] += 1
        atomic_json(inbox_path(root), doc)
        return row


def edit(root, ident, text, *, expected_revision):
    text = bounded(text, "draft")
    with workspace_lock(root):
        s = _state(root)
        _writable(s)
        doc = _read(root, s)
        row = _find(doc, ident)
        _check_revision(row, expected_revision)
        if ident in _promotions(s):
            raise ResearchError("Promoted draft is historical; create a new draft")
        if row["text"] == text:
            return row
        row.update(text=text, revision=row["revision"] + 1, updated_at=now())
        doc["revision"] += 1
        atomic_json(inbox_path(root), doc)
        return row


def discard(root, ident, *, expected_revision, confirmed=False):
    if confirmed is not True:
        raise ResearchError("Explicit draft discard required")
    with workspace_lock(root):
        s = _state(root)
        _writable(s)
        doc = _read(root, s)
        row = _find(doc, ident)
        _check_revision(row, expected_revision)
        if ident in _promotions(s):
            raise ResearchError("Cannot discard a promoted draft or canonical history")
        doc["drafts"].remove(row)
        doc["revision"] += 1
        atomic_json(inbox_path(root), doc)
        return {"discarded": ident, "canonical_state_changed": False}


def promote(root, ident, *, expected_revision, kind, title, module, confirmed=False):
    if confirmed is not True or kind not in KINDS:
        raise ResearchError("Explicit promotion to an allowed unverified candidate required")
    title = bounded(title, "title", 300)
    with workspace_lock(root):
        s = _state(root)
        _writable(s)
        doc = _read(root, s)
        row = _find(doc, ident)
        _check_revision(row, expected_revision)
        previous = _promotions(s).get(ident)
        if previous:
            # Safe recovery after a successful canonical commit; no duplicate.
            existing = next((x for x in s["items"] if x["id"] == previous), None)
            if not existing or (existing["type"], existing["title"], existing["module"]) != (kind, title, module):
                raise ResearchError("Draft already promoted; inspect existing canonical candidate")
            return {"item": existing, "created": False}
        item = new_item(s, kind, title, module, description=row["text"],
                        actor="user", epistemic="hypothesis", review="needs-user-confirmation")
        write(root, s, [{"action": "scratchpad-promoted", "item_id": item["id"],
                         "draft_id": ident, "draft_revision": row["revision"],
                         "actor": "user", "reason": "Explicit candidate promotion; no scientific approval",
                         "after": item}])
    return {"item": item, "created": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    a = sub.add_parser("add")
    a.add_argument("--text", required=True)
    for command in ("edit", "discard", "promote"):
        a = sub.add_parser(command)
        a.add_argument("id")
        a.add_argument("--expected-revision", type=int, required=True)
        if command == "edit":
            a.add_argument("--text", required=True)
        else:
            a.add_argument("--confirm", action="store_true")
        if command == "promote":
            a.add_argument("--type", choices=KINDS, required=True)
            a.add_argument("--title", required=True)
            a.add_argument("--module", default="topic")
    args = p.parse_args()
    try:
        if args.command == "list":
            result = inspect(args.root)
        elif args.command == "add":
            result = add(args.root, args.text)
        elif args.command == "edit":
            result = edit(args.root, args.id, args.text, expected_revision=args.expected_revision)
        elif args.command == "discard":
            result = discard(args.root, args.id, expected_revision=args.expected_revision,
                             confirmed=args.confirm)
        else:
            result = promote(args.root, args.id, expected_revision=args.expected_revision,
                             kind=args.type, title=args.title, module=args.module, confirmed=args.confirm)
            if result["created"]:
                from canvas_lifecycle import report_after_mutation
                report_after_mutation(args.root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ResearchError, OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
