"""Recover canvas metadata only; never write scientific state or referenced files."""
from __future__ import annotations
import base64
import copy
import hashlib
import json
import re
from pathlib import Path

from rn_core import ResearchError, atomic_json, paths, workspace_lock
from canvas_opportunity import digest

MAX_BYTES = 16_000_000
SNAPSHOT = re.compile(r"snapshot-[0-9a-f]{64}")
FORMAT = "workspace-checkpoint-v1"

def safe_metadata_path(root, *parts):
    """Reject redirected workspace paths, even links to other project folders."""
    base = paths(root)["root"]
    p = base
    for part in ("research", "workspace", *parts):
        p = p / part
        if p.is_symlink() or p.resolve() != p or getattr(p, "is_junction", lambda: False)():
            raise ResearchError("Redirected workspace metadata path: "+str(p))
    if p.exists() and p.is_file() and p.stat().st_nlink != 1:
        raise ResearchError("Hard-linked workspace metadata: "+str(p))
    return p

def _sha(raw):
    return hashlib.sha256(raw).hexdigest()

def _read_bytes(path, limit=MAX_BYTES):
    if not path.is_file() or path.stat().st_size > limit:
        raise ResearchError("Missing or oversized workspace metadata: "+str(path))
    with path.open("rb") as f:
        raw=f.read(limit+1)
    if len(raw)>limit:raise ResearchError("Workspace metadata too large")
    return raw

def raw_current(root, graph):
    from workspace_hierarchy import empty
    p=safe_metadata_path(root,"hierarchy.json")
    if not p.exists():
        return json.dumps(empty(graph["project_id"]),ensure_ascii=False).encode("utf-8")
    return _read_bytes(p)

def _parse(raw):
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeError,ValueError,RecursionError) as exc:
        raise ResearchError("Unreadable workspace JSON; restore a reviewed checkpoint") from exc

def _revision(raw, project_id):
    try:
        d=_parse(raw)
        if isinstance(d,dict) and d.get("project_id")==project_id and type(d.get("revision")) is int and d["revision"]>=0:
            return d["revision"]
    except ResearchError:
        pass
    return None

def _checkpoint_path(root, ident):
    if not isinstance(ident,str) or not SNAPSHOT.fullmatch(ident):
        raise ResearchError("Invalid checkpoint identifier")
    return safe_metadata_path(root,"checkpoints",ident+".json")

def _decode(root, ident, project_id):
    p=_checkpoint_path(root,ident)
    row=_parse(_read_bytes(p,MAX_BYTES*2))
    if not isinstance(row,dict) or set(row)!={"format","project_id","sha256","revision","research_revision","data"} or row["format"]!=FORMAT or row["project_id"]!=project_id:
        raise ResearchError("Checkpoint project or format mismatch")
    try:raw=base64.b64decode(row["data"],validate=True)
    except (ValueError,TypeError) as exc:raise ResearchError("Invalid checkpoint data") from exc
    if len(raw)>MAX_BYTES or _sha(raw)!=row["sha256"] or ident!="snapshot-"+row["sha256"] or row["revision"]!=_revision(raw,project_id):
        raise ResearchError("Checkpoint checksum/revision mismatch")
    return row,raw

def checkpoint_locked(root,graph,raw=None):
    """Caller holds workspace lock. Write before replacing the current registry."""
    raw=raw_current(root,graph) if raw is None else raw
    if len(raw)>MAX_BYTES:raise ResearchError("Workspace too large to back up safely")
    ident="snapshot-"+_sha(raw)
    p=_checkpoint_path(root,ident)
    if p.exists():
        _decode(root,ident,graph["project_id"])
        return ident
    row={"format":FORMAT,"project_id":graph["project_id"],"sha256":_sha(raw),
         "revision":_revision(raw,graph["project_id"]),"research_revision":graph["project_revision"],
         "data":base64.b64encode(raw).decode("ascii")}
    atomic_json(p,row)
    _decode(root,ident,graph["project_id"])
    return ident

def list_locked(root,graph):
    directory=safe_metadata_path(root,"checkpoints")
    rows=[]
    if not directory.exists():return rows
    if not directory.is_dir():raise ResearchError("Checkpoint directory is not a directory")
    for p in sorted(directory.glob("snapshot-*.json")):
        try:
            row,_=_decode(root,p.stem,graph["project_id"])
            rows.append({"id":p.stem,"revision":row["revision"],"research_revision":row["research_revision"],"valid":True})
        except (ResearchError,OSError,ValueError,KeyError,TypeError) as exc:
            rows.append({"id":p.stem,"valid":False,"error":str(exc)})
    return rows

