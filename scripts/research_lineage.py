#!/usr/bin/env python3
"""Trace recorded research provenance, never infer scientific validity."""
from __future__ import annotations

import argparse
import html
import json
from collections import deque

from canvas_opportunity import digest
from rn_core import ResearchError, atomic_text, load, paths, validate_state, workspace_lock
from rn_reasoning import _artifact
from research_brief import view, SECTIONS

SCHEMA = "research-lineage-v1"


def _ids(values, label):
    if not isinstance(values, list) or any(not isinstance(v, str) or not v for v in values):
        raise ResearchError("Invalid " + label)
    if len(set(values)) != len(values):
        raise ResearchError("Duplicate " + label)
    return sorted(values)


def _record(row):
    keys = ("id", "type", "title", "description", "revision", "epistemic_status",
            "review_status", "impact_status", "lifecycle_status", "outcome",
            "observation", "artifact_path", "verification_status", "access_level",
            "locator", "doi", "url", "authors", "year")
    return {k: row[k] for k in keys if k in row}


def _run_check(root, row):
    run = row["run"]
    result = {"id":row["id"],"status":run["status"],"experiment_id":run["experiment_id"],
              "result_id":run["result_id"],"dataset":run["dataset"],"protocol":run["protocol"],
              "code_revision":run["code_revision"],"seed":run["seed"],"metrics":run["metrics"],
              "synthetic":run["synthetic"],"artifact_path":run["artifact_path"],
              "recorded_sha256":run["artifact_sha256"],"artifact_integrity":"not-recorded",
              "invalidation_reason":run["invalidation_reason"]}
    if run["status"] in ("recorded","invalidated"):
        try:
            _, actual = _artifact(root,run["artifact_path"])
            result["artifact_integrity"] = "matches" if actual == run["artifact_sha256"] else "changed"
            result["current_sha256"] = actual
        except (ResearchError,OSError,ValueError):
            result["artifact_integrity"] = "unavailable"
    return result


def _evidence_flags(row, runs):
    flags=[]
    if row.get("type") is None:
        if row.get("verification_status")!="primary-inspected":
            flags.append("original-source-not-inspected")
    else:
        if row["lifecycle_status"]!="active":
            flags.append("non-active-record")
        if row["impact_status"]!="current":
            flags.append("impact-"+row["impact_status"])
        if row["review_status"]=="rejected":
            flags.append("rejected-record")
        if row.get("type")=="Result" and not runs:
            flags.append("missing-recorded-run")
    for run in runs:
        if run["status"]!="recorded":
            flags.append("run-"+run["status"])
        if run["synthetic"]:
            flags.append("synthetic-run")
        if run["artifact_integrity"]!="matches":
            flags.append("artifact-"+run["artifact_integrity"])
    return sorted(set(flags))


def _walk(seeds, adjacency):
    seen=set(seeds); queue=deque(sorted(seen)); edges={}
    while queue:
        current=queue.popleft()
        for nxt,edge in adjacency.get(current,[]):
            edges[digest(edge)]=edge
            if nxt not in seen:
                seen.add(nxt); queue.append(nxt)
    return sorted(seen), [edges[k] for k in sorted(edges)]


