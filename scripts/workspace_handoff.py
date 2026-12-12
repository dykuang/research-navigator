#!/usr/bin/env python3
"""Bridge workspace drafts to the existing terminal-approved proposal queue."""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
from rn_core import ResearchError, paths, workspace_lock, load, read_json
from rn_proposals import PUBLIC_ITEM_TYPES, preview_proposal, queue_proposal, inspect_proposal
from rn_canvas_semantics import SAFE_RELATIONS
from workspace_hierarchy import read, save_locked, registry_path, validate, resolve_document
from unified_graph import unified_graph
from canvas_opportunity import digest

def _promotion(doc, graph, node_id, module):
    node=doc.get("draft_nodes",{}).get(node_id)
    if not node or node["type"] not in PUBLIC_ITEM_TYPES:
        raise ResearchError("This draft type needs a dedicated canonical domain workflow")
    profile=doc.get("node_details",{}).get(node_id)
    marker="Workspace promotion "+node_id+" "+digest({"node":node,"profile":profile})
    return {"operation":"add-item","params":{"type":node["type"],"title":node["title"],
            "module":module,"description":node["description"],"next_action":""},
            "reason":marker,"expected_revision":graph["project_revision"]}

def promotion(root,node_id,module):
    graph=unified_graph(root);doc=read(root,graph)
    return _promotion(doc,graph,node_id,module)

def edge_request(root,edge_id,operation,new_source=None,new_target=None,new_relation=None,reason="User requested relation edit"):
    graph=unified_graph(root)
    edge=next((e for e in graph["edges"] if e["id"]==edge_id),None)
    if not edge or edge["provenance"].get("collection")!="relations" or edge["type"] not in SAFE_RELATIONS:
        raise ResearchError("Protected or derived edge requires its dedicated research workflow")
    key=edge["provenance"]["key"]
    params={"source":key["from"],"target":key["to"],"relation":key["type"]}
    if operation=="replace-relation":
        params.update(new_source=new_source or params["source"],new_target=new_target or params["target"],
                      new_relation=new_relation or params["relation"])
    elif operation!="unlink-relation":
        raise ResearchError("Use unlink-relation or replace-relation")
    return {"operation":operation,"params":params,"reason":reason,"expected_revision":graph["project_revision"]}

def reconcile(root,node_id,proposal_id,*,confirmed=False):
    if not confirmed:raise ResearchError("Explicit reconciliation confirmation required")
    with workspace_lock(root):
        graph=unified_graph(root);doc=read(root,graph)
        p=inspect_proposal(root,proposal_id)
        if p.get("project_id")!=graph["project_id"] or p.get("status")!="applied" or p.get("operation")!="add-item":
            raise ResearchError("Expected an applied add-item proposal for this project")
        expected=_promotion(doc,graph,node_id,p["params"]["module"])
        if p["params"]!=expected["params"] or p["reason"]!=expected["reason"]:
            raise ResearchError("Draft/profile changed or proposal belongs to another draft; review manually")
        result=p.get("result") or {}
        canonical_id="item:"+result.get("id","")
        canonical=next((n for n in graph["nodes"] if n["id"]==canonical_id),None)
        if not canonical or canonical["type"]!=expected["params"]["type"] or canonical["label"]!=expected["params"]["title"]:
            raise ResearchError("Approved canonical item not found or changed")
        if canonical_id in doc["parents"] or canonical_id in doc.get("node_details",{}) or canonical_id in doc.get("layout",{}) or canonical_id in doc.get("cameras",{}) or canonical_id in doc.get("node_statuses",{}):
            raise ResearchError("Canonical item already has a workspace placement/profile; merge manually")
        if any(e["from"]==canonical_id or e["to"]==canonical_id for e in doc.get("draft_edges",{}).values()):
            raise ResearchError("Canonical item already has planning links; merge manually")
        c=copy.deepcopy(doc)
        c.setdefault("node_statuses", {})[canonical_id] = c["draft_nodes"][node_id]["status"]
        del c["draft_nodes"][node_id]
        for k in ("parents","node_details","layout","cameras"):
            row=c.get(k,{})
            if node_id in row:row[canonical_id]=row.pop(node_id)
        for ident,p in c["parents"].items():
            if p==node_id:c["parents"][ident]=canonical_id
        for ref in c["references"].values():
            if ref["parent"]==node_id:ref["parent"]=canonical_id
        for edge in c.get("draft_edges",{}).values():
            for k in ("from","to"):
                if edge[k]==node_id:edge[k]=canonical_id
        isolated=c.get("view",{}).get("isolated_nodes",{})
        if node_id in isolated:isolated[canonical_id]=isolated.pop(node_id)
        for route in c.get("wire_routes",{}).values():
            if route["scope"]==node_id:route["scope"]=canonical_id
        updated=save_locked(root,graph,c,expected_revision=doc["revision"],expected_research_revision=graph["project_revision"])
        return {"canonical_id":canonical_id,"workspace_revision":updated["revision"],"scientific_state_changed":False}