def _graph_stamp(graph):
    return digest({"project":graph["project_id"],"revision":graph["project_revision"],
        "nodes":sorted((n["id"],n.get("type","")) for n in graph["nodes"]),
        "edges":sorted((e["id"],e["from"],e["to"],e["type"]) for e in graph["edges"])})

def _verify_candidate(root,graph,candidate):
    from workspace_hierarchy import validate,resolve_document
    validate(candidate,graph)
    for profile in candidate.get("node_details",{}).values():
        for relative in profile["documents"]:
            resolve_document(root,relative)
    if len((json.dumps(candidate,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode("utf-8"))>MAX_BYTES:
        raise ResearchError("Workspace exceeds recovery size limit")

def commit_locked(root,graph,candidate,raw):
    """Only this fixed workspace metadata path is written. No file-reference I/O."""
    _verify_candidate(root,graph,candidate)
    p=safe_metadata_path(root,"hierarchy.json")
    if raw_current(root,graph)!=raw:
        raise ResearchError("Workspace changed during review; preview again")
    backup=checkpoint_locked(root,graph,raw)
    atomic_json(p,candidate)
    return backup

def _diff(old,new):
    # Exact changed entries, not just counts. Preserve old data in checkpoint.
    changes=[]
    for key in sorted(set(old)|set(new)):
        if key=="revision":continue
        a,b=old.get(key),new.get(key)
        if a==b:continue
        if isinstance(a,dict) and isinstance(b,dict):
            for ident in sorted(set(a)|set(b)):
                if a.get(ident)!=b.get(ident) or (ident in a)!=(ident in b):
                    changes.append({"collection":key,"id":ident,"before":a.get(ident),"after":b.get(ident)})
        else:
            changes.append({"collection":key,"before":a,"after":b})
    return changes

def _plan(root,graph,raw,candidate,kind,extra=None):
    _verify_candidate(root,graph,candidate)
    try:old=_parse(raw)
    except ResearchError:old={}
    if not isinstance(old,dict):old={}
    if "project_id" in old and old["project_id"]!=graph["project_id"]:
        raise ResearchError("Current registry belongs to another project; preserve and inspect manually")
    rev=_revision(raw,graph["project_id"])
    known=[r["revision"] for r in list_locked(root,graph) if r["valid"] and r["revision"] is not None]
    if rev is None:
        # Reserve the possibly corrupted current generation, too.
        rev=max(known,default=0)+1
    target=dict(candidate,revision=max([rev,*known])+1)
    _verify_candidate(root,graph,target)
    body={"operation":kind,"project_id":graph["project_id"],"research_revision":graph["project_revision"],
          "graph_digest":_graph_stamp(graph),"current_sha256":_sha(raw),"next_revision":target["revision"],
          "candidate_sha256":digest(target),"changes":_diff(old,target),"extra":extra or {}}
    return {**body,"approval_digest":digest(body),"read_only":True},target

def restore_plan(root,graph,raw,ident):
    _,previous=_decode(root,ident,graph["project_id"])
    candidate=_parse(previous)
    # A checkpoint is not a scientific-state rollback. If stale against
    # current canonical IDs, refuse and let the user inspect/repair explicitly.
    return _plan(root,graph,raw,candidate,"restore",{"checkpoint":ident})

def repair_candidate(doc,graph):
    """Only remove dangling workspace metadata or move orphan placements to root.
    Do not guess replacements, break cycles, repair malformed schemas or change
    research records. Return exact candidate for explicit review.
    """
    from workspace_hierarchy import SCHEMA
    if not isinstance(doc,dict) or doc.get("schema_version")!=SCHEMA or doc.get("project_id")!=graph["project_id"] or type(doc.get("revision")) is not int or doc["revision"]<0:
        raise ResearchError("Invalid schema/project/revision; manual recovery required")
    c=copy.deepcopy(doc)
    for k in ("containers","parents","references"):
        if not isinstance(c.get(k),dict):raise ResearchError("Malformed workspace collection: "+k)
    for k in ("draft_nodes","draft_edges","node_details","layout","wire_routes","cameras","node_statuses","view"):
        if k in c and not isinstance(c[k],dict):raise ResearchError("Malformed workspace collection: "+k)
    canonical={n["id"] for n in graph["nodes"]};groups=set(c["containers"]);drafts=set(c.get("draft_nodes",{}));owners=canonical|groups|drafts
    for i,p in list(c["parents"].items()):
        if p is not None and not isinstance(p,str):raise ResearchError("Malformed parent")
        if i not in owners:del c["parents"][i]
        elif p is not None and p not in owners:c["parents"][i]=None
    for i,r in list(c["references"].items()):
        if not isinstance(r,dict) or set(r)!={"target","parent"} or not isinstance(r["target"],str) or (r["parent"] is not None and not isinstance(r["parent"],str)):
            raise ResearchError("Malformed linked reference")
        if r["target"] not in canonical:del c["references"][i]
        elif r["parent"] is not None and r["parent"] not in owners:r["parent"]=None
    for i,e in list(c.get("draft_edges",{}).items()):
        if not isinstance(e,dict) or not isinstance(e.get("from"),str) or not isinstance(e.get("to"),str):
            raise ResearchError("Malformed draft edge")
        if e["from"] not in owners or e["to"] not in owners:del c["draft_edges"][i]
    canonical_edges={e["id"] for e in graph["edges"]};edges=canonical_edges|set(c.get("draft_edges",{}))
    for k,allowed in (("node_details",owners),("layout",owners|set(c["references"])),("cameras",owners|{"root"}),("node_statuses",canonical|groups)):
        for i in list(c.get(k,{})):
            if i not in allowed:del c[k][i]
    for i,r in list(c.get("wire_routes",{}).items()):
        if not isinstance(r,dict) or "scope" not in r or (r["scope"] is not None and not isinstance(r["scope"],str)):
            raise ResearchError("Malformed route")
        if i not in edges or (r["scope"] is not None and r["scope"] not in owners):del c["wire_routes"][i]
    for k,allowed in (("hidden_nodes",canonical),("hidden_edges",canonical_edges),("isolated_nodes",owners)):
        rows=c.get("view",{}).get(k,{})
        if not isinstance(rows,dict):raise ResearchError("Malformed visibility collection")
        for i in list(rows):
            if i not in allowed:del rows[i]
    return c

def doctor_locked(root,graph,raw):
    from workspace_hierarchy import validate,document_refs
    result={"project_id":graph["project_id"],"research_revision":graph["project_revision"],
            "current_sha256":_sha(raw),"read_only":True,"valid":False,"checkpoints":list_locked(root,graph)}
    try:
        doc=_parse(raw)
        validate(doc,graph)
        result["valid"]=True
        result["documents"]=document_refs(root,doc)
        result["warnings"]=[{"path":p,"status":v} for p,v in result["documents"].items() if v!="available"]
        result["repair"]=None
    except (ResearchError,OSError,ValueError,KeyError,TypeError,RecursionError) as exc:
        result["error"]=str(exc)
        try:
            doc=_parse(raw);candidate=repair_candidate(doc,graph)
            plan,_=_plan(root,graph,raw,candidate,"repair")
            if not plan["changes"]:raise ResearchError("No safe dangling-reference repair")
            result["repair"]=plan
        except (ResearchError,OSError,ValueError,KeyError,TypeError,RecursionError) as e:
            result["repair"]=None;result["manual_review"]=str(e)
    return result

def command(root,operation,*,checkpoint=None,approval_digest=None,confirmed=False):
    from unified_graph import unified_graph
    with workspace_lock(root):
        try:
            graph=unified_graph(root)
        except (ResearchError,OSError,ValueError,KeyError,TypeError) as exc:
            if operation=="doctor":return {"valid":False,"read_only":True,"canonical_graph_error":str(exc),"repair":None,"manual_review":"Repair authoritative research/context state using its dedicated workflow first."}
            raise
        raw=raw_current(root,graph)
        if operation=="doctor":return doctor_locked(root,graph,raw)
        if operation=="checkpoints":return {"checkpoints":list_locked(root,graph),"read_only":True}
        if operation=="restore":
            plan,target=restore_plan(root,graph,raw,checkpoint)
        elif operation=="repair":
            plan,target=_plan(root,graph,raw,repair_candidate(_parse(raw),graph),"repair")
            if not plan["changes"]:return {"changed":False,"read_only":True}
        else:raise ResearchError("Unknown recovery command")
        if not confirmed:return plan
        if not approval_digest or approval_digest!=plan["approval_digest"]:
            raise ResearchError("Recovery preview changed or missing approval digest; review again")
        backup=commit_locked(root,graph,target,raw)
        return {"changed":True,"revision":target["revision"],"backup":backup,
                "scientific_state_changed":False,"referenced_files_changed":False}
