#!/usr/bin/env python3
"""Permission-aware lifecycle of a derived Research Canvas; no science writes."""
from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
import re

from rn_core import ResearchError, atomic_json, load, now, paths, read_json, workspace_lock
from canvas_views import load_views
from canvas_opportunity import digest, opportunity
from unified_graph import unified_graph

SCHEMA = "canvas-lifecycle-v1"
DECISIONS = {"not-proposed", "proposed", "deferred", "declined", "accepted"}
HEX = re.compile(r"^[0-9a-f]{64}$")


def registry_path(root):
    return paths(root)["root"] / "research" / "canvas" / "lifecycle.json"


def canvas_path(root):
    return registry_path(root).with_name("unified.html")


def initial(project_id):
    return {"schema_version": SCHEMA, "project_id": project_id,
            "decision": "not-proposed", "suggestion_preference": "ask",
            "update_policy": "manual", "last_offered": None,
            "last_built": None, "last_failure": None}


def is_digest(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def valid_watermark(value):
    return (isinstance(value, dict)
            and set(value) == {"project_revision", "interview_revision",
                               "context_revision", "graph_sha256", "views_sha256"}
            and type(value["project_revision"]) is int
            and value["project_revision"] >= 0
            and (value["interview_revision"] is None or
                 type(value["interview_revision"]) is int and value["interview_revision"] >= 0)
            and type(value["context_revision"]) is int and value["context_revision"] >= 0
            and is_digest(value["graph_sha256"]) and is_digest(value["views_sha256"]))


def registry(root, project_id):
    path = registry_path(root)
    default = initial(project_id)
    if not path.exists():
        return default
    data = read_json(path)
    if (not isinstance(data, dict) or set(data) != set(default)
            or data["schema_version"] != SCHEMA or data["project_id"] != project_id
            or data["decision"] not in DECISIONS
            or data["suggestion_preference"] not in ("ask", "never")
            or data["update_policy"] not in ("manual", "on-change")
            or (data["last_offered"] is not None and not is_digest(data["last_offered"]))):
        raise ResearchError("Invalid or foreign canvas lifecycle registry; inspect/backup, do not overwrite")
    if data["update_policy"] == "on-change" and data["decision"] != "accepted":
        raise ResearchError("Canvas update policy without initial authorization")
    built = data["last_built"]
    if built is not None and (not isinstance(built, dict)
            or set(built) != {"watermark", "artifact_sha256", "generated_at"}
            or not valid_watermark(built["watermark"])
            or not is_digest(built["artifact_sha256"])
            or not isinstance(built["generated_at"], str)):
        raise ResearchError("Invalid canvas snapshot record")
    failure = data["last_failure"]
    if failure is not None and (not isinstance(failure, dict)
            or set(failure) != {"watermark", "at", "error"}
            or not valid_watermark(failure["watermark"])
            or not isinstance(failure["at"], str) or not isinstance(failure["error"], str)):
        raise ResearchError("Invalid canvas failure record")
    return data


def watermark(graph, views):
    return {"project_revision": graph["project_revision"],
            "interview_revision": graph["interview"]["revision"],
            "context_revision": graph["context_revision"],
            "graph_sha256": digest(graph), "views_sha256": digest(views)}


def inputs(root):
    graph = unified_graph(root)
    views = load_views(root)
    if views["project_id"] != graph["project_id"]:
        raise ResearchError("Canvas inputs are from different projects")
    return graph, watermark(graph, views)


class SnapshotParser(HTMLParser):
    """Extract only the two existing application/json payloads."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.current = None
        self.values = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        ident = attrs.get("id")
        if tag == "script" and ident in ("rn-graph", "rn-views"):
            if ident in self.values or attrs.get("type") != "application/json":
                raise ValueError("Invalid snapshot payload")
            self.current = ident
            self.values[ident] = ""

    def handle_data(self, data):
        if self.current:
            self.values[self.current] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.current = None


def _snapshot_payload(path, project_id, schema):
    """Verify an intact recognized offline export, not just file existence."""
    try:
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        if not text.rstrip().endswith("</html>") or '<div id="app">' not in text:
            return None
        parser = SnapshotParser()
        parser.feed(text)
        parser.close()
        graph = json.loads(parser.values["rn-graph"])
        views = json.loads(parser.values["rn-views"])
        if (graph["project_id"] != project_id or views["project_id"] != project_id
                or graph["schema_version"] != schema
                or views["schema_version"] != "canvas-views-v1"
                or not isinstance(graph["nodes"], list)
                or not isinstance(graph["edges"], list)
                or not isinstance(views["views"], dict)):
            return None
        return raw, graph, views
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def snapshot(root, project_id):
    """Return verified embedded inputs and byte hash, or None for unusable HTML."""
    import hashlib
    payload = _snapshot_payload(canvas_path(root), project_id, "unified-research-graph-v1")
    if payload is None:
        return None
    raw, graph, views = payload
    try:
        mark = watermark(graph, views)
        if not valid_watermark(mark):
            return None
        return {"watermark": mark, "artifact_sha256": hashlib.sha256(raw).hexdigest()}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def classic_snapshot_exists(root, project_id):
    return _snapshot_payload(canvas_path(root).with_name("index.html"),
                             project_id, "graph-v1") is not None


def inspect(root):
    graph, mark = inputs(root)
    data = registry(root, graph["project_id"])
    artifact = snapshot(root, graph["project_id"])
    legacy_classic = classic_snapshot_exists(root, graph["project_id"])
    built = data["last_built"]
    failure = data["last_failure"]
    if (built and artifact and artifact["watermark"] == mark
            and built["watermark"] == mark
            and artifact["artifact_sha256"] == built["artifact_sha256"]):
        freshness = "fresh"
    elif failure and failure["watermark"] == mark:
        freshness = "regeneration-failed"
    elif artifact:
        freshness = "stale" if built else "legacy-untracked"
    elif built or canvas_path(root).exists():
        freshness = "stale"
    elif legacy_classic:
        freshness = "legacy-classic-only"
    else:
        freshness = "not-generated"
    preview = opportunity(graph)
    preview["should_offer"] = bool(
        preview["eligible"] and data["suggestion_preference"] == "ask"
        and data["decision"] not in ("accepted", "proposed")
        and not artifact and not built
        and not legacy_classic
        and data["last_offered"] != preview["structure"])
    return {"project_id": graph["project_id"], "watermark": mark,
            "lifecycle": data, "freshness": freshness, "preview": preview,
            "canvas_path": str(canvas_path(root)), "usable_snapshot": artifact is not None,
            "usable_classic_snapshot": legacy_classic,
            "browser_refreshed": False, "browser_refresh_known": False,
            "message": "Offline HTML is a snapshot; reload after verified regeneration."}


def record_offer(root, structure):
    with workspace_lock(root):
        status = inspect(root)
        if not status["preview"]["should_offer"] or structure != status["preview"]["structure"]:
            raise ResearchError("Offer no longer eligible; preview again")
        data = status["lifecycle"]
        data["decision"] = "proposed"
        data["last_offered"] = structure
        atomic_json(registry_path(root), data)
        return inspect(root)


def decide(root, choice, *, confirmed=False, structure=None):
    if not confirmed:
        raise ResearchError("Actual user confirmation required")
    with workspace_lock(root):
        status = inspect(root)
        data = status["lifecycle"]
        if choice == "defer":
            if data["decision"] != "proposed" or structure != data["last_offered"]:
                raise ResearchError("Defer requires the pending offer fingerprint")
            data["decision"] = "deferred"
        elif choice == "never":
            data["suggestion_preference"] = "never"
            if data["decision"] != "accepted":
                data["decision"] = "declined"
        elif choice == "ask":
            if data["suggestion_preference"] == "never":
                data["last_offered"] = None
            data["suggestion_preference"] = "ask"
            if data["decision"] == "declined":
                data["decision"] = "not-proposed"
        elif choice in ("manual", "on-change"):
            if choice == "on-change" and (data["decision"] != "accepted" or not data["last_built"]):
                raise ResearchError("Generate a verified initial snapshot before enabling updates")
            data["update_policy"] = choice
        else:
            raise ResearchError("Unknown canvas decision")
        atomic_json(registry_path(root), data)
        return inspect(root)


def _generate_locked(root, status, *, explicit):
    data = status["lifecycle"]
    if not explicit and data["update_policy"] != "on-change":
        return status
    if status["freshness"] == "fresh":
        return {**status, "rebuilt": False}
    if not explicit and status["freshness"] == "regeneration-failed":
        return status
    data["decision"] = "accepted"
    # Persist actual consent before attempting a build; never infer approval
    # from a preexisting HTML or from a successful research write.
    atomic_json(registry_path(root), data)
    expected = status["watermark"]
    try:
        from build_dashboard import build
        build(root, require_unified=True)
        artifact = snapshot(root, status["project_id"])
        _, current = inputs(root)
        if not artifact or artifact["watermark"] != expected or current != expected:
            raise ResearchError("Unified output missing, invalid, or inputs changed during build")
        data["last_built"] = {**artifact, "generated_at": now()}
        data["last_failure"] = None
    except Exception as exc:
        # This is a derived-output boundary. Research mutations are already
        # committed; never roll them back or report generation as successful.
        data["last_failure"] = {"watermark": expected, "at": now(),
                                "error": str(exc)[:1000]}
    atomic_json(registry_path(root), data)
    result = inspect(root)
    result["rebuilt"] = result["freshness"] == "fresh" and data["last_failure"] is None
    return result


def generate(root, *, confirmed=False):
    if not confirmed:
        raise ResearchError("Actual user authorization required to generate/refresh")
    with workspace_lock(root):
        return _generate_locked(root, inspect(root), explicit=True)


def checkpoint(root):
    """Call only after a committed mutation; no polling or background task."""
    with workspace_lock(root):
        status = inspect(root)
        return _generate_locked(root, status, explicit=False)


def report_after_mutation(root):
    """Synchronous derived-output hook for successful CLI mutations only.

    Preserve legacy JSON stdout and exit codes. No authorization is inferred
    from a missing registry. Report a separate stderr record on stale/failure
    or an actual rebuild; never roll back or disguise the committed operation.
    """
    import sys
    try:
        if not registry_path(root).exists():
            return
        status = checkpoint(root)
        if (not status.get("rebuilt", False) and status["freshness"] not in
                ("stale", "regeneration-failed", "legacy-untracked", "legacy-classic-only")):
            return
        report = {"freshness": status["freshness"], "rebuilt": status.get("rebuilt", False),
                  "canvas_path": status["canvas_path"], "watermark": status["watermark"],
                  "mutation_committed": True, "browser_refresh_known": False,
                  "message": status["message"]}
        if status["freshness"] == "regeneration-failed":
            report["failure"] = status["lifecycle"]["last_failure"]
    except Exception as exc:
        report = {"freshness": "regeneration-failed", "mutation_committed": True,
                  "error": str(exc)[:1000], "browser_refresh_known": False}
    print("Canvas lifecycle: " + json.dumps(report, ensure_ascii=True), file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "preview", "checkpoint"):
        sub.add_parser(name)
    offer = sub.add_parser("offer")
    offer.add_argument("--structure", required=True)
    decision = sub.add_parser("decide")
    decision.add_argument("choice", choices=("defer", "never", "ask", "manual", "on-change"))
    decision.add_argument("--structure")
    decision.add_argument("--confirm", action="store_true")
    for name in ("generate", "refresh"):
        sub.add_parser(name).add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    try:
        if args.command in ("status", "preview"):
            result = inspect(args.root)
        elif args.command == "offer":
            result = record_offer(args.root, args.structure)
        elif args.command == "decide":
            result = decide(args.root, args.choice, confirmed=args.confirm, structure=args.structure)
        elif args.command == "checkpoint":
            result = checkpoint(args.root)
        else:
            result = generate(args.root, confirmed=args.confirm)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.command in ("generate", "refresh") and result["freshness"] != "fresh":
            raise SystemExit(2)
    except (ResearchError, ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
