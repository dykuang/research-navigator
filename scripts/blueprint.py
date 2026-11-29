#!/usr/bin/env python3
"""Explicit, standalone read-only research blueprint. No graph or Bridge required."""
from __future__ import annotations

import argparse
import html
import json
import re

from canvas_opportunity import digest
from rn_core import ResearchError, atomic_text, load, paths, validate_state, workspace_lock
from rn_interview import interview_path, read as read_interview
from research_brief import view, SECTIONS

SCHEMA = "research-blueprint-v1"


def output_path(root):
    return paths(root)["root"] / "research" / "brief" / "blueprint.html"


def _input(root):
    state = load(root)
    validate_state(state, strict=True)
    brief = view(root,state)
    interview = read_interview(root) if interview_path(root).exists() else None
    usable = interview and interview["status"] != "abandoned"
    questions = interview["questions"] if usable else []
    open_questions = [{"id":q["id"],"question":q["text"],"status":q["status"]}
                      for q in questions if q["status"]!="answered"]
    open_questions.extend({"id":r["ref"]["question_id"],"question":"Prior answer requires scope review",
                           "status":"scope-review"} for r in brief.get("pending_answers",[]))
    confirmed_count = brief["current_answer_count"]
    keys = {r["key"] for r in brief["sections"]}
    has_content = bool(brief["sections"] or brief["confirmed_answers"])
    # Conservative recommendation hint, not a claim of completeness or a
    # requirement to leave Grilling. User may explicitly export a partial plan.
    recommend = has_content and (confirmed_count>=2 or {"question","method"}<=keys)
    return {"schema_version":SCHEMA,"project_id":brief["project_id"],
            "name":state["project"]["name"],"brief":brief,
            "interview_status":interview["status"] if interview else "not-started",
            "interview_topic":interview["topic"] if usable else "",
            "open_questions":open_questions,"confirmed_count":confirmed_count,
            "next_decision":state["project"].get("next_decision",""),
            "has_confirmed_content":has_content,"recommendable":bool(recommend),
            "scientific_validation":False,"interview_exit_required":False}


def _escape(value):
    return html.escape(str(value if value is not None else ""),quote=True)


def _paragraph(value):
    return '<div class="prose" data-rn-rich>'+_escape(value)+'</div>'


def _ref(ref):
    return ref["interview_id"]+"/"+ref["question_id"] if ref["kind"]=="question" else ref["id"]


