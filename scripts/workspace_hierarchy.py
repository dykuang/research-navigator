"""Presentation-only hierarchical research workspace. No scientific writes."""
from __future__ import annotations
import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath, PureWindowsPath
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
DRAFT_STATUS = ("created", "inactive", "active", "blocked", "completed", "incomplete")
# Conservative source-role constraints for newly authored planning relations.
# Existing legacy links remain readable; unrecognized canonical node types
# are not restricted by a guessed semantic category.
PORT_SOURCE_TYPES = {
    "tests": ("ExperimentPath","Experiment","ExperimentRun","Group"),
    "implements": ("Method","Artifact","Experiment","ExperimentRun","Task","Group"),
}
def check_new_port_links(current,candidate,graph):
    types={n["id"]:n.get("type") for n in graph["nodes"]}
    types.update({i:n["type"] for i,n in candidate.get("draft_nodes",{}).items()})
    types.update({i:"Group" for i in candidate["containers"]})
    previous=current.get("draft_edges",{})
    for ident,edge in candidate.get("draft_edges",{}).items():
        old=previous.get(ident,{})
        if all(old.get(k)==edge[k] for k in ("from","to","type")):
            continue
        allowed=PORT_SOURCE_TYPES.get(edge["type"])
        source=types.get(edge["from"])
        if allowed and source in NODE_TYPES and source not in allowed:
            raise ResearchError("Incompatible planning output type for "+edge["type"]+": "+str(source))


# Fields are workspace annotations, not canonical claims or observations.
# Registry values are [stable key, label, placeholder]; all values are text
# to accommodate ranges, units, symbolic mathematics and "unknown".
NODE_FIELDS = {
    "ResearchQuestion": [("question","Question","What is being asked?"),("gap","Research gap","What is missing?"),("scope","Scope","What is in/out of scope?")],
    "PriorWork": [("citation","Citation","Author / year / DOI"),("finding","Key finding","What does the work establish?"),("limitation","Limitation","Where does it fall short?")],
    "Hypothesis": [("statement","Hypothesis","Falsifiable proposition"),("prediction","Prediction","Expected observation"),("assumption","Assumptions","Conditions for validity")],
    "Idea": [("core_idea","Core idea","One-sentence proposed approach"),("motivation","Motivation","Why explore this?"),("novelty","Potential novelty","Difference from prior work"),("risk","Open risk","What might fail?"),("next_step","Next step","Smallest useful investigation")],
    "Method": [("mechanism","Mechanism","Core algorithm or construction"),("inputs","Inputs","Required data / assumptions"),("outputs","Outputs","Expected outputs"),("limitations","Limitations","Known constraints")],
    "ExperimentPath": [("hypothesis","Target hypothesis","What will be tested?"),("design","Design","Protocol / comparison"),("metric","Success criterion","Metric and threshold"),("controls","Controls","Confounders / controls")],
    "Experiment": [("objective","Objective","What is tested?"),("protocol","Protocol","Experimental setup"),("metric","Metric","Metric and threshold"),("controls","Controls","Baseline / control")],
    "ExperimentRun": [("configuration","Configuration","Version / seed / parameters"),("observations","Observations","Recorded, not inferred"),("outcome","Outcome","Result / uncertainty"),("reproducibility","Reproduction","Command / environment")],
    "DatasetOrMaterial": [("source","Source","Origin / collection"),("size","Size","Sample count / dimensions"),("version","Version","Release / checksum"),("split","Split","Train / validation / test"),("license","License","Usage terms")],
    "EvidenceLink": [("claim","Target claim","Claim under investigation"),("source","Source","Artifact or citation"),("strength","Evidence assessment","Tentative / limitations")],
    "Result": [("metric","Metric","What was measured?"),("value","Value","Observed value / unit"),("uncertainty","Uncertainty","Interval / variation"),("condition","Condition","Applicable setup")],
    "Claim": [("statement","Claim","Exact statement"),("scope","Scope","Conditions / domain"),("support","Supporting evidence","References, not proof")],
    "Task": [("deliverable","Deliverable","What will be produced?"),("owner","Owner","Researcher / agent"),("acceptance","Acceptance","Completion criteria")],
    "Milestone": [("objective","Objective","Research objective"),("criteria","Acceptance criteria","Evidence required"),("target","Target","Date or condition")],
    "Group": [("purpose","Purpose","Why are these nodes grouped?"),("interface","Interface","Inputs and outputs"),("criteria","Completion criteria","When is this group ready?")],
    "Baseline": [("method","Baseline","Comparator"),("metric","Metric","Comparison metric"),("source","Source","Reference implementation")],
    "Source": [("citation","Citation","DOI / bibliographic reference"),("finding","Key finding","Relevant result")],
    "Risk": [("risk","Risk","What could go wrong?"),("mitigation","Mitigation","Response strategy")],
    "Artifact": [("kind","Artifact kind","Code / figure / data"),("version","Version","Commit / checksum"),("purpose","Purpose","Intended use")],
    "Note": [("topic","Topic","What is this note about?"),("takeaway","Takeaway","Key observation")],
}

