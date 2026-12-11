"""Presentation-only hierarchical research workspace. No scientific writes."""
from __future__ import annotations
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from rn_core import ResearchError, atomic_json, load, paths, read_json, workspace_lock

SCHEMA = "hierarchy-v1"
MAX_ROWS = 20000
MAX_DEPTH = 64
GROUP = re.compile(r"group:[a-f0-9]{32}")
REF = re.compile(r"ref:[a-f0-9]{32}")

def registry_path(root):
    return paths(root)["root"] / "research" / "workspace" / "hierarchy.json"

def empty(project_id):
    return dict(schema_version=SCHEMA, project_id=project_id, revision=0,
                containers={}, parents={}, references={})

def validate(doc, graph):
    def require(ok, msg):
        if not ok:
            raise ResearchError(msg)
    require(isinstance(doc, dict) and set(doc) == set(empty(None)), "Invalid hierarchy fields")
    require(doc["schema_version"] == SCHEMA and doc["project_id"] == graph["project_id"], "Hierarchy schema/project mismatch")
    require(type(doc["revision"]) is int and doc["revision"] >= 0, "Invalid hierarchy revision")
    groups, parents, refs = (doc[k] for k in ("containers", "parents", "references"))
    require(all(isinstance(x, dict) for x in (groups, parents, refs)), "Invalid hierarchy collections")
    require(sum(map(len, (groups, parents, refs))) <= MAX_ROWS, "Hierarchy too large")
    canonical = {n["id"] for n in graph["nodes"]}
    for ident, label in groups.items():
        require(isinstance(ident, str) and GROUP.fullmatch(ident) and ident not in canonical, "Invalid group ID")
        require(isinstance(label, str) and 0 < len(label.strip()) <= 200, "Invalid group title")
    owners = canonical | set(groups)
    def valid_parent(p):
        return p is None or (isinstance(p, str) and p in owners)
    for ident, parent in parents.items():
        require(ident in owners and valid_parent(parent), "Unknown hierarchy owner or parent")
    for ident, ref in refs.items():
        require(isinstance(ident, str) and REF.fullmatch(ident) and ident not in owners, "Invalid reference ID")
        require(isinstance(ref, dict) and set(ref) == {"target", "parent"}, "Invalid reference row")
        require(isinstance(ref["target"], str) and ref["target"] in canonical and valid_parent(ref["parent"]), "Dangling reference")
    for ident in owners:
        seen = {ident}
        parent = parents.get(ident)
        while parent is not None:
            require(parent not in seen, "Containment cycle")
            seen.add(parent)
            require(len(seen) <= MAX_DEPTH, "Hierarchy depth exceeded")
            parent = parents.get(parent)
    return doc

def read(root, graph):
    p = registry_path(root)
    return validate(read_json(p) if p.exists() else empty(graph["project_id"]), graph)

def save(root, candidate, *, expected_revision, expected_research_revision):
    from unified_graph import unified_graph
    with workspace_lock(root):
        graph = unified_graph(root)
        current = read(root, graph)
        if (type(expected_revision) is not int or type(expected_research_revision) is not int
                or current["revision"] != expected_revision
                or graph["project_revision"] != expected_research_revision):
            raise ResearchError("Stale hierarchy or research revision; rebuild and review")
        validate(candidate, graph)
        if candidate["revision"] != expected_revision:
            raise ResearchError("Candidate revision mismatch")
        updated = dict(candidate, revision=expected_revision + 1)
        atomic_json(registry_path(root), updated)
        return updated

def project(graph, doc, scope=None):
    validate(doc, graph)
    canonical = {n["id"]: n for n in graph["nodes"]}
    groups, parents, refs = (doc[k] for k in ("containers", "parents", "references"))
    owners = set(canonical) | set(groups)
    if scope is not None and (not isinstance(scope, str) or scope not in owners):
        raise ResearchError("Unknown scope")
    children = defaultdict(list)
    for ident in sorted(owners):
        children[parents.get(ident)].append(ident)
    for ident in sorted(refs):
        children[refs[ident]["parent"]].append(ident)
    def placement(ident):
        if ident in groups:
            node = dict(id=ident, label=groups[ident], type="Group", statuses={}, description="")
        elif ident in refs:
            node = dict(canonical[refs[ident]["target"]], id=ident,
                        canonical_ref=refs[ident]["target"], alias=True)
        else:
            node = dict(canonical[ident])
        node["child_count"] = len(children.get(ident, []))
        return node
    def visible(ident):
        while ident is not None:
            if ident == scope:
                return None
            if parents.get(ident) == scope:
                return ident
            ident = parents.get(ident)
        return None
    edges = []
    external = []
    for edge in graph["edges"]:
        a, b = visible(edge["from"]), visible(edge["to"])
        if a and b and a != b:
            edges.append(dict(edge, **{"from": a, "to": b,
                                      "original_from": edge["from"], "original_to": edge["to"]}))
        elif bool(a) != bool(b):
            external.append(dict(edge, visible_endpoint=a or b))
    return dict(scope=scope, nodes=[placement(i) for i in children[scope]],
                edges=edges, external_edges=external)

def main():
    from unified_graph import unified_graph
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    p.add_argument("command", choices=["show", "apply", "project"])
    p.add_argument("--candidate")
    p.add_argument("--scope")
    args = p.parse_args()
    try:
        graph = unified_graph(args.root)
        if args.command == "apply":
            if not args.candidate:
                raise ResearchError("--candidate required")
            path = Path(args.candidate)
            if path.stat().st_size > 4000000:
                raise ResearchError("Candidate too large")
            payload = read_json(path)
            result = save(args.root, payload["hierarchy"], expected_revision=payload["hierarchy"]["revision"],
                          expected_research_revision=payload["research_revision"])
        else:
            doc = read(args.root, graph)
            result = doc if args.command == "show" else project(graph, doc, args.scope)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ResearchError, ValueError, OSError, KeyError, TypeError) as exc:
        p.error(str(exc))

if __name__ == "__main__":
    main()