def _preview(root,state,targets,sections):
    validate_state(state,strict=True)
    brief=view(root,state)
    items={r["id"]:r for r in state["items"]}
    records={**items,**{r["id"]:r for r in state["sources"]}}
    targets=_ids(targets,"targets")
    sections=_ids(sections,"sections")
    if not targets:
        raise ResearchError("Select at least one actual final Claim or Milestone")
    if any(i not in items or items[i]["type"] not in ("Claim","Milestone") for i in targets):
        raise ResearchError("Targets must be existing Claim or Milestone IDs")
    available={r["key"]:r for r in brief["sections"]}
    if any(k not in SECTIONS or k not in available for k in sections):
        raise ResearchError("Select current confirmed brief sections only; review stale sections first")
    selected=[available[k] for k in SECTIONS if k in sections]
    seeds=set(targets)
    seeds.update(r["id"] for row in selected for r in row["refs"] if r["kind"]=="item")
    # Only actual typed edges; never traverse from a shared baseline to other
    # consumers, or from an old parent to all its descendants.
    scientific={}; idea={}
    def add(adj,source,target,edge):
        adj.setdefault(source,[]).append((target,edge))
    for r in state["relations"]:
        a,b,t=r["from"],r["to"],r["type"]
        edge={**r,"collection":"relations"}
        if t=="depends-on":
            add(scientific,a,b,edge)
        elif t in ("supports","contradicts","tests","implements","blocks","contributes-to"):
            add(scientific,b,a,edge)
        elif t in ("derived-from","revives","supersedes"):
            add(idea,a,b,edge)
        elif t=="member-of" and items[a]["type"] not in ("Baseline","DatasetOrMaterial","PriorWork"):
            # Shared resources may belong to many unrelated routes; do not
            # use their membership to infer selected route ancestry.
            add(idea,a,b,edge)
    for row in state["items"]:
        for ident in row.get("evidence_refs",[]):
            add(scientific,row["id"],ident,{"from":row["id"],"to":ident,"type":"references",
                "collection":"items.evidence_refs","scoped_evidence":False})
        if row["type"]=="ExperimentRun" and row["run"]["result_id"]:
            add(scientific,row["run"]["result_id"],row["id"],{"from":row["id"],
                "to":row["run"]["result_id"],"type":"produced-result","collection":"items.run"})
        if row.get("derived_from"):
            add(idea,row["id"],row["derived_from"],{"from":row["id"],"to":row["derived_from"],
                "type":"derived-from-pointer","collection":"items.derived_from"})
        if row["type"]=="Milestone":
            for criterion in row["milestone"]["criteria"]:
                for ident in criterion["evidence_refs"]:
                    add(scientific,row["id"],ident,{"from":ident,"to":row["id"],
                        "type":"criterion-evidence","collection":"items.milestone",
                        "criterion_id":criterion["id"]})
    for link in state["evidence_links"]:
        add(scientific,link["claim_id"],link["evidence_id"],{"from":link["evidence_id"],
            "to":link["claim_id"],"type":link["stance"],"collection":"evidence_links",
            "link_id":link["id"]})
    scientific_ids,scientific_edges=_walk(seeds,scientific)
    idea_ids,idea_edges=_walk(scientific_ids,idea)
    # Important: historical idea ancestors do not contribute scientific
    # evidence to the selected target merely by appearing in lineage.
    run_rows=[_run_check(root,items[i]) for i in scientific_ids
              if i in items and items[i]["type"]=="ExperimentRun"]
    runs_by_result={}
    for run in run_rows:
        runs_by_result.setdefault(run["id"],[]).append(run)
        if run["result_id"]:
            runs_by_result.setdefault(run["result_id"],[]).append(run)
    links=[]; gaps=[]
    claims=[i for i in scientific_ids if i in items and items[i]["type"]=="Claim"]
    for ident in claims:
        direct=[r for r in state["evidence_links"] if r["claim_id"]==ident]
        if not direct:
            gaps.append({"id":ident,"reason":"No explicit scoped claim-evidence links"})
        supporting=0
        for row in direct:
            source=records[row["evidence_id"]]
            flags=_evidence_flags(source,runs_by_result.get(source["id"],[]))
            if row["quality"] not in ("source-checked","experiment-observed"):
                flags.append("evidence-quality-"+row["quality"])
            if row["quality"]=="experiment-observed" and source.get("type")!="Result":
                flags.append("not-an-experiment-result")
            if row["quality"]=="source-checked" and source.get("verification_status")!="primary-inspected":
                flags.append("source-check-not-current")
            flags=sorted(set(flags))
            if row["stance"]=="supports" and not flags:
                supporting+=1
            links.append({**row,"review_flags":flags,
                "status":"review-required" if flags else "recorded-not-independently-validated"})
        if not supporting:
            gaps.append({"id":ident,"reason":"No unflagged scoped supporting record; review evidence"})
        if any(r["stance"]=="contradicts" for r in direct):
            gaps.append({"id":ident,"reason":"Contradiction recorded; compare scope and protocol"})
    milestones=[]
    for ident in scientific_ids:
        row=items.get(ident,{})
        if row.get("type")!="Milestone":
            continue
        criteria=[]
        for criterion in row["milestone"]["criteria"]:
            refs=[]
            for eid in criterion["evidence_refs"]:
                refs.append({"id":eid,"review_flags":_evidence_flags(records[eid],runs_by_result.get(eid,[]))})
            criteria.append({**criterion,"evidence_review":refs})
            if not refs or any(r["review_flags"] for r in refs):
                gaps.append({"id":ident,"reason":"Criterion "+criterion["id"]+" requires evidence review"})
        milestones.append({"id":ident,"accepted":row["milestone"]["accepted"],"criteria":criteria,
                           "approval_note":row["milestone"]["approval_note"]})
    for ident in sorted(seeds):
        row=items[ident]
        if row["lifecycle_status"]!="active" or row["impact_status"]!="current" or row["review_status"]!="user-confirmed":
            gaps.append({"id":ident,"reason":"Selected record is not active/current/human-confirmed"})
    relevant=set(idea_ids)
    events={e["event_id"]:e for e in state["events"]}
    traces=[]
    for row in state["items"]:
        if row["type"]!="DecisionTrace":
            continue
        trace=row["decision_trace"]
        if not (relevant.intersection(trace["claim_ids"]+trace["run_ids"]+[trace["decision_id"],row["id"]])):
            continue
        approval=events.get(trace.get("approval_event_id"))
        # Historical trace approval pointers are not bound to exact decision
        # version/scope. Never present them as such, even if IDs happen to match.
        traces.append({"id":row["id"],"review_status":row["review_status"],"trace":trace,
            "approval_pointer":({"event_id":approval["event_id"],"item_id":approval.get("item_id"),
                                 "actor":approval.get("actor"),"action":approval.get("action")} if approval else None),
            "approval_scope_verified":False,
            "warning":"Legacy approval pointer does not establish approval of this exact decision/version/scope"})
    provenance=[{k:e[k] for k in ("event_id","timestamp","action","actor","item_id","reason",
                                 "evolution_mode","anchors","approval_digest") if k in e}
                for e in state["events"] if e.get("item_id") in relevant and
                e["action"] in ("research-evolution-created","revival-candidate-created",
                                "status-changed","milestone-accepted","scratchpad-promoted",
                                "experiment-run-invalidated","impact-propagated")]
    sessions=[{"id":r["id"],"provider":r["provider"],
               "entity_ids":sorted(relevant.intersection(r["entity_ids"]))}
              for r in state["session_refs"] if relevant.intersection(r["entity_ids"])]
    for ident in targets:
        if not any(ident in t["trace"]["claim_ids"] or ident==t["trace"]["decision_id"] for t in traces):
            gaps.append({"id":ident,"reason":"No directly linked DecisionTrace for selected target"})
    if not selected:
        gaps.append({"id":"brief","reason":"No current brief sections selected"})
    for row in brief.get("pending_answers",[]):
        gaps.append({"id":row["ref"]["question_id"],"reason":row["reason"]})
    for row in brief["pending_review"]:
        gaps.append({"id":"brief:"+row["key"],"reason":row["reason"]})
    for row in milestones:
        if not row["accepted"]:
            gaps.append({"id":row["id"],"reason":"Milestone not accepted by researcher"})
    return {"schema_version":SCHEMA,"project_id":state["project"]["project_id"],
            "project_revision":state["project"]["revision"],"brief_revision":brief["revision"],
            "research_question":brief["research_question"],"targets":targets,"sections":selected,
            "scientific":{"nodes":[_record(records[i]) for i in scientific_ids],
                          "edges":scientific_edges,"claim_evidence":links,"runs":run_rows,"milestones":milestones},
            "evolution":{"nodes":[_record(records[i]) for i in idea_ids if i not in scientific_ids],
                         "edges":idea_edges},
            "decisions":{"traces":traces,"recorded_events":provenance,"session_refs":sessions},
            "gaps":gaps,"read_only":True,"scientific_validation":False,
            "warning":"Recorded relationships only. No inferred causality, final claim validation, reconstructed dialogue or inherited evidence."}


