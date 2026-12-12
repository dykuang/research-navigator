#!/usr/bin/env python3
"""Two equally valid entry paths into a draft research blueprint."""
from __future__ import annotations
import argparse
import copy
import html
import json
import uuid
from pathlib import Path
from rn_core import ResearchError, init_project, paths, workspace_lock, atomic_text
from unified_graph import unified_graph
from workspace_hierarchy import read, save_locked, validate, project, NODE_FIELDS
from canvas_opportunity import digest

STARTER = (
    ("question", "ResearchQuestion", "Research question"),
    ("background", "PriorWork", "Prior work and gap"),
    ("idea", "Idea", "Candidate idea"),
    ("hypothesis", "Hypothesis", "Testable hypothesis"),
    ("method", "Method", "Method and design"),
    ("validation", "ExperimentPath", "Validation plan"),
    ("dataset", "DatasetOrMaterial", "Dataset or materials"),
    ("plan", "Task", "Next research task"),
    ("limitations", "Risk", "Risks and open questions"),
)
SECTION_TYPE = {"question":"ResearchQuestion","background":"PriorWork",
                "hypotheses":"Hypothesis","method":"Method",
                "validation":"ExperimentPath","plan":"Task",
                "contributions":"Claim","limitations":"Risk"}
STARTER_EDGES = (("background","question","motivates"),("question","idea","motivates"),
                 ("idea","hypothesis","motivates"),("idea","method","precedes"),
                 ("method","validation","precedes"),("validation","dataset","depends-on"),
                 ("validation","hypothesis","tests"),("validation","plan","precedes"),
                 ("limitations","plan","motivates"))
def new_id(prefix):
    return prefix + ":" + uuid.uuid4().hex

def template_rows():
    return {"nodes":[{"key":k,"type":t,"title":n} for k,t,n in STARTER],
            "edges":[{"from":a,"to":b,"type":t} for a,b,t in STARTER_EDGES]}

def _rows(root, mode):
    if mode=="starter":
        return {"title":"Research blueprint (starter)",**template_rows(),
                "source":{"mode":"starter"}}
    if mode!="brief":
        raise ResearchError("Choose starter or brief")
    # Read the same current confirmed sources as Blueprint Lite. Stale and
    # unconfirmed answers are deliberately excluded, not inferred from HTML.
    from blueprint import _input
    data=_input(root)
    brief=data["brief"]
    nodes=[]
    for row in brief["sections"]:
        refs=[r["id"] if r["kind"]=="item" else r["interview_id"]+"/"+r["question_id"] for r in row["refs"]]
        nodes.append({"key":"section:"+row["key"],"type":SECTION_TYPE[row["key"]],
                      "title":row["label"],"description":row["text"]+"\n\nConfirmed source references: "+", ".join(refs)})
    for row in brief["confirmed_answers"]:
        ref=row["ref"]
        nodes.append({"key":"answer:"+ref["question_id"],"type":"Note",
                      "title":row["question"][:200] or "Confirmed answer",
                      "description":row["answer"]+("\n\n"+row["supplement"] if row.get("supplement") else "")+
                      "\n\nSource: "+ref["interview_id"]+"/"+ref["question_id"]})
    if not nodes:
        raise ResearchError("No current confirmed brief content. Use direct canvas or starter instead.")
    for row in data["open_questions"]:
        nodes.append({"key":"open:"+str(len(nodes)),"type":"Task",
                      "title":row["question"][:200] or "Open question",
                      "description":"Unresolved; not confirmed. "+row["question"]})
    return {"title":"Research blueprint (confirmed inputs)","nodes":nodes,"edges":[],
            "source":{"mode":"brief","digest":digest(data)}}

def preview(root, mode):
    with workspace_lock(root):
        graph=unified_graph(root)
        doc=read(root,graph)
        rows=_rows(root,mode)
        envelope={"project_id":graph["project_id"],"research_revision":graph["project_revision"],
                  "workspace_revision":doc["revision"],"template":rows}
        return {**envelope,"approval_digest":digest(envelope),"read_only":True}

def add_template(doc, rows):
    """Append a new independent editable draft group; never replace user work."""
    candidate=copy.deepcopy(doc)
    group=new_id("group")
    candidate["containers"][group]=rows["title"]
    candidate["parents"][group]=None
    drafts=candidate.setdefault("draft_nodes",{})
    details=candidate.setdefault("node_details",{})
    links=candidate.setdefault("draft_edges",{})
    mapping={}
    for row in rows["nodes"]:
        ident=new_id("draft");mapping[row["key"]]=ident
        content=row.get("description","")
        if len(content)>20000:
            raise ResearchError("Source section exceeds workspace description limit; split it before import")
        drafts[ident]={"type":row["type"],"title":row["title"],"description":content,"status":"created"}
        candidate["parents"][ident]=group
        details[ident]={"summary":content[:500],"fields":{},"documents":[]}
    for row in rows["edges"]:
        links[new_id("draft-link")]={"from":mapping[row["from"]],"to":mapping[row["to"]],"type":row["type"]}
    details[group]={"summary":"Editable draft; no automatic scientific confirmation.",
                    "fields":{"purpose":rows["source"]["mode"]+" blueprint"},"documents":[]}
    return candidate,group