def _render(data):
    brief=data["brief"]
    sections={r["key"]:r for r in brief["sections"]}
    pending={r["key"]:r for r in brief["pending_review"]}
    modules=[]
    for number,(key,label) in enumerate(SECTIONS.items(),1):
        row=sections.get(key)
        if row:
            status="已确认"
            body=_paragraph(row["text"])+'<p class="source">确认来源：'+_escape(" · ".join(_ref(r) for r in row["refs"]))+' · '+_escape(row["confirmed_by"])+'</p>'
        elif key in pending:
            status="待复核"
            body=_paragraph(pending[key]["reason"])+'<p class="source">原章节已退出当前正文。</p>'
        else:
            status="待明确"
            body=_paragraph("暂无经确认的整理内容。可继续 Grilling，或让 Agent 提议整理现有已确认信息。")
        if key=="plan" and data["next_decision"]:
            body+='<h3>项目记录中的下一决策（非执行授权）</h3>'+_paragraph(data["next_decision"])
        modules.append((key,label,status,body,str(number).zfill(2)))
    answers=brief["confirmed_answers"]
    if answers:
        parts=[]
        for row in answers:
            body=_paragraph(row["answer"])
            if row.get("supplement"):
                body+='<h4>补充说明</h4>'+_paragraph(row["supplement"])
            body+='<p class="source">'+_escape(_ref(row["ref"]))+' · '+_escape(row["confirmed_by"])+'</p>'
            parts.append('<details class="question"><summary>'+_escape(row["question"])+'</summary>'+body+'</details>')
        modules.append(("answers","尚未整理的已确认信息",str(len(answers))+" 项",
                        '<p class="source">回答为访谈中的人工确认，不等于科学验证；研究范围变化时需重新审查。</p>'+"".join(parts),"↳"))
    if data["open_questions"]:
        body='<p class="source">以下内容仍待回答或复核，不属于已确认共识。</p><ul>'+''.join(
            '<li>'+_escape(q["question"])+' <span class="source">('+_escape(q["id"]+" · "+q["status"])+')</span></li>' for q in data["open_questions"])+'</ul>'
        modules.append(("open","仍待明确的问题",str(len(data["open_questions"]))+" 项",body,"?"))
    rows=[]
    for key,label,status,body,number in modules:
        rows.append('<details class="module" id="module-'+_escape(key)+'"><summary><span class="number">'+_escape(number)+'</span><span class="title">'+_escape(label)+'</span><span class="status">'+_escape(status)+'</span></summary><div class="content">'+body+'</div></details>')
    stamp="科研修订 "+str(brief["project_revision"])+" · 访谈修订 "+str(brief["interview_revision"] if brief["interview_revision"] is not None else "—")+" · 文档修订 "+str(brief["revision"])
    topic=brief["research_question"] or data["interview_topic"] or "尚未明确研究问题"
    css="""
:root{color-scheme:light;--ink:#203247;--muted:#5f7285;--line:#dce4eb;--accent:#176a71;--bg:#f4f7fa;font-family:system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--bg);line-height:1.7}main{max-width:900px;margin:auto;padding:40px 24px 60px}header{background:#fff;border:1px solid var(--line);border-top:5px solid var(--accent);border-radius:12px;padding:24px 28px;margin-bottom:24px}.eyebrow,.source,.stamp{color:var(--muted);font-size:.82rem;overflow-wrap:anywhere}.eyebrow{letter-spacing:.11em;font-weight:700}h1{font-size:clamp(1.65rem,4vw,2.35rem);line-height:1.2;margin:.35em 0}h2{font-size:1.22rem;margin:24px 0 10px}h3{font-size:1rem;margin:18px 0 6px}h4{margin:10px 0 4px}p{margin:.5em 0}.topic{font-size:1.08rem;font-weight:550;white-space:pre-wrap;overflow-wrap:anywhere}.notice{border-left:3px solid #8295a7;padding-left:12px;color:var(--muted);font-size:.9rem}.module{border:1px solid var(--line);border-radius:10px;background:#fff;margin:9px 0;overflow:hidden}.module>summary{display:flex;align-items:center;gap:13px;cursor:pointer;padding:14px 18px;list-style:none}.module>summary::-webkit-details-marker{display:none}.module>summary::after{content:"＋";color:var(--accent);font-weight:700}.module[open]>summary::after{content:"−"}.module[open]>summary{border-bottom:1px solid var(--line);background:#f9fbfc}.number{min-width:2ch;color:var(--accent);font-weight:700;font-variant-numeric:tabular-nums}.title{flex:1;font-weight:650}.status{font-size:.76rem;color:var(--muted);white-space:nowrap}.content{padding:16px 22px;overflow-wrap:anywhere}.prose{white-space:pre-wrap}.question{border-bottom:1px solid var(--line);padding:10px 0}.question summary{cursor:pointer;font-weight:600}.question:last-child{border-bottom:0}summary:focus-visible{outline:2px solid var(--accent);outline-offset:-3px}footer{margin-top:24px;color:var(--muted);font-size:.8rem}ul{padding-left:1.35em}@media(max-width:540px){main{padding:18px 12px 36px}header{padding:18px}.module>summary{padding:12px;gap:8px}.content{padding:12px 16px}.status{font-size:.7rem}}
"""
    from rich_text import inject
    return inject('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
            '<meta name="rn-blueprint-digest" content="'+digest(data)+'">'
            '<title>Research Blueprint Lite</title><style>'+css+'</style></head><body><main>'
            '<header><div class="eyebrow">RESEARCH BLUEPRINT · LITE</div><h1>'+_escape(data["name"])+'</h1>'
            '<p class="topic">'+_escape(topic)+'</p><p class="stamp">'+_escape(stamp)+'</p>'
            '<p class="notice">当前蓝图快照 · '+str(data["confirmed_count"])+' 项访谈回答已确认 · '+str(len(sections))+' 个整理章节 · '+str(len(data["open_questions"]))+' 个待明确问题。'
            '人工确认不等于科学验证；此页面不批准执行或结束访谈。</p></header>'
            '<h2>蓝图与计划概览</h2><p class="source">点击任一模块标题展开内容，其他模块可保持折叠。</p>'
            +''.join(rows)+'<footer>本地只读快照 · 内嵌离线公式渲染，无外部资源、无需画布或服务器。研究更新后请显式重新生成并重新打开。</footer>'
            '</main></body></html>\n',hashed_csp=True)


def _status(root,data):
    path=output_path(root)
    freshness="not-generated"
    if path.exists():
        text=path.read_text(encoding="utf-8")
        marker=re.search(r'<meta name="rn-blueprint-digest" content="([0-9a-f]{64})">',text)
        if marker is None:
            freshness="unrecognized"
        elif marker.group(1)!=digest(data):
            freshness="stale"
        else:
            freshness="fresh" if text==_render(data) else "modified"
    return {"path":str(path),"freshness":freshness,"recommendable":data["recommendable"],
            "should_suggest":data["recommendable"] and freshness in ("not-generated","stale"),
            "has_confirmed_content":data["has_confirmed_content"],"interview_exit_required":False,
            "confirmed_answers":data["confirmed_count"],"confirmed_sections":len(data["brief"]["sections"]),
            "open_questions":len(data["open_questions"]),"browser_reload_known":False}


def status(root):
    with workspace_lock(root):
        return _status(root,_input(root))


def preview(root):
    with workspace_lock(root):
        data=_input(root)
        return {"status":_status(root,data),"document":data,"preview_digest":digest(data),
                "read_only":True}


def build(root,*,confirmed=False,expected_digest=None):
    if confirmed is not True:
        raise ResearchError("Explicit user request or acceptance of blueprint generation required")
    with workspace_lock(root):
        data=_input(root)
        if not data["has_confirmed_content"]:
            raise ResearchError("No confirmed research information yet; continue Grilling")
        if expected_digest is not None and expected_digest!=digest(data):
            raise ResearchError("Blueprint preview changed; review the current inputs")
        result=_status(root,data)
        if result["freshness"]!="fresh":
            atomic_text(output_path(root),_render(data))
        return {**_status(root,data),"generated":result["freshness"]!="fresh",
                "canonical_state_changed":False,"canvas_generated":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("status")
    sub.add_parser("preview")
    a=sub.add_parser("build")
    a.add_argument("--confirm",action="store_true")
    a.add_argument("--expected-digest")
    args=p.parse_args()
    try:
        result=(status(args.root) if args.command=="status" else preview(args.root) if args.command=="preview"
                else build(args.root,confirmed=args.confirm,expected_digest=args.expected_digest))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ResearchError,OSError,ValueError,KeyError,TypeError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