def safe_document_path(value):
    if not isinstance(value, str) or not value or len(value) > 500:
        return False
    if any(ord(c) < 32 or c in '\\\\:%?#<>"|*' for c in value):
        return False
    p = PurePosixPath(value)
    return (not p.is_absolute() and not PureWindowsPath(value).drive
            and all(part not in ("", ".", "..") and not part.endswith((" ", "."))
                    for part in value.split("/"))
            and p.suffix.lower() == ".md")

def resolve_document(root, relative):
    if not safe_document_path(relative):
        raise ResearchError("Invalid project-relative Markdown path")
    base = paths(root)["root"].resolve()
    target = (base / relative).resolve()
    if not target.is_relative_to(base):
        raise ResearchError("Markdown path escapes project directory")
    return target

def document_refs(root, doc):
    result = {}
    for profile in doc.get("node_details", {}).values():
        for relative in profile["documents"]:
            try:
                result[relative] = "available" if resolve_document(root, relative).is_file() else "missing"
            except (ResearchError, OSError, RuntimeError):
                result[relative] = "unsafe"
    return result

def draft_nodes(doc):
    return doc.get("draft_nodes", {})

def draft_edges(doc):
    return doc.get("draft_edges", {})


def registry_path(root):
    from workspace_recovery import safe_metadata_path
    return safe_metadata_path(root,"hierarchy.json")

def empty(project_id):
    return dict(schema_version=SCHEMA, project_id=project_id, revision=0,
                containers={}, parents={}, references={})

