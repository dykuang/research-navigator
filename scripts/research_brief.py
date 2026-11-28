#!/usr/bin/env python3
"""Living confirmed research document; never a substitute for scientific evidence."""
from __future__ import annotations

import argparse
import json
import re

from canvas_opportunity import digest
from rn_core import (ResearchError, SCHEMA_VERSION, atomic_json, item_by_id,
                     load, now, paths, read_json, validate_state, workspace_lock)
from rn_interview import (interview_path, read as read_interview, _validate as validate_interview,
                          scope_digest as _scope, answer_scope_current)

SCHEMA = "research-brief-v1"
SECTIONS = {
    "question": "研究问题与目标",
    "background": "研究背景与知识缺口",
    "hypotheses": "核心假设与研究范围",
    "method": "方法与研究设计",
    "validation": "验证协议与有效证据",
    "plan": "执行计划与里程碑",
    "contributions": "当前贡献与主要结论",
    "limitations": "局限与未解决问题",
}
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
QID = re.compile(r"^Q-[0-9]+$")


def brief_path(root):
    return paths(root)["root"] / "research" / "brief" / "current.json"


def _text(value, name, maxlen=5000):
    if not isinstance(value, str) or not value.strip() or len(value) > maxlen:
        raise ResearchError("Invalid " + name)
    return value.strip()


def _interview(root):
    return read_interview(root) if interview_path(root).exists() else None


def _doc(root, state):
    default = {"schema_version": SCHEMA, "project_id": state["project"]["project_id"],
               "revision": 0, "sections": {}}
    path = brief_path(root)
    if not path.exists():
        return default
    doc = read_json(path)
    if (not isinstance(doc, dict) or set(doc) != set(default)
            or doc["schema_version"] != SCHEMA or doc["project_id"] != default["project_id"]
            or type(doc["revision"]) is not int or doc["revision"] < 0
            or not isinstance(doc["sections"], dict) or set(doc["sections"]) - set(SECTIONS)):
        raise ResearchError("Invalid or foreign research brief")
    for key, row in doc["sections"].items():
        if (not isinstance(row, dict) or set(row) != {"text","anchors","confirmed_by","confirmed_at",
                    "scope_digest","interview_id","approval_digest"}
                or row["confirmed_by"] not in ("user","mentor")
                or not isinstance(row["anchors"], list) or not row["anchors"]
                or not isinstance(row["confirmed_at"], str)
                or not isinstance(row["scope_digest"], str)
                or not isinstance(row["approval_digest"], str)
                or (row["interview_id"] is not None and not isinstance(row["interview_id"], str))):
            raise ResearchError("Invalid brief section: " + key)
        _text(row["text"], "section text")
        for anchor in row["anchors"]:
            if not isinstance(anchor, dict) or set(anchor) != {"ref","digest"} or not isinstance(anchor["digest"], str):
                raise ResearchError("Invalid brief anchor")
            _normalize_ref(anchor["ref"])
    return doc


def _normalize_ref(ref):
    if not isinstance(ref, dict):
        raise ResearchError("Anchor must be an object")
    if ref.get("kind") == "question" and set(ref) == {"kind","interview_id","question_id"}:
        iid, qid = ref["interview_id"], ref["question_id"]
        if not isinstance(iid,str) or not UUID.fullmatch(iid) or not isinstance(qid,str) or not QID.fullmatch(qid):
            raise ResearchError("Invalid interview reference")
        return {"kind":"question","interview_id":iid,"question_id":qid}
    if ref.get("kind") == "item" and set(ref) == {"kind","id"}:
        return {"kind":"item","id":_text(ref["id"], "item ID", 100)}
    raise ResearchError("Use an exact confirmed question or current human-confirmed item reference")


def _question_fields(q):
    return {k:q.get(k) for k in ("id","text","answer","status","confirmed_by","selected_option_id",
                                  "custom_answer","supplement","depends_on","answered_at")}


