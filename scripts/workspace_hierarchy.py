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
DRAFT = re.compile(r"draft:[a-f0-9]{32}")
LINK = re.compile(r"draft-link:[a-f0-9]{32}")
# Planning types do not extend canonical research/state types.
NODE_TYPES = {
    "ResearchQuestion": ("Research question", "?", "#547cbe"),
    "PriorWork": ("Prior work", "L", "#8673bc"),
    "Hypothesis": ("Hypothesis", "H", "#7b6cb5"),
    "Idea": ("Idea", "I", "#b17c42"),
    "Method": ("Solution / method", "M", "#b17c42"),
    "ExperimentPath": ("Validation plan", "V", "#318e91"),
    "Experiment": ("Experiment", "X", "#318e91"),
    "ExperimentRun": ("Experiment record", "R", "#318e91"),
    "DatasetOrMaterial": ("Dataset", "D", "#527aab"),
    "Baseline": ("Baseline", "B", "#8673bc"),
    "Source": ("Source", "S", "#8673bc"),
    "EvidenceLink": ("Evidence", "E", "#51976d"),
    "Result": ("Result", "R", "#51976d"),
    "Claim": ("Claim", "C", "#51976d"),
    "Task": ("Task", "T", "#a19b55"),
    "Milestone": ("Milestone", "★", "#a19b55"),
    "Risk": ("Risk", "!", "#ad6270"),
    "Artifact": ("Artifact", "A", "#527aab"),
    "Note": ("Note", "N", "#778596"),
    "Group": ("Group", "▣", "#778596"),
}
DRAFT_TYPES = tuple(k for k in NODE_TYPES if k != "Group")
DRAFT_RELATIONS = ("depends-on", "tests", "supports", "contradicts",
                   "implements", "references", "motivates", "precedes")
DRAFT_STATUS = ("created", "inactive", "active", "blocked", "completed")

def draft_nodes(doc):
    return doc.get("draft_nodes", {})

def draft_edges(doc):
    return doc.get("draft_edges", {})


def registry_path(root):
    return paths(root)["root"] / "research" / "workspace" / "hierarchy.json"

def empty(project_id):
    return dict(schema_version=SCHEMA, project_id=project_id, revision=0,
                containers={}, parents={}, references={})

def validate(doc, graph):
    def require(ok, msg):
        if not ok:
            raise ResearchError(msg)
    require(isinstance(doc, dict) and set(empty(None)) <= set(doc)
            and not set(doc) - set(empty(None)) - {"draft_nodes", "draft_edges"}, "Invalid hierarchy fields")
    require(doc["schema_version"] == SCHEMA and doc["project_id"] == graph["project_id"], "Hierarchy schema/project mismatch")
    require(type(doc["revision"]) is int and doc["revision"] >= 0, "Invalid hierarchy revision")
    groups, parents, refs = (doc[k] for k in ("containers", "parents", "references"))
    require(all(isinstance(x, dict) for x in (groups, parents, refs)), "Invalid hierarchy collections")
    require(sum(map(len, (groups, parents, refs))) <= MAX_ROWS, "Hierarchy too large")
    canonical = {n["id"] for n in graph["nodes"]}
    for ident, label in groups.items():
        require(isinstance(ident, str) and GROUP.fullmatch(ident) and ident not in canonical, "Invalid group ID")
        require(isinstance(label, str) and 0 < len(label.strip()) <= 200, "Invalid group title")
    drafts, links = draft_nodes(doc), draft_edges(doc)
    require(isinstance(drafts, dict) and isinstance(links, dict), "Invalid draft collections")
    require(sum(map(len, (groups, parents, refs, drafts, links))) <= MAX_ROWS, "Hierarchy too large")
    for ident, node in drafts.items():
        require(isinstance(ident, str) and DRAFT.fullmatch(ident) and ident not in canonical, "Invalid draft ID")
        require(isinstance(node, dict) and set(node) == {"type", "title", "description", "status"}, "Invalid draft node")
        require(isinstance(node["type"], str) and node["type"] in DRAFT_TYPES, "Unknown draft type")
        require(isinstance(node["title"], str) and 0 < len(node["title"].strip()) <= 200, "Invalid draft title")
        require(isinstance(node["description"], str) and len(node["description"]) <= 20000, "Invalid draft description")
        require(isinstance(node["status"], str) and node["status"] in DRAFT_STATUS, "Invalid draft status")
    owners = canonical | set(groups) | set(drafts)
    endpoints = canonical | set(drafts) | set(groups)
    seen_links = set()
    for ident, edge in links.items():
        require(isinstance(ident, str) and LINK.fullmatch(ident), "Invalid draft link ID")
        require(isinstance(edge, dict) and set(edge) == {"from", "to", "type"}, "Invalid draft link")
        require(all(isinstance(edge[k], str) for k in edge), "Invalid draft link fields")
        require(edge["from"] in endpoints and edge["to"] in endpoints and edge["from"] != edge["to"], "Invalid draft endpoints")
        require(edge["type"] in DRAFT_RELATIONS, "Unknown draft relation")
        key = (edge["from"], edge["to"], edge["type"])
        require(key not in seen_links, "Duplicate draft relation")
        seen_links.add(key)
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
    drafts = draft_nodes(doc)
    owners = set(canonical) | set(groups) | set(drafts)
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
        elif ident in drafts:
            d = drafts[ident]
            node = dict(id=ident, label=d["title"], type=d["type"], description=d["description"],
                        statuses={"planning_status": d["status"]}, draft=True)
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
    for edge in list(graph["edges"]) + [
            dict(e, id=i, draft=True, group_link=e["from"] in groups or e["to"] in groups,
                 provenance={"collection": "workspace-draft", "scientifically_verified": False})
            for i, e in draft_edges(doc).items()]:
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