def apply(root, mode, *, approval_digest, confirmed=False):
    if not confirmed:
        raise ResearchError("Explicit confirmation required")
    with workspace_lock(root):
        graph=unified_graph(root);doc=read(root,graph);rows=_rows(root,mode)
        envelope={"project_id":graph["project_id"],"research_revision":graph["project_revision"],
                  "workspace_revision":doc["revision"],"template":rows}
        if digest(envelope)!=approval_digest:
            raise ResearchError("Blueprint preview changed; review again")
        candidate,group=add_template(doc,rows)
        result=save_locked(root,graph,candidate,expected_revision=doc["revision"],
                           expected_research_revision=graph["project_revision"])
        return {"group":group,"revision":result["revision"],"scientific_state_changed":False}

def build_plan(root):
    """Generate a separate editable-plan snapshot, never overwrite Blueprint Lite."""
    with workspace_lock(root):
        graph=unified_graph(root);doc=read(root,graph)
        labels={n["id"]:n["label"] for n in graph["nodes"]}
        labels.update(doc["containers"])
        labels.update({i:n["title"] for i,n in doc.get("draft_nodes",{}).items()})
        def esc(x):return html.escape(str(x),quote=True)
        def content(node):
            d=node.get("workspace_details",{})
            fields=d.get("fields",{})
            return ('<p class="meta">'+esc(node["type"])+' · '+esc(node["id"])+'</p>'+
                    '<p class="meta">Planning status: '+esc(node.get("statuses",{}).get("planning_status") or "Not set")+'</p>'+
                    '<div data-rn-rich>'+esc(d.get("summary","") or node.get("description",""))+'</div>'+
                    ('<div data-rn-rich>'+esc(node.get("description",""))+'</div>' if d.get("summary") and node.get("description") else '')+
                    ''.join('<div data-rn-rich>'+esc(k+": "+v)+'</div>' for k,v in fields.items())+
                    ''.join('<p class="meta">Document: '+esc(p)+'</p>' for p in d.get("documents",[])))
        # View-only hiding/isolation must not omit retained research records from the plan export.
        full_doc=dict(doc);full_doc.pop("view",None)
        def branch(scope=None):
            rows=[]
            view=project(graph,full_doc,scope)
            for n in view["nodes"]:
                children=branch(n["id"]) if n["child_count"] and not n.get("alias") else ""
                rows.append('<details><summary>'+esc(n["label"])+'</summary>'+content(n)+children+'</details>')
            return ''.join(rows)
        relations=''.join('<li>'+esc(labels.get(e["from"],e["from"])+" — "+e["type"]+" → "+labels.get(e["to"],e["to"]))+'</li>'
                          for e in doc.get("draft_edges",{}).values())
        out=paths(root)["root"]/"research"/"brief"/"canvas-blueprint.html"
        src='<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>Canvas research blueprint</title><style>body{max-width:900px;margin:40px auto;padding:16px;font:16px system-ui;color:#203247;background:#f4f7fa}details{background:white;border:1px solid #dce4eb;padding:10px 16px;margin:8px 0;border-radius:8px}summary{cursor:pointer;font-weight:600}p{white-space:pre-wrap;overflow-wrap:anywhere}.meta{color:#60758b;font-size:12px}</style></head><body><h1>Canvas research blueprint</h1><p>Editable planning snapshot; includes retained nodes even if hidden in the canvas. not verified evidence or interview consensus. Workspace revision '+str(doc["revision"])+'</p>'+branch()+'<details><summary>Draft relations</summary><ul>'+relations+'</ul></details></body></html>'
        from rich_text import inject
        atomic_text(out,inject(src,hashed_csp=True))
        return {"path":str(out),"workspace_revision":doc["revision"],"scientific_state_changed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("open");a.add_argument("--name");a.add_argument("--question",default="")
    a=sub.add_parser("preview");a.add_argument("--mode",choices=("starter","brief"),required=True)
    a=sub.add_parser("apply");a.add_argument("--mode",choices=("starter","brief"),required=True);a.add_argument("--approval-digest",required=True);a.add_argument("--confirm",action="store_true")
    sub.add_parser("build-plan")
    args=p.parse_args()
    try:
        if args.command=="open":
            if not paths(args.root)["project"].exists():
                if not args.name:raise ResearchError("New project requires explicit --name")
                init_project(args.root,args.name,args.question)
            from build_dashboard import build
            build(args.root,require_unified=True)
            result={"path":str(paths(args.root)["root"]/"research"/"canvas"/"hierarchy.html"),"grilling_required":False}
        elif args.command=="preview":result=preview(args.root,args.mode)
        elif args.command=="apply":result=apply(args.root,args.mode,approval_digest=args.approval_digest,confirmed=args.confirm)
        else:result=build_plan(args.root)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ResearchError,OSError,ValueError,KeyError,TypeError) as exc:p.error(str(exc))
if __name__=="__main__":main()