def validate(doc, graph):
    def require(ok, msg):
        if not ok:
            raise ResearchError(msg)
    require(isinstance(doc, dict) and set(empty(None)) <= set(doc)
            and not set(doc) - set(empty(None)) - {"draft_nodes", "draft_edges", "node_details", "layout", "wire_routes", "cameras", "node_statuses", "view"}, "Invalid hierarchy fields")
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
        require(isinstance(edge, dict) and {"from", "to", "type"} <= set(edge)
                and not set(edge) - {"from", "to", "type", "label", "rationale", "status"}, "Invalid draft link")
        require(all(isinstance(edge[k], str) for k in edge), "Invalid draft link fields")
        require(len(edge.get("label", "")) <= 120 and len(edge.get("rationale", "")) <= 2000, "Invalid draft link text")
        require(edge.get("status", "created") in DRAFT_STATUS, "Invalid draft link planning status")
        require(edge["from"] in endpoints and edge["to"] in endpoints and edge["from"] != edge["to"], "Invalid draft endpoints")
        require(edge["type"] in DRAFT_RELATIONS, "Unknown draft relation")
        key = (edge["from"], edge["to"], edge["type"])
        require(key not in seen_links, "Duplicate draft relation")
        seen_links.add(key)
    statuses = doc.get("node_statuses", {})
    require(isinstance(statuses, dict), "Invalid node planning statuses")
    for ident, status in statuses.items():
        require(ident in canonical or ident in groups, "Unknown non-draft planning status owner")
        require(isinstance(status, str) and status in DRAFT_STATUS, "Invalid node planning status")
    details = doc.get("node_details", {})
    layout = doc.get("layout", {})
    routes = doc.get("wire_routes", {})
    cameras = doc.get("cameras", {})
    require(all(isinstance(x, dict) for x in (details, layout, routes, cameras)), "Invalid workspace view collections")
    require(sum(map(len, (groups, parents, refs, drafts, links, details, layout, routes, cameras, statuses))) <= MAX_ROWS, "Hierarchy too large")
    types = {n["id"]: n.get("type", "Note") for n in graph["nodes"]}
    types.update({i:n["type"] for i,n in drafts.items()})
    types.update({i:"Group" for i in groups})
    for ident, profile in details.items():
        require(ident in owners, "Unknown detail owner")
        require(isinstance(profile, dict) and set(profile) == {"summary", "fields", "documents"}, "Invalid node details")
        require(isinstance(profile["summary"], str) and len(profile["summary"]) <= 500, "Invalid node summary")
        fields = profile["fields"]
        allowed = {f[0] for f in NODE_FIELDS.get(types[ident], NODE_FIELDS["Note"])}
        require(isinstance(fields, dict) and set(fields) <= allowed, "Unknown type-specific field")
        require(all(isinstance(v, str) and len(v) <= 2000 for v in fields.values()), "Invalid field value")
        documents = profile["documents"]
        require(isinstance(documents, list) and len(documents) <= 8 and all(safe_document_path(v) for v in documents), "Invalid Markdown document reference")
        require(len(set(documents)) == len(documents), "Duplicate document reference")
    def point(p):
        return (isinstance(p, dict) and set(p) == {"x","y"} and
                all(type(v) in (int,float) and math.isfinite(v) and abs(v) <= 1000000 for v in p.values()))
    for ident, p in layout.items():
        require(ident in owners or ident in refs, "Unknown layout placement")
        require(point(p), "Invalid layout coordinate")
    for scope, camera in cameras.items():
        require(scope == "root" or scope in owners, "Unknown camera scope")
        require(isinstance(camera, dict) and set(camera) == {"x","y","z"}, "Invalid camera")
        require(point({"x":camera["x"],"y":camera["y"]}) and type(camera["z"]) in (int,float)
                and math.isfinite(camera["z"]) and .15 <= camera["z"] <= 4, "Invalid camera coordinates")
    canonical_edge_ids = {e["id"] for e in graph["edges"] if isinstance(e.get("id"),str)}
    view = doc.get("view", {})
    require(isinstance(view, dict) and set(view) <= {"hidden_nodes", "hidden_edges", "isolated_nodes"}, "Invalid workspace visibility fields")
    for key, allowed in (("hidden_nodes", canonical), ("hidden_edges", canonical_edge_ids), ("isolated_nodes", owners)):
        rows = view.get(key, {})
        require(isinstance(rows, dict) and all(i in allowed and v is True for i,v in rows.items()), "Invalid workspace visibility: " + key)
    require(sum(map(len, (groups, parents, refs, drafts, links, details, layout, routes, cameras, statuses))) +
            sum(len(rows) for rows in view.values()) <= MAX_ROWS, "Hierarchy too large")
    edge_ids = canonical_edge_ids | set(links)
    for ident, route in routes.items():
        require(ident in edge_ids, "Unknown wire route")
        require(isinstance(route, dict) and set(route) == {"scope","points"}, "Invalid wire route")
        require(route["scope"] is None or (isinstance(route["scope"],str) and route["scope"] in owners), "Invalid route scope")
        require(isinstance(route["points"],list) and 0 < len(route["points"]) <= 12 and all(point(p) for p in route["points"]), "Invalid wire waypoints")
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
    from workspace_recovery import raw_current, _parse
    try:
        return validate(_parse(raw_current(root,graph)),graph)
    except (ResearchError,ValueError,KeyError,TypeError) as exc:
        raise ResearchError(str(exc)+"; run workspace_hierarchy.py PROJECT_ROOT doctor before repair") from exc

def save_locked(root, graph, candidate, *, expected_revision, expected_research_revision):
    """Caller must hold the existing workspace lock; never acquire it twice."""
    from workspace_recovery import raw_current, _parse, commit_locked
    raw=raw_current(root,graph)
    current=validate(_parse(raw),graph)
    if (type(expected_revision) is not int or type(expected_research_revision) is not int
            or current["revision"] != expected_revision
            or graph["project_revision"] != expected_research_revision):
        raise ResearchError("Stale hierarchy or research revision; rebuild and review")
    validate(candidate, graph)
    check_new_port_links(current,candidate,graph)
    if candidate["revision"] != expected_revision:
        raise ResearchError("Candidate revision mismatch")
    # Reject symlink escapes even for references whose file does not exist yet.
    for profile in candidate.get("node_details", {}).values():
        for relative in profile["documents"]:
            resolve_document(root, relative)
    updated = dict(candidate, revision=expected_revision + 1)
    commit_locked(root,graph,updated,raw)
    return updated