def preview(root,targets,sections):
    with workspace_lock(root):
        result=_preview(root,load(root),targets,sections)
        return {**result,"approval_digest":digest(result)}


def output_path(root):
    return paths(root)["root"]/"research"/"brief"/"paper-material.html"


def _render(data):
    from rich_text import svg_label
    esc=lambda value:html.escape(str(value),quote=True)
    def p(value):
        return '<div data-rn-rich>'+esc(value)+"</div>"
    def block(title,body):
        return "<details><summary>"+esc(title)+"</summary><div>"+body+"</div></details>"
    def obj(value):
        return "<pre>"+esc(json.dumps(value,ensure_ascii=False,indent=2))+"</pre>"
    labels={r["id"]:r.get("title",r["id"]) for r in data["scientific"]["nodes"]+data["evolution"]["nodes"]}
    def graph(edges):
        # Direction is explicitly the stored direction, not a new causal model.
        return "<ul>"+ "".join("<li><strong>"+esc(e["from"])+"</strong> "+esc(labels.get(e["from"],""))+
            " <span class=relation>"+esc(e["type"])+" → </span> <strong>"+esc(e["to"])+"</strong> "+
            esc(labels.get(e["to"],""))+" <small>"+esc(e["collection"])+"</small></li>" for e in edges)+"</ul>"
    def diagram(edges,seeds,kind):
        # Layout is only for reading: arrows preserve the recorded direction.
        if not edges:
            return p("暂无记录关系；不推断缺失路径。")
        ids=sorted({e[k] for e in edges for k in ("from","to")} | set(seeds))
        if len(ids)>60:
            return p("关系超过 60 个节点；完整关系见下方列表。")
        depth={i:0 for i in seeds}; queue=deque(seeds); neighbors={}
        for e in edges:
            neighbors.setdefault(e["from"],set()).add(e["to"])
            neighbors.setdefault(e["to"],set()).add(e["from"])
        while queue:
            i=queue.popleft()
            for other in sorted(neighbors.get(i,set())):
                if other not in depth:
                    depth[other]=min(depth[i]+1,5);queue.append(other)
        layers={}
        for i in ids:
            layers.setdefault(depth.get(i,0),[]).append(i)
        pos={}; width=(max(layers)+1)*240+24; height=max(len(v) for v in layers.values())*90+24
        for layer,group in sorted(layers.items()):
            for n,i in enumerate(group):
                pos[i]=(12+layer*240,12+n*90)
        lines=[]
        for e in edges:
            ax,ay=pos[e["from"]];bx,by=pos[e["to"]]
            color=("#a83751" if e["type"] in ("contradicts","blocks") else
                   "#7956a8" if kind=="idea" else "#317b82")
            direction=1 if bx>=ax else -1
            x1=ax+(174 if direction==1 else 0); x2=bx+(0 if direction==1 else 174)
            y1=ay+27;y2=by+27
            if ax==bx:
                x1=ax+174;x2=bx+174; bend=36
            else:
                bend=max(25,abs(x2-x1)//2)*direction
            path=f"M{x1} {y1} C{x1+bend} {y1} {x2-bend if ax!=bx else x2+bend} {y2} {x2} {y2}"
            lines.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.8" marker-end="url(#arrow-{kind})"><title>'+esc(e["from"]+" "+e["type"]+" "+e["to"])+'</title></path>')
        nodes=[]
        for i,(x,y) in pos.items():
            title=labels.get(i,i)
            # Raw SVG text does not support MathML consistently; avoid splitting TeX.
            short=svg_label(title,19)
            fill="#e3f2f1" if i in seeds else "#ffffff"
            nodes.append(f'<g><rect x="{x}" y="{y}" width="174" height="54" rx="7" fill="{fill}" stroke="#849aaa"/><text x="{x+9}" y="{y+19}" font-size="11" fill="#3c566b">'+esc(i)+'</text><text x="'+str(x+9)+'" y="'+str(y+38)+'" font-size="12" fill="#233649">'+esc(short)+'</text><title>'+esc(title)+'</title></g>')
        return '<div class="diagram"><svg role="img" aria-label="Recorded route '+kind+'" xmlns="http://www.w3.org/2000/svg" width="'+str(width)+'" height="'+str(height)+'" viewBox="0 0 '+str(width)+' '+str(height)+'"><defs><marker id="arrow-'+kind+'" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#657a8a"/></marker></defs>'+''.join(lines)+''.join(nodes)+'</svg></div>'+p("箭头为实际记录方向；节点位置只辅助阅读，不表示科学因果。")
    def evidence_table(rows):
        if not rows:
            return p("暂无明确的 scoped evidence links。")
        out=['<div class="table"><table><thead><tr><th>Claim</th><th>证据</th><th>关系 / 范围</th><th>质量 / 复核</th></tr></thead><tbody>']
        for r in rows:
            values=[r["claim_id"],r["evidence_id"],r["stance"]+" · "+r["scope"],
                    r["quality"]+" · "+(", ".join(r["review_flags"]) or "记录存在，非独立验证")]
            out.append("<tr>"+''.join("<td>"+esc(v)+"</td>" for v in values)+"</tr>")
        return ''.join(out)+"</tbody></table></div>"
    sections="".join(block(r["label"],p(r["text"])+obj(r["refs"])) for r in data["sections"])
    science=data["scientific"]
    body=block("01 当前确认的论文素材",sections or p("未选择当前章节"))
    body+=block("02 科学证据链 · 实际关系",diagram(science["edges"],data["targets"],"science")+graph(science["edges"])+
        block("Claim / Evidence 对照",evidence_table(science["claim_evidence"])+obj(science["claim_evidence"]))+
        block("实验记录与工件核验",obj(science["runs"]))+
        block("里程碑与验收标准",obj(science["milestones"]))+
        block("科研实体及当前状态",obj(science["nodes"])))
    body+=block("03 思路演化链 · 不继承证据",diagram(data["evolution"]["edges"],data["targets"],"idea")+graph(data["evolution"]["edges"])+
        block("历史来源",obj(data["evolution"]["nodes"])))
    body+=block("04 决策溯源链 · 仅记录",obj(data["decisions"]))
    body+=block("05 待复核与缺口 · "+str(len(data["gaps"]))+" 项",obj(data["gaps"]))
    from rich_text import inject
    return inject('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'">'
        '<title>Research Paper Material — Review</title><style>body{margin:0;background:#f4f7fa;color:#233649;font:16px/1.6 system-ui,sans-serif}main{max-width:960px;margin:auto;padding:24px}header,details{background:white;border:1px solid #dce4eb;border-radius:10px;padding:16px;margin:12px 0}header{border-top:4px solid #176a71}summary{cursor:pointer;font-weight:650}pre,p,li{white-space:pre-wrap;overflow-wrap:anywhere}pre{font-size:12px;background:#f5f7fa;padding:12px}small{color:#657a8a}.relation{color:#176a71;font-weight:600}h1{font-size:clamp(1.5rem,4vw,2rem)}.diagram,.table{overflow:auto;max-width:100%;margin:12px 0}.diagram{background:#f5f8fa;border:1px solid #dce4eb;border-radius:8px}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border-bottom:1px solid #dce4eb;text-align:left;padding:8px;vertical-align:top}</style></head><body><main><header>'
        '<small>RESEARCH LINEAGE · REVIEW PACKAGE</small><h1>最终科研路径与论文材料</h1>'+
        p(data["research_question"])+p("选定目标："+", ".join(data["targets"]))+
        p("项目修订 "+str(data["project_revision"])+" · 文档修订 "+str(data["brief_revision"]))+
        p(data["warning"])+p("用户确认的是材料选择，不是科学结论。离线快照，更新后需重新预览。")+
        '<small>Selection digest: '+esc(data["approval_digest"])+'</small></header>'+body+'</main></body></html>\n',hashed_csp=True)


def export(root,targets,sections,*,approval_digest,confirmed=False):
    if confirmed is not True:
        raise ResearchError("Explicit approval of exact route preview required")
    with workspace_lock(root):
        data=_preview(root,load(root),targets,sections)
        if approval_digest!=digest(data):
            raise ResearchError("Stale or mismatched route preview; inspect again")
        path=output_path(root)
        data["approval_digest"]=approval_digest
        atomic_text(path,_render(data))
        return {"path":str(path),"approval_digest":approval_digest,
                "gaps":len(data["gaps"]),"canonical_state_changed":False,
                "scientific_validation":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("preview","export"):
        a=sub.add_parser(name)
        a.add_argument("--target",action="append",required=True)
        a.add_argument("--section",action="append",default=[],choices=SECTIONS)
        if name=="export":
            a.add_argument("--approval-digest",required=True)
            a.add_argument("--confirm",action="store_true")
    args=p.parse_args()
    try:
        result=(preview(args.root,args.target,args.section) if args.command=="preview"
                else export(args.root,args.target,args.section,approval_digest=args.approval_digest,confirmed=args.confirm))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ResearchError,OSError,ValueError,KeyError,TypeError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