def reconcile_edge(root,proposal_id,*,confirmed=False):
    if not confirmed:raise ResearchError("Explicit reconciliation confirmation required")
    from graph_projection import _edge_id
    from workspace_recovery import raw_current, _parse, commit_locked
    with workspace_lock(root):
        graph=unified_graph(root)
        p=inspect_proposal(root,proposal_id)
        if p.get("project_id")!=graph["project_id"] or p.get("status")!="applied" or p.get("operation") not in ("unlink-relation","replace-relation"):
            raise ResearchError("Expected applied canonical relation proposal")
        args=p["params"]
        old=_edge_id("relations","item:"+args["source"],"item:"+args["target"],args["relation"]+":")
        if any(e["id"]==old for e in graph["edges"]):
            raise ResearchError("Original edge is still present; no route removed")
        file=registry_path(root)
        if not file.exists():return {"removed":False}
        raw=raw_current(root,graph)
        doc=_parse(raw)
        if old not in doc.get("wire_routes",{}) and old not in doc.get("view",{}).get("hidden_edges",{}):return {"removed":False}
        c=copy.deepcopy(doc)
        c.get("wire_routes",{}).pop(old,None)
        c.get("view",{}).get("hidden_edges",{}).pop(old,None)
        validate(c,graph)
        for profile in c.get("node_details",{}).values():
            for relative in profile["documents"]:resolve_document(root,relative)
        c["revision"]+=1
        commit_locked(root,graph,c,raw)
        return {"removed":True,"edge_id":old,"workspace_revision":c["revision"]}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root")
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("promotion");a.add_argument("--node",required=True);a.add_argument("--module",required=True);a.add_argument("--queue",action="store_true")
    a=sub.add_parser("edge");a.add_argument("--edge",required=True);a.add_argument("--operation",choices=("unlink-relation","replace-relation"),required=True);a.add_argument("--new-source");a.add_argument("--new-target");a.add_argument("--new-relation");a.add_argument("--reason",required=True);a.add_argument("--queue",action="store_true")
    a=sub.add_parser("reconcile");a.add_argument("--node",required=True);a.add_argument("--proposal",required=True);a.add_argument("--confirm",action="store_true")
    a=sub.add_parser("reconcile-edge");a.add_argument("--proposal",required=True);a.add_argument("--confirm",action="store_true")
    a=sub.add_parser("queue-file");a.add_argument("--file",required=True);a.add_argument("--confirm",action="store_true")
    a=p.parse_args()
    try:
        if a.cmd=="reconcile":out=reconcile(a.root,a.node,a.proposal,confirmed=a.confirm)
        elif a.cmd=="reconcile-edge":out=reconcile_edge(a.root,a.proposal,confirmed=a.confirm)
        elif a.cmd=="queue-file":
            if not a.confirm:raise ResearchError("Explicit queue confirmation required")
            f=Path(a.file)
            if f.stat().st_size>64000:raise ResearchError("Proposal too large")
            envelope=read_json(f)
            if set(envelope)!={"project_id","proposal"} or envelope["project_id"]!=load(a.root)["project"]["project_id"]:
                raise ResearchError("Proposal belongs to a different project or has invalid envelope")
            out=queue_proposal(a.root,envelope["proposal"])
        else:
            payload=promotion(a.root,a.node,a.module) if a.cmd=="promotion" else edge_request(a.root,a.edge,a.operation,a.new_source,a.new_target,a.new_relation,a.reason)
            out=queue_proposal(a.root,payload) if a.queue else {"proposal":payload,"preview":preview_proposal(a.root,payload)}
        print(json.dumps(out,ensure_ascii=False,indent=2))
    except (ResearchError,OSError,ValueError,KeyError,TypeError) as exc:p.error(str(exc))
if __name__=="__main__":main()
