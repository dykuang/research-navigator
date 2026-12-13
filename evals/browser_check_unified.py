#!/usr/bin/env python3
"""Real Chromium v0.6 unified sockets, modal and approval smoke; temporary data only."""
from pathlib import Path
import json
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import init_project, add_item, add_relation, change_status, load
from rn_domain import create_milestone, create_session, session_entity_link
from rn_interview import start, add_questions, answer, read
from rn_proposals import approve_proposal
from unified_graph import unified_graph, read_context
from build_canvas import build_canvas
from local_editor import create_handler

def question():
    return {"text":"Which falsifiable research objective?","why":"Defines limits",
            "options":"accuracy vs cost",
            "recommendation":"Start with a small baseline",
            "lowest_cost_check":"Toy comparison",
            "depends_on":[],
            "choices":[{"id":"a","label":"Accuracy","description":"Improve F1"},
                       {"id":"b","label":"Cost","description":"Less compute"}]}

def main():
    with tempfile.TemporaryDirectory(prefix="rn-v06-unified-browser-") as folder:
        root=Path(folder)
        init_project(root,"SYNTHETIC unified workspace")
        idea=add_item(root,kind="Idea",title="Synthetic research idea",module="topic")
        milestone=create_milestone(root,"Synthetic scientific milestone",["Result documented"])
        session=create_session(root,"deepseek","toy-workspace","synthetic-session-ref")
        session_entity_link(root,session["id"],idea["id"],"discussion")
        start(root,topic="Synthetic Grilling round")
        add_questions(root,[question()])
        interview=read(root)["interview_id"]
        answer(root,"Q-0001",choice_id="other",
               custom_answer="More robust transfer",
               supplement="Only synthetic discussion")
        original=load(root)
        canvas=build_canvas(root)
        assert (canvas.parent/"unified.html").exists()
        graph=unified_graph(root)
        assert len(graph["nodes"])>=7
        source="question:"+interview+"-Q-0001"
        target="item:"+idea["id"]
        server=ThreadingHTTPServer(("127.0.0.1",0),object)
        port=server.server_address[1]
        token="SYNTHETIC-V06-CAPABILITY"
        server.RequestHandlerClass=create_handler(root,token,port)
        server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser=playwright.chromium.launch(headless=True)
                page=browser.new_page(viewport={"width":1450,"height":920})
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                base=f"http://127.0.0.1:{port}"
                # No project secrets or node text in unguarded shell.
                shell=page.request.get(base+"/unified")
                assert shell.status==200
                assert "More robust transfer" not in shell.text()
                forbidden=page.request.get(base+"/api/unified-graph")
                assert forbidden.status==403
                page.goto(base+"/unified#token="+token)
                expect(page.locator("#projectName")).to_contain_text("实时修订")
                expect(page.locator("#stageOverview")).to_be_visible()
                expect(page.locator(".node")).to_have_count(0)
                page.locator("#classicCanvasLink").click()
                expect(page).to_have_url(base+"/canvas")
                page.locator("#unifiedNav").click()
                expect(page).to_have_url(base+"/unified")
                expect(page.locator("#projectName")).to_contain_text("实时修订")
                page.locator("#briefLink").click()
                expect(page).to_have_url(base+"/dashboard/index.html#brief")
                expect(page.locator("#view-brief")).to_be_visible()
                page.locator('[data-view="items"]').click()
                page.locator('#itemsRows [data-open="'+idea["id"]+'"]').click()
                page.locator("#locate-item").click()
                expect(page.locator("#projectName")).to_contain_text("实时修订")
                expect(page.locator("#details")).to_contain_text(idea["title"])
                page.locator("#briefLink").click()
                expect(page.locator("#view-brief")).to_be_visible()
                page.locator("#canvasNav").click()
                expect(page).to_have_url(base+"/unified")
                expect(page.locator("#projectName")).to_contain_text("实时修订")
                page.locator("#view").select_option("all")
                page.locator('[data-node="'+source+'"]').wait_for()
                expect(page.locator("#projectName")).to_contain_text("节点")
                assert "Unified Research Node Editor" in page.title()
                assert page.locator('[data-node="criterion:'+milestone["id"]+'-C-001"]').count()==1
                assert page.locator('[data-node="session:'+session["id"]+'"]').count()==1
                page.locator("#view").select_option("interview")
                assert page.locator('[data-node="'+source+'"]').is_visible()
                page.locator("#view").select_option("all")
                # Grilling cards are included in the SAME editor. Drafts never write.
                before_interview=read(root)
                page.locator('[data-node="'+source+'"]').click()
                editor=page.locator("#details .interview-choices")
                expect(editor).to_be_visible()
                editor.get_by_role("radio",name=__import__("re").compile("其他")).check()
                editor.locator('textarea[aria-label="Grilling 自定义答案"]').fill("Original alternative hypothesis")
                editor.locator('textarea[aria-label="Grilling 补充说明"]').fill("Optional boundary condition")
                editor.get_by_role("button",name="生成回答草案（不会保存）").click()
                expect(editor.locator("pre")).to_contain_text("Original alternative hypothesis")
                expect(editor.locator("pre")).to_contain_text("Optional boundary condition")
                assert read(root)==before_interview
                if not page.locator("#sessionInspector").evaluate("panel => panel.open"):
                    page.locator("#sessionInspector summary").click()
                page.locator("#sessionProviderFilter").select_option("deepseek")
                page.locator('[data-node="item:'+idea["id"]+'"]').click()
                expect(page.locator("#sessionRecords")).to_contain_text("deepseek")
                page.locator("#sessionProviderFilter").select_option("")
                page.locator("#search").fill("Scientific Milestone".lower())
                assert page.locator(".node").count()>=1
                page.locator("#search").fill("")
                # Type-safe port-to-port connection. Preview/queue cannot mutate science.
                page.locator('[data-output-node="'+source+'"]').click()
                page.locator('[data-input-node="'+target+'"]').click()
                assert "link-context"==page.locator("#semanticOperation").input_value()
                params=json.loads(page.locator("#semanticParams").input_value())
                assert params["from"]==source and params["to"]==target
                assert params["relation"]=="addresses"
                page.locator("#previewSemantic").click()
                expect(page.locator("#queueSemantic")).to_be_enabled()
                assert load(root)==original
                page.locator("#queueSemantic").click()
                expect(page.locator("#semanticState")).to_contain_text("待终端审批")
                assert read_context(root)["revision"]==0
                pending=sorted((root/"research"/"canvas"/"proposals").glob("*.json"))
                assert len(pending)==1
                pid=pending[0].stem
                # Test simulates an operator's *terminal-reviewed* explicit approval.
                approve_proposal(root,pid,confirmed=True)
                page.locator("#refreshSemantic").click()
                expect(page.locator("#contextLinks option")).to_have_count(2)
                assert read_context(root)["revision"]==1
                assert load(root)==original
                # Explicit unlink is also human gated.
                page.locator("#contextLinks").select_option(index=1)
                page.locator("#prepareUnlinkContext").click()
                page.locator("#previewSemantic").click()
                expect(page.locator("#queueSemantic")).to_be_enabled()
                page.locator("#queueSemantic").click()
                expect(page.locator("#semanticState")).to_contain_text("待终端审批")
                pending=[p for p in (root/"research"/"canvas"/"proposals").glob("*.json")
                         if json.loads(p.read_text(encoding="utf-8"))["status"]=="pending"]
                assert len(pending)==1
                approve_proposal(root,pending[0].stem,confirmed=True)
                page.locator("#refreshSemantic").click()
                assert read_context(root)["links"]==[]
                assert load(root)==original
                # Link a provider-specific SessionRef to the Grilling question.
                page.locator('[data-output-node="session:'+session["id"]+'"]').click()
                page.locator('[data-input-node="'+source+'"]').click()
                params=json.loads(page.locator("#semanticParams").input_value())
                assert params["relation"]=="discussed-in-session"
                assert params["from"]=="session:"+session["id"]
                page.locator("#previewSemantic").click()
                expect(page.locator("#queueSemantic")).to_be_enabled()
                page.locator("#queueSemantic").click()
                expect(page.locator("#semanticState")).to_contain_text("待终端审批")
                pending=[p for p in (root/"research"/"canvas"/"proposals").glob("*.json")
                         if json.loads(p.read_text(encoding="utf-8"))["status"]=="pending"]
                assert len(pending)==1
                approve_proposal(root,pending[0].stem,confirmed=True)
                page.locator("#refreshSemantic").click()
                page.locator('[data-node="'+source+'"]').click()
                if not page.locator("#sessionInspector").evaluate("panel => panel.open"):
                    page.locator("#sessionInspector summary").click()
                page.locator("#sessionProviderFilter").select_option("deepseek")
                expect(page.locator("#sessionRecords")).to_contain_text("deepseek")
                page.locator("#sessionProviderFilter").select_option("")
                assert load(root)==original
                # Narrow viewport keeps inspector accessible.
                page.set_viewport_size({"width":385,"height":800})
                page.locator("#mobileInspectorToggle").click()
                expect(page.locator("#inspector")).to_have_class(__import__("re").compile("open"))
                page.locator("#closeMobileInspector").click()
                assert not errors,errors
                browser.close()
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5)
    assert not Path(folder).exists(),"synthetic project not cleaned"
    print("PASS: unified Chromium sockets, full protected proposal cycle, read-only offline, mobile, SessionRef and cleanup")