def _resolve(root, state, interview, ref):
    ref = _normalize_ref(ref)
    if ref["kind"] == "item":
        row = item_by_id(state, ref["id"])
        if (row["lifecycle_status"] != "active" or row["impact_status"] != "current"
                or row["review_status"] != "user-confirmed"):
            raise ResearchError("Item is not active, current and human-confirmed: " + ref["id"])
        return {"ref":ref,"digest":digest(row)}, {"title":row["title"],"type":row["type"],
                 "epistemic_status":row["epistemic_status"],"outcome":row["outcome"]}
    iid = ref["interview_id"]
    if interview and interview["interview_id"] == iid:
        doc = interview
    else:
        path = interview_path(root).parent / "archive" / (iid+".json")
        doc = read_json(path)
        validate_interview(doc, state["project"])
        if doc["interview_id"] != iid or doc["status"] != "completed":
            raise ResearchError("Only completed historical interviews may anchor a current brief")
    if doc["status"] == "abandoned":
        raise ResearchError("Abandoned interview cannot anchor current brief")
    q = next((q for q in doc["questions"] if q["id"] == ref["question_id"]), None)
    if not q or q["status"] != "answered" or q["confirmed_by"] not in ("user","mentor"):
        raise ResearchError("Question is not currently confirmed")
    return {"ref":ref,"digest":digest(_question_fields(q))}, {"question":q["text"],"answer":q["answer"],
                 "scope_current":answer_scope_current(state,doc,q["id"]),
                 "requires_explicit_carry_forward":not answer_scope_current(state,doc,q["id"]),
                 "supplement":q.get("supplement"),"confirmed_by":q["confirmed_by"]}


def _section_status(root,state,interview,row):
    if row["scope_digest"] != _scope(state):
        return "Research question changed; review required"
    iid = interview["interview_id"] if interview else None
    if row["interview_id"] != iid:
        return "Interview restarted; explicitly review carried-forward information"
    for anchor in row["anchors"]:
        try:
            current,_ = _resolve(root,state,interview,anchor["ref"])
            if current != anchor:
                return "Confirmed source changed; review required"
        except (ResearchError,OSError,ValueError,KeyError,TypeError):
            return "Source no longer confirmed or available; review required"
    return None


def view(root, state=None):
    state = state if state is not None else load(root)
    doc = _doc(root,state)
    interview = _interview(root)
    current, pending, covered = [], [], set()
    for key,label in SECTIONS.items():
        row = doc["sections"].get(key)
        if not row:
            continue
        reason = _section_status(root,state,interview,row)
        if reason:
            # Stale prose stays in project-local file for explicit review but
            # does not enter the current document or paper export.
            pending.append({"key":key,"label":label,"reason":reason})
            continue
        refs = [a["ref"] for a in row["anchors"]]
        current.append({"key":key,"label":label,"text":row["text"],"refs":refs,
                        "confirmed_by":row["confirmed_by"],"confirmed_at":row["confirmed_at"]})
        covered.update((r["interview_id"],r["question_id"]) for r in refs if r["kind"]=="question")
    answers, pending_answers = [], []
    current_answer_count = 0
    if interview and interview["status"] != "abandoned":
        iid = interview["interview_id"]
        for q in interview["questions"]:
            if q["status"] != "answered" or q["confirmed_by"] not in ("user","mentor"):
                continue
            if not answer_scope_current(state,interview,q["id"]):
                if (iid,q["id"]) not in covered:
                    pending_answers.append({"ref":{"kind":"question","interview_id":iid,"question_id":q["id"]},
                                            "reason":"Research scope changed or legacy scope unverified; reconfirm or explicitly curate before reuse"})
                continue
            current_answer_count += 1
            if (iid,q["id"]) in covered:
                continue
            answers.append({"ref":{"kind":"question","interview_id":iid,"question_id":q["id"]},
                            "question":q["text"],"answer":q["answer"],
                            "supplement":q.get("supplement"),"confirmed_by":q["confirmed_by"]})
    return {"schema_version":SCHEMA,"project_id":doc["project_id"],"revision":doc["revision"],
            "project_revision":state["project"]["revision"],"research_question":state["project"].get("research_question",""),
            "interview_id":interview["interview_id"] if interview else None,
            "interview_revision":interview["revision"] if interview else None,
            "sections":current,"confirmed_answers":answers,"pending_review":pending,
            "pending_answers":pending_answers,"current_answer_count":current_answer_count,
            "confirmation_is_not_scientific_validation":True}


def _preview(root,state,doc,interview,section,text,refs,actor):
    if section not in SECTIONS or actor not in ("user","mentor"):
        raise ResearchError("Known section and human actor required")
    text = _text(text,"section text")
    if not isinstance(refs,list) or not refs or len(refs)>50:
        raise ResearchError("Select 1–50 exact confirmed sources")
    refs = [_normalize_ref(r) for r in refs]
    if len({digest(r) for r in refs})!=len(refs):
        raise ResearchError("Duplicate brief source")
    resolved = [_resolve(root,state,interview,ref) for ref in refs]
    anchors = [pair[0] for pair in resolved]
    iid = interview["interview_id"] if interview else None
    request = {"section":section,"text":text,"refs":refs,"actor":actor}
    approval = digest({"request":request,"anchors":anchors,"doc":doc,
                       "scope":_scope(state),"interview_id":iid})
    return {"request":request,"anchors":anchors,"sources":[pair[1] for pair in resolved],
            "prior":doc["sections"].get(section),"approval_digest":approval,
            "brief_revision":doc["revision"],"scope_digest":_scope(state),"interview_id":iid,
            "confirmation_is_not_scientific_validation":True,"read_only":True}