def save(root, candidate, *, expected_revision, expected_research_revision):
    from unified_graph import unified_graph
    with workspace_lock(root):
        return save_locked(root, unified_graph(root), candidate,
                           expected_revision=expected_revision,
                           expected_research_revision=expected_research_revision)

def project(graph, doc, scope=None):
    validate(doc, graph)
    canonical = {n["id"]: n for n in graph["nodes"]}
    groups, parents, refs = (doc[k] for k in ("containers", "parents", "references"))
    drafts = draft_nodes(doc)
    owners = set(canonical) | set(groups) | set(drafts)
    if scope is not None and (not isinstance(scope, str) or scope not in owners):
        raise ResearchError("Unknown scope")
    view = doc.get("view", {})
    hidden_nodes = view.get("hidden_nodes", {})
    hidden_edges = view.get("hidden_edges", {})
    isolated_nodes = view.get("isolated_nodes", {})
    def hidden(ident):
        while ident is not None:
            if ident in hidden_nodes:
                return True
            ident = refs[ident]["parent"] if ident in refs else parents.get(ident)
        return False
    children = defaultdict(list)
    for ident in sorted(owners):
        if not hidden(ident):
            children[parents.get(ident)].append(ident)
    for ident in sorted(refs):
        if not hidden(ident):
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
        detail_id = refs[ident]["target"] if ident in refs else ident
        # A planning annotation never overrides canonical workflow or evidence status.
        if detail_id in doc.get("node_statuses", {}):
            node["statuses"] = dict(node.get("statuses", {}), planning_status=doc["node_statuses"][detail_id])
        if detail_id in doc.get("node_details", {}):
            node["workspace_details"] = doc["node_details"][detail_id]
        node["child_count"] = len(children.get(ident, []))
        return node
    def visible(ident):
        if hidden(ident):
            return None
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
        if edge["id"] in hidden_edges or hidden(edge["from"]) or hidden(edge["to"]):
            continue
        a, b = visible(edge["from"]), visible(edge["to"])
        if any(i in isolated_nodes for i in (edge["from"], edge["to"], a, b)):
            continue
        if a and b and a != b:
            edges.append(dict(edge, **{"from": a, "to": b,
                                      "original_from": edge["from"], "original_to": edge["to"]}))
        elif bool(a) != bool(b):
            external.append(dict(edge, visible_endpoint=a or b))
    return dict(scope=scope, nodes=[placement(i) for i in children[scope]],
                edges=edges, external_edges=external)

def initialize_note(root, node_id, relative):
    """Explicitly create a registered Markdown note; never overwrite a file."""
    from unified_graph import unified_graph
    with workspace_lock(root):
        graph = unified_graph(root)
        doc = read(root, graph)
        profile = doc.get("node_details", {}).get(node_id)
        if not profile or relative not in profile["documents"]:
            raise ResearchError("Register the document on the node before initializing it")
        target = resolve_document(root, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target = resolve_document(root, relative)
        node = doc.get("draft_nodes", {}).get(node_id, {})
        title = node.get("title") or doc["containers"].get(node_id) or next(
            (n["label"] for n in graph["nodes"] if n["id"] == node_id), node_id)
        body = "# " + title.replace("\n", " ") + "\n\n"
        body += "> Workspace planning note; not automatically verified evidence.\n\n"
        body += profile["summary"] + "\n\n"
        for key, value in profile["fields"].items():
            body += "## " + key.replace("_", " ").title() + "\n\n" + value + "\n\n"
        body += "## Detailed notes\n\n"
        with target.open("x", encoding="utf-8") as f:
            f.write(body)
        return target

def main():
    from unified_graph import unified_graph
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    p.add_argument("command", choices=["show", "apply", "project", "init-note", "doctor", "checkpoints", "restore", "repair"])
    p.add_argument("--candidate")
    p.add_argument("--scope")
    p.add_argument("--node")
    p.add_argument("--document")
    p.add_argument("--checkpoint")
    p.add_argument("--approval-digest")
    p.add_argument("--confirm", action="store_true")
    args = p.parse_args()
    try:
        if args.command in ("doctor","checkpoints","restore","repair"):
            from workspace_recovery import command
            result=command(args.root,args.command,checkpoint=args.checkpoint,approval_digest=args.approval_digest,confirmed=args.confirm)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return
        graph = unified_graph(args.root)
        if args.command == "init-note":
            if not args.node or not args.document:
                raise ResearchError("--node and --document required")
            result = {"created": str(initialize_note(args.root, args.node, args.document))}
        elif args.command == "apply":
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