def check_focused_views():
    """Follow a task from the dashboard and recover from a filtered canvas."""
    from build_dashboard import build
    with tempfile.TemporaryDirectory(prefix="rn-focus-") as folder, sync_playwright() as pw:
        root = Path(folder)
        init_project(root, "SYNTHETIC focused project")
        task = add_item(root, kind="Task", title="Check the toy comparison", module="experiment",
                        next_action="Review synthetic inputs")
        hypothesis = add_item(root, kind="Hypothesis", title="Pending synthetic claim", module="topic")
        add_relation(root, task["id"], hypothesis["id"], "depends-on")
        parked = add_item(root, kind="Idea", title="Parked", module="topic",
                          next_action="Do not schedule")
        change_status(root, parked["id"], "lifecycle_status", "parked", "Insufficient toy data",
                      actor="user", failure_scope="Synthetic example", revival_triggers="New data")
        before = load(root)
        dashboard = build(root, require_unified=True)
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1366, "height": 800})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        try:
            page.goto(dashboard.as_uri())
            expect(page.locator("#actionCount")).to_have_text("1")
            page.locator("#nextSteps .work-row").click()
            expect(page.locator("#drawerContent")).to_contain_text(task["id"])
            page.keyboard.press("Escape")
            expect(page.locator("#nextSteps .work-row")).to_be_focused()
            page.locator("#role").select_option("mentor")
            expect(page.locator("#queues > div").first).to_have_id("reviewCard")
            page.locator('[data-view="items"]').click()
            expect(page.locator("#hero")).to_be_hidden()
            page.locator("#search").fill("no such task")
            expect(page.locator("#itemsEmpty")).to_be_visible()
            page.locator("#clearItems").click()
            expect(page.locator("#itemsRows tr")).to_have_count(3)
            page.go_back()
            expect(page.locator("#hero")).to_be_visible()
            page.locator("#nextSteps .work-row").click()
            page.locator("#locate-item").click()
            expect(page.locator(".node.selected")).to_contain_text(task["title"])
            page.locator(".linked-record").click()
            expect(page.locator(".node.selected")).to_contain_text(hypothesis["title"])
            page.locator("#clearFilters").click()
            expect(page.locator("#stageOverview")).to_be_visible()
            expect(page.locator("#toolbar")).to_be_hidden()
            expect(page.locator("#semanticParams")).to_be_hidden()
            page.locator("#task-list button").first.click()
            expect(page.locator("#details")).to_contain_text("Review synthetic inputs")
            page.locator("#search").fill("no such task")
            expect(page.locator("#noResults")).to_be_visible()
            expect(page.locator("#selection")).to_be_hidden()
            page.locator("#showAll").click()
            expect(page.locator(".node")).to_have_count(3)
            page.locator("#clearFilters").click()
            page.set_viewport_size({"width": 390, "height": 844})
            expect(page.locator("#tools")).to_be_hidden()
            page.locator("#mobileTools").click()
            expect(page.locator("#tools")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors
            assert load(root) == before
        finally:
            browser.close()
    print("PASS: dashboard actions, review order, keyboard, search recovery and mobile tools")


def check_offline_lifecycle():
    """Real Chromium: a loaded offline page stays old until explicit reload."""
    from canvas_lifecycle import generate, inspect, canvas_path
    with tempfile.TemporaryDirectory(prefix="rn-v061-offline-browser-") as folder:
        root = Path(folder)
        init_project(root, "SYNTHETIC offline lifecycle")
        hostile = add_item(root, kind="Idea", module="topic",
                           title="</script><script>window.rnInjected=true</script>")
        first = generate(root, confirmed=True)
        assert first["freshness"] == "fresh", first
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(canvas_path(root).as_uri())
                expect(page.locator("#rn-snapshot-provenance")).to_contain_text("unknown offline")
                page.locator("#view").select_option("all")
                expect(page.locator('[data-node="item:'+hostile["id"]+'"]')).to_have_count(1)
                assert page.evaluate("window.rnInjected === undefined")
                new = add_item(root, kind="Idea", module="topic", title="New synthetic idea")
                assert inspect(root)["freshness"] == "stale"
                assert generate(root, confirmed=True)["freshness"] == "fresh"
                selector = '[data-node="item:'+new["id"]+'"]'
                assert page.locator(selector).count() == 0
                page.reload()
                page.locator("#view").select_option("all")
                expect(page.locator(selector)).to_have_count(1)
                assert not errors, errors
            finally:
                browser.close()
    assert not Path(folder).exists()
    print("PASS: offline lifecycle provenance, explicit reload, escaped title and cleanup")


def check_evolution_workspace():
    """Real Chromium: focus/compare/lineage are presentation-only."""
    from research_workspace import set_focus
    from research_checkpoint import create
    from research_scratchpad import add
    from research_evolution import preview, apply
    from canvas_lifecycle import generate, canvas_path
    from rn_domain import create_branch
    from rn_core import add_relation
    with tempfile.TemporaryDirectory(prefix="rn-v07-browser-") as folder:
        root = Path(folder)
        init_project(root, "SYNTHETIC evolution UI")
        a = create_branch(root, "Route A", "Compare toy A", ["Stop"])
        b = create_branch(root, "Route B", "Compare toy B", ["Stop"])
        baseline = add_item(root, kind="Baseline", module="literature", title="Shared control")
        for parent in (a,b):
            add_relation(root, baseline["id"], parent["id"], "member-of")
        cp = create(root, "Historical anchor", confirmed=True)
        add(root, "PRIVATE_DRAFT_NOT_FOR_CANVAS")
        spec = {"mode": "recombine", "parents": [a["id"],b["id"]], "title": "Route D",
                "description": "SYNTHETIC", "reason": "Compare alternatives", "goal": "Toy D",
                "stop_conditions": ["Stop"], "shared_ids": [baseline["id"]]}
        plan = preview(root, spec)
        d = apply(root, spec, approval_digest=plan["approval_digest"], confirmed=True)["candidate"]
        set_focus(root, d["id"], expected_revision=0, confirmed=True)
        before = load(root)
        assert generate(root, confirmed=True)["freshness"] == "fresh"
        assert "PRIVATE_DRAFT_NOT_FOR_CANVAS" not in canvas_path(root).read_text(encoding="utf-8")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(canvas_path(root).as_uri())
                expect(page.locator("#stageOverview")).to_be_visible()
                expect(page.locator(".node")).to_have_count(0)
                page.locator('[data-expand-stage="pivot"]').click()
                expect(page.locator('[data-node="item:'+d["id"]+'"]')).to_have_count(1)
                expect(page.locator('[data-node="item:'+baseline["id"]+'"]')).to_have_count(0)
                page.locator('#stageNav [data-stage="literature"]').click()
                expect(page.locator('[data-node="item:'+baseline["id"]+'"]')).to_have_count(1)
                expect(page.locator('[data-relation="member-of"]')).to_have_count(3)
                page.locator("#collapseStages").click()
                expect(page.locator("#stageOverview")).to_be_visible()
                page.locator("#classicCanvasLink").click()
                expect(page).to_have_url((root/"research/canvas/index.html").as_uri())
                page.locator("#unifiedNav").click()
                expect(page).to_have_url(canvas_path(root).as_uri())
                page.locator("#briefLink").click()
                expect(page.locator("#view-brief")).to_be_visible()
                page.locator("#canvasNav").click()
                expect(page).to_have_url(canvas_path(root).as_uri())
                expect(page.locator("#evolutionRoute")).to_have_value("item:"+d["id"])
                page.locator("#view").select_option("focus")
                expect(page.locator('[data-node="item:'+baseline["id"]+'"]')).to_have_count(1)
                expect(page.locator('[data-node="item:'+a["id"]+'"]')).to_have_count(0)
                page.locator("#compareRoute").select_option("item:"+a["id"])
                expect(page.locator("#evolutionSummary")).to_contain_text("共享成员 1")
                expect(page.locator('[data-node="item:'+a["id"]+'"]')).to_have_count(1)
                page.locator("#compareRoute").select_option("")
                page.locator("#view").select_option("lineage")
                for parent in (a,b,d):
                    expect(page.locator('[data-node="item:'+parent["id"]+'"]')).to_have_count(1)
                expect(page.locator('[data-node="item:'+baseline["id"]+'"]')).to_have_count(0)
                page.locator("#evolutionHistory summary").click()
                expect(page.locator("#checkpointHistory")).to_contain_text("Historical anchor")
                expect(page.locator("#lineageHistory")).to_contain_text("recombine")
                assert not errors, errors
                assert load(root) == before
            finally:
                browser.close()
    assert not Path(folder).exists()
    print("PASS: evolution workspace focus, compare, lineage, checkpoint history, privacy and cleanup")

def check_blueprint_lite():
    from blueprint import build, output_path
    with tempfile.TemporaryDirectory(prefix="rn-lite-browser-") as folder:
        root=Path(folder)
        init_project(root,"SYNTHETIC Lite","Toy research question")
        start(root,topic="Toy design")
        add_questions(root,[question()])
        answer(root,"Q-0001",choice_id="other",custom_answer="Private synthetic confirmed content",
               supplement="Scope only")
        before=load(root)
        interview=read(root)
        build(root,confirmed=True)
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(headless=True)
            try:
                page=browser.new_page(viewport={"width":390,"height":844})
                errors=[]
                requests=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("request",lambda req:requests.append(req.url))
                page.goto(output_path(root).as_uri())
                expect(page.locator("h1")).to_have_text("SYNTHETIC Lite")
                expect(page.locator("details[open]")).to_have_count(0)
                expect(page.get_by_text("Private synthetic confirmed content",exact=True)).to_be_hidden()
                page.locator("#module-answers > summary").click()
                expect(page.locator("#module-answers")).to_have_attribute("open","")
                expect(page.get_by_text("Private synthetic confirmed content",exact=True)).to_be_hidden()
                page.locator("#module-answers .question > summary").click()
                expect(page.get_by_text("Private synthetic confirmed content",exact=True)).to_be_visible()
                page.locator("#module-plan > summary").click()
                expect(page.locator("#module-plan")).to_have_attribute("open","")
                page.locator("#module-answers > summary").click()
                expect(page.get_by_text("Private synthetic confirmed content",exact=True)).to_be_hidden()
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert not any(url.startswith(("http:","https:")) for url in requests),requests
                assert not errors,errors
                assert load(root)==before and read(root)==interview
                assert not (root/"research/canvas").exists()
            finally:
                browser.close()
    assert not Path(folder).exists()
    print("PASS: Blueprint Lite overview, nested disclosure, mobile, no external requests or science writes")

def check_paper_material():
    from research_lineage import preview, export, output_path
    from rn_core import add_relation
    with tempfile.TemporaryDirectory(prefix="rn-lineage-browser-") as folder:
        root=Path(folder)
        init_project(root,"SYNTHETIC paper","Toy question")
        claim=add_item(root,kind="Claim",module="synthesis",title="Selected candidate")
        method=add_item(root,kind="Method",module="experiment",title="Toy method")
        add_relation(root,claim["id"],method["id"],"depends-on")
        before=load(root)
        report=preview(root,[claim["id"]],[])
        export(root,[claim["id"]],[],approval_digest=report["approval_digest"],confirmed=True)
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(headless=True)
            try:
                page=browser.new_page(viewport={"width":1100,"height":800})
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(output_path(root).as_uri())
                expect(page.locator("details[open]")).to_have_count(0)
                page.get_by_text("02 科学证据链 · 实际关系",exact=True).click()
                expect(page.locator('svg[aria-label="Recorded route science"]')).to_be_visible()
                expect(page.locator('svg[aria-label="Recorded route science"] path[marker-end]')).to_have_count(1)
                page.get_by_text("Claim / Evidence 对照",exact=True).click()
                expect(page.get_by_text("暂无明确的 scoped evidence links。",exact=True)).to_be_visible()
                assert not errors,errors
                assert load(root)==before
            finally:
                browser.close()
    assert not Path(folder).exists()
    print("PASS: paper material disclosure, recorded route SVG, missing evidence and no state mutation")

def check_math_rendering():
    from blueprint import build as lite, output_path as lite_path
    from research_brief import preview as bp, apply as ba
    from research_lineage import preview as rp, export as re, output_path as paper_path
    with tempfile.TemporaryDirectory(prefix="rn-math-browser-") as folder:
        root=Path(folder)
        init_project(root,"SYNTHETIC math",r"研究 $x_i^2$ 与 \(y_i\)")
        iv=start(root,topic="Toy formulas")
        q=question()
        q["text"]=r"研究 $\alpha+\beta$"
        add_questions(root,[q])
        answer(root,"Q-0001",r"保留 $\frac{1}{N}$")
        tex=(r"中文 **损失函数** $x_i^2$"+"\n"+
             r"$\frac{1}{N}\sum_{i=1}^N x_i^2$"+"\n"+
             r"\[\begin{bmatrix}a&b\\c&d\end{bmatrix}\]"+"\n"+
             r"$\begin{aligned}a&=b+c\\d&=e\end{aligned}$"+"\n"+
             "## 计划\n- First step\n- Second step\n"+
             "| Symbol | Meaning |\n| --- | --- |\n"+r"| $x_i$ | value |"+"\n"+
             "Budget $5 and $10. "+chr(96)+"$not_math$"+chr(96)+"\n"+
             r"Malformed $\unknowncommand{a}$"+"\n"+
             r"Unsafe $\href{javascript:alert(1)}{x}$ <img src=x onerror=window.pwned=true>")
        refs=[{"kind":"question","interview_id":iv["interview_id"],"question_id":"Q-0001"}]
        plan=bp(root,"method",tex,refs)
        ba(root,"method",tex,refs,approval_digest=plan["approval_digest"],confirmed=True)
        idea=add_item(root,kind="Claim",title=r"Toy $x_i^2$",module="synthesis",
                       description=r"完整推导 $\frac{a}{b}$")
        large=add_item(root,kind="Idea",title=r"Long $\frac{a}{b}$",module="topic")
        before,iv_before=load(root),read(root)
        lite(root,confirmed=True)
        build_canvas(root)
        route=rp(root,[idea["id"]],["method"])
        re(root,[idea["id"]],["method"],approval_digest=route["approval_digest"],confirmed=True)
        server=ThreadingHTTPServer(("127.0.0.1",0),object)
        port=server.server_address[1]
        token="SYNTHETIC-MATH-CAPABILITY"
        server.RequestHandlerClass=create_handler(root,token,port)
        server.daemon_threads=True
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as playwright:
                browser=playwright.chromium.launch(headless=True)
                try:
                    page=browser.new_page(viewport={"width":1000,"height":850})
                    errors=[];requests=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.on("request",lambda req:requests.append(req.url))
                    page.goto(lite_path(root).as_uri())
                    expect(page.locator("#module-method math").first).to_be_hidden()
                    page.locator("#module-method > summary").click()
                    section=page.locator("#module-method")
                    expect(section.locator("mfrac").first).to_be_visible()
                    expect(section.locator("msup, msubsup").first).to_be_visible()
                    expect(section.locator("mtable").first).to_be_visible()
                    expect(section.locator("mtable")).to_have_count(2)
                    expect(section.locator("strong").first).to_have_text("损失函数")
                    expect(section.locator("li")).to_have_count(2)
                    expect(section.locator(".rn-md-table math")).to_have_count(1)
                    expect(section.locator("code")).to_have_text("$not_math$")
                    expect(section.locator(".rn-math-error")).to_have_count(2)
                    expect(section).to_contain_text("Budget $5 and $10.")
                    expect(section.locator("img")).to_have_count(0)
                    assert not page.evaluate("Boolean(window.pwned)")
                    assert not any(url.startswith(("http:","https:")) for url in requests),requests
                    page.locator("#module-method > summary").click()
                    expect(section.locator("mfrac").first).to_be_hidden()
                    page.locator("#module-method > summary").click()
                    expect(section.locator("mfrac").first).to_be_visible()
                    page.goto((root/"research/dashboard/index.html").as_uri())
                    page.locator("#briefNav").click()
                    expect(page.locator("#briefDocument mfrac").first).to_be_visible()
                    for name in ("index.html","unified.html"):
                        page.goto((root/"research/canvas"/name).as_uri())
                        page.locator("#view").select_option("all")
                        node=page.locator('[data-node="item:'+idea["id"]+'"]')
                        expect(node.locator("math")).to_be_visible()
                        node.press("Enter")
                        expect(page.locator("#details .rn-inspector-prose mfrac")).to_be_visible()
                        long_node=page.locator('[data-node="item:'+large["id"]+'"]')
                        expect(long_node.locator(".heading")).to_contain_text("〔公式〕")
                        expect(long_node.locator("math")).to_have_count(0)
                        long_node.press("Enter")
                        expect(page.locator("#details .rn-inspector-prose mfrac")).to_be_visible()
                    page.goto((root/"research/canvas/interview.html").as_uri())
                    expect(page.locator("#confirmed math").first).to_be_visible()
                    page.goto((root/"research/canvas/decisions.html").as_uri())
                    expect(page.locator("#question math").first).to_be_visible()
                    page.goto(paper_path(root).as_uri())
                    page.get_by_text("01 当前确认的论文素材",exact=True).click()
                    page.get_by_text("方法与研究设计",exact=True).click()
                    expect(page.locator("mfrac").first).to_be_visible()
                    base=f"http://127.0.0.1:{port}"
                    page.goto(base+"/unified#token="+token)
                    expect(page.locator("#projectName")).to_contain_text("实时修订")
                    page.locator("#view").select_option("all")
                    node=page.locator('[data-node="item:'+idea["id"]+'"]')
                    expect(node.locator("math")).to_be_visible()
                    # Rerender dynamically after filter toggles; no duplicate rendering.
                    page.locator("#view").select_option("stages")
                    page.locator("#view").select_option("all")
                    expect(node.locator("math")).to_have_count(1)
                    node.press("Enter")
                    expect(page.locator("#details .rn-inspector-prose mfrac")).to_be_visible()
                    assert not errors,errors
                    assert load(root)==before and read(root)==iv_before
                finally:
                    browser.close()
        finally:
            server.shutdown();server.server_close()
    assert not Path(folder).exists()
    print("PASS: native MathML, rich prose, literal/invalid/unsafe formula fallback, all HTML and nonce live refresh")

if __name__=="__main__":
    main()
    check_focused_views()
    check_offline_lifecycle()
    check_evolution_workspace()
    check_blueprint_lite()
    check_paper_material()
    check_math_rendering()