def preview(root, section, text, refs, actor="user"):
    with workspace_lock(root):
        state=load(root)
        validate_state(state,strict=True)
        return _preview(root,state,_doc(root,state),_interview(root),section,text,refs,actor)


def apply(root,section,text,refs,*,approval_digest,confirmed=False,actor="user"):
    if confirmed is not True:
        raise ResearchError("Explicit human approval of current brief text required")
    with workspace_lock(root):
        state=load(root)
        validate_state(state,strict=True)
        if state["project"]["schema_version"]!=SCHEMA_VERSION:
            raise ResearchError("Explicit existing schema migration required")
        doc=_doc(root,state)
        plan=_preview(root,state,doc,_interview(root),section,text,refs,actor)
        if plan["approval_digest"]!=approval_digest:
            raise ResearchError("Stale or mismatched brief preview; review again")
        doc["sections"][section]={"text":plan["request"]["text"],"anchors":plan["anchors"],
             "confirmed_by":actor,"confirmed_at":now(),"scope_digest":plan["scope_digest"],
             "interview_id":plan["interview_id"],"approval_digest":approval_digest}
        doc["revision"]+=1
        atomic_json(brief_path(root),doc)
        return view(root,state)


def projection(root,state=None):
    """Optional read-only projection; corruption must not break other workspaces."""
    try:
        return view(root,state)
    except (ResearchError,OSError,ValueError,KeyError,TypeError):
        return {"sections":[],"confirmed_answers":[],"pending_review":[],
                "warning":"Research brief unavailable; inspect project-local source records",
                "confirmation_is_not_scientific_validation":True}


def markdown(doc):
    # Plain text from confirmed records, not generated academic claims.
    lines=["# 当前科研主线","", "研究问题（项目记录）："+doc["research_question"],
           "", "人工确认的研究计划/信息，不等于独立科学验证。",""]
    for row in doc["sections"]:
        lines += ["## "+row["label"],"",row["text"],"",
                  "来源："+", ".join((r["interview_id"]+"/"+r["question_id"]) if r["kind"]=="question" else r["id"] for r in row["refs"]),"",""]
    if doc["confirmed_answers"]:
        lines+=["## 尚未整理进章节的已确认信息",""]
        for row in doc["confirmed_answers"]:
            lines+=["- "+row["question"]+"："+row["answer"]+("（补充："+row["supplement"]+"）" if row["supplement"] else "")]
    if doc["pending_review"]:
        lines+=["","## 待复核章节（不纳入正文）",""]+["- "+r["label"]+"："+r["reason"] for r in doc["pending_review"]]
    if doc.get("pending_answers"):
        lines+=["","## 待复核的访谈回答（不纳入正文）",""]+["- "+r["ref"]["question_id"]+"："+r["reason"] for r in doc["pending_answers"]]
    return "\n".join(lines)+"\n"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("status")
    sub.add_parser("markdown")
    for name in ("preview","apply"):
        a=sub.add_parser(name)
        a.add_argument("--section",choices=SECTIONS,required=True)
        a.add_argument("--text",required=True)
        a.add_argument("--refs-json",required=True)
        a.add_argument("--actor",choices=("user","mentor"),default="user")
        if name=="apply":
            a.add_argument("--approval-digest",required=True)
            a.add_argument("--confirm",action="store_true")
    a=p.parse_args()
    try:
        if a.command=="markdown":
            print(markdown(view(a.root)),end="")
            return
        if a.command=="status":
            result=view(a.root)
        elif a.command=="preview":
            result=preview(a.root,a.section,a.text,json.loads(a.refs_json),a.actor)
        else:
            result=apply(a.root,a.section,a.text,json.loads(a.refs_json),
                         approval_digest=a.approval_digest,confirmed=a.confirm,actor=a.actor)
            from canvas_lifecycle import report_after_mutation
            report_after_mutation(a.root)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ResearchError,OSError,ValueError,KeyError,TypeError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
