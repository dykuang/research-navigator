#!/usr/bin/env python3
"""Real browser acceptance: canvas editing must never edit linked project files."""
import argparse
import json
import tempfile
import subprocess
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from make_workspace_preview import editable_fixture, fixture, METHODS, VALIDATION, EXPERIMENTS, RESOURCES, DEMO_NOTE
from rn_core import load
from workspace_hierarchy import read, save, project
from unified_graph import unified_graph
from build_hierarchy_canvas import build_hierarchy
from workspace_blueprint import build_plan

def apply_download(page,root,file):
    with page.expect_download() as dl:
        page.locator("#export").click()
    dl.value.save_as(str(file))
    candidate=json.loads(file.read_text(encoding="utf-8"))
    cli=Path(__file__).resolve().parents[1]/"scripts"/"workspace_hierarchy.py"
    subprocess.run([sys.executable,str(cli),str(root),"apply","--candidate",str(file)],
                   check=True,capture_output=True,text=True,encoding="utf-8")
    return candidate["hierarchy"]

def run(screenshots=None):
    if screenshots:
        screenshots=Path(screenshots).resolve();screenshots.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rn-usability-") as td:
        td=Path(td)
        root=td/"editable"
        ids=editable_fixture(root)
        graph=unified_graph(root);d=read(root,graph)
        exp=ids["experiment"];hyp=ids["hypothesis"];method=ids["method"]
        # These are real files in the disposable project, including files not
        # linked by the canvas. Even a modified or deleted reference must not
        # overwrite, rename, move, or delete anything.
        rel="research/experiments/run.md"
        sentinels={rel:b"# Existing experimental record\n",
                   "research/experiments/run.py":b"print('original script')\n",
                   "research/experiments/raw.bin":bytes(range(256)),
                   "research/experiments/other.md":b"# Other existing note\n",
                   DEMO_NOTE:(root/DEMO_NOTE).read_bytes()}
        for name,content in sentinels.items():
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
        d["node_details"][exp]={"summary":"Existing experiment","fields":{"objective":"Toy comparison"},"documents":[rel]}
        save(root,d,expected_revision=d["revision"],expected_research_revision=graph["project_revision"])
        before=load(root)
        path=build_hierarchy(root)
        def unchanged():
            assert load(root)==before
            for name,content in sentinels.items():
                assert (root/name).is_file() and (root/name).read_bytes()==content,name
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            page=browser.new_page(viewport={"width":1800,"height":1100},accept_downloads=True)
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            def node(i):return page.locator('.node[data-id="'+i+'"]')
            def row(i):return page.locator('#tree .tree-label[data-id="'+i+'"]')
            def toggle(i):return page.locator('#tree [data-tree-toggle="'+i+'"]')
            def x(i):return node(i).evaluate("(n)=>parseFloat(n.style.left)")
            def accept(action):
                page.once("dialog",lambda d:d.accept())
                action()
            def reject(action):
                page.once("dialog",lambda d:d.dismiss())
                action()
            def open_group(i):
                node(i).dblclick()
            def top():
                page.locator("#crumb").get_by_role("button",name="Project",exact=True).click()
                page.locator("#frame-all").click()
            try:
                page.goto(path.as_uri())
                # Search includes folded groups. Moving between views must not create edits.
                expect(page.locator("#organization")).to_be_hidden()
                page.keyboard.press("/")
                expect(page.locator("#tree-search")).to_be_focused()
                page.locator("#tree-search").fill("unverified toy hypothesis")
                page.locator("#tree-search").press("Enter")
                expect(page.locator(".node.selected")).to_have_attribute("data-id", hyp)
                page.locator("#focus-mode").click()
                expect(page.locator("#explorer")).to_be_hidden()
                expect(page.locator("#inspector")).to_be_hidden()
                page.keyboard.press("Escape")
                expect(page.locator("#inspector")).to_be_visible()
                page.locator("#node-summary").fill("Unapplied summary")
                dialogs = []
                def keep_edit(dialog):
                    dialogs.append(dialog.message)
                    dialog.dismiss()
                page.on("dialog", keep_edit)
                page.locator("#crumb button").first.click()
                page.remove_listener("dialog", keep_edit)
                assert len(dialogs) == 1
                expect(page.locator("#node-summary")).to_have_value("Unapplied summary")
                page.locator("#edit-title").fill("Combined changes")
                page.locator("#node-planning-status").select_option("completed")
                page.locator("#apply-node").click()
                expect(node(hyp)).to_have_attribute("data-planning-status", "completed")
                expect(node(hyp)).to_contain_text("Unapplied summary")
                page.locator("#undo-all").click()
                expect(page.locator("#undo-all")).to_be_disabled()
                expect(node(hyp)).to_have_attribute("data-planning-status", "incomplete")
                expect(node(hyp)).to_contain_text("Unverified toy hypothesis")
                expect(node(hyp)).not_to_contain_text("Unapplied summary")
                page.set_viewport_size({"width": 390, "height": 844})
                expect(page.locator("#scope-list")).to_be_visible()
                page.locator('#scope-list [data-id="'+hyp+'"]').click()
                expect(page.locator("#node-summary")).to_be_visible()
                page.locator("#close-inspector").click()
                page.locator("#switch-view").click()
                expect(node(hyp)).to_be_in_viewport()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.set_viewport_size({"width": 1800, "height": 1100})
                page.reload()
                unchanged()
                assert x(ids["question"])<x(METHODS)<x(VALIDATION)
                assert x(RESOURCES)<x(VALIDATION)
                # Independent tree disclosure: no change to the active canvas.
                expect(row(hyp)).to_have_count(0)
                toggle(METHODS).click()
                expect(toggle(METHODS)).to_have_attribute("aria-expanded","true")
                expect(row(hyp)).to_be_visible()
                expect(node(METHODS)).to_have_count(1)
                expect(node(hyp)).to_have_count(0)
                toggle(VALIDATION).click()
                toggle(EXPERIMENTS).click()
                expect(row(exp)).to_be_visible()
                toggle(METHODS).click()
                expect(row(hyp)).to_have_count(0)
                expect(row(exp)).to_be_visible()
                toggle(METHODS).click()
                row(hyp).click()
                expect(node(hyp)).to_have_count(1)
                expect(page.locator("#crumb")).to_contain_text("Methods")
                # Context action isolates a populated node without deleting it.
                node(hyp).click(button="right")
                expect(page.locator("#node-menu")).to_be_visible()
                reject(lambda:page.locator("#node-menu-isolate").click())
                expect(node(hyp)).to_have_attribute("data-isolated","false")
                node(hyp).click(button="right")
                accept(lambda:page.locator("#node-menu-isolate").click())
                expect(node(hyp)).to_have_attribute("data-isolated","true")
                expect(page.locator("#field-statement")).to_have_value("The toy score fusion improves a fictional metric")
                expect(page.locator("#link-list .draft-link-remove")).to_have_count(0)
                expect(node(hyp)).to_have_attribute("data-planning-status","incomplete")
                page.locator("#undo-all").click()
                expect(node(hyp)).to_have_attribute("data-isolated","false")
                node(hyp).click()
                expect(page.locator("#link-list .draft-link-remove")).to_have_count(2)
                # Ungroup keeps children; previously contained hypothesis is deletable.
                top()
                node(METHODS).click()
                accept(lambda:page.locator("#remove").click())
                expect(node(METHODS)).to_have_count(0)
                expect(node(hyp)).to_have_count(1)
                expect(node(method)).to_have_count(1)
                page.locator("#frame-all").click()
                node(hyp).click(button="right")
                accept(lambda:page.locator("#node-menu-remove").click())
                expect(node(hyp)).to_have_count(0)
                expect(node(method)).to_have_count(1)
                page.locator("#undo-all").click()
                expect(node(hyp)).to_have_count(1)
                page.locator("#redo-all").click()
                expect(node(hyp)).to_have_count(0)
                # Edit a linked method, then remove it. Neither note file may change.
                page.locator("#frame-all").click()
                node(method).click()
                page.locator("#node-summary").fill("Modified planning metadata")
                page.locator("#node-documents").fill("research/experiments/other.md")
                page.locator("#apply-node").click()
                accept(lambda:page.locator("#remove").click())
                expect(node(method)).to_have_count(0)
                unchanged()
                # Edit an experiment with actual linked files, move out of group,
                # disconnect all; keep its full content/status/reference.
                page.locator("#expand-tree").click()
                row(exp).click()
                page.locator("#edit-title").fill("Edited experimental plan")
                page.locator("#apply-node").click()
                page.locator("#node-planning-status").select_option("incomplete")
                page.locator("#apply-node").click()
                page.locator("#field-objective").fill("Updated planning objective")
                page.locator("#apply-node").click()
                page.locator("#parent").select_option("")
                page.locator("#move").click()
                top()
                node(exp).click()
                accept(lambda:page.locator("#isolate").click())
                expect(node(exp)).to_have_attribute("data-isolated","true")
                expect(node(exp)).to_have_attribute("data-planning-status","incomplete")
                expect(page.locator("#node-documents")).to_have_value(rel)
                expect(page.locator("#field-objective")).to_have_value("Updated planning objective")
                # Actual wire removal, not merely hidden by CSS.
                expect(page.locator("#link-list .draft-link-remove")).to_have_count(0)
                unchanged()
                if screenshots:page.screenshot(path=str(screenshots/"08-editable-isolated.png"))
                saved=apply_download(page,root,td/"editable-candidate.json")
                assert hyp not in saved["draft_nodes"] and method not in saved["draft_nodes"]
                assert saved["draft_nodes"][exp]["title"]=="Edited experimental plan"
                assert saved["parents"][exp] is None
                assert saved["view"]["isolated_nodes"][exp] is True
                assert all(exp not in (e["from"],e["to"]) for e in saved["draft_edges"].values())
                assert all(hyp not in (e["from"],e["to"]) and method not in (e["from"],e["to"]) for e in saved["draft_edges"].values())
                assert saved["node_details"][exp]["documents"]==[rel]
                unchanged()
                build_hierarchy(root);page.on("dialog",lambda d:d.accept() if d.type=="beforeunload" else None);page.reload()
                expect(node(exp)).to_have_attribute("data-isolated","true")
                expect(node(hyp)).to_have_count(0)
                expect(node(method)).to_have_count(0)
                unchanged()
                # Second round: fully delete the experiment itself after reload,
                # apply that deletion, and verify the actual files still exist.
                page.locator("#frame-all").click()
                node(exp).click()
                accept(lambda:page.locator("#remove").click())
                expect(node(exp)).to_have_count(0)
                final=apply_download(page,root,td/"deleted-experiment-candidate.json")
                assert exp not in final["draft_nodes"] and exp not in final["node_details"]
                assert exp not in final["view"]["isolated_nodes"]
                unchanged()
                build_hierarchy(root)
                page.reload()
                expect(node(exp)).to_have_count(0)
                unchanged()
                assert not errors,errors
            except Exception:
                if screenshots:page.screenshot(path=str(screenshots/"usability-editable-failure.png"))
                raise
            finally:page.close()
            # Protected sample: hide edges/placements without modifying original records.
            protected=td/"protected";pids=fixture(protected);original=load(protected)
            old_note=(protected/DEMO_NOTE).read_bytes()
            graph=unified_graph(protected)
            edge=next(e for e in graph["edges"] if e["from"]==pids["experiment"] and e["to"]==pids["hypothesis"])
            page=browser.new_page(viewport={"width":1800,"height":1100},accept_downloads=True)
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            try:
                page.goto((protected/"research/canvas/hierarchy.html").as_uri())
                page.locator("#expand-tree").click()
                row(pids["hypothesis"]).click()
                # Boundary relation is exposed in Inspector even outside current scope.
                button=page.locator("#link-list .relation-row").filter(has_text="tests").get_by_role("button",name="Hide in canvas")
                accept(button.click)
                expect(page.locator("#recovery-list")).to_contain_text("Restore relation")
                expect(page.locator("#boundary")).not_to_contain_text("tests")
                node(pids["hypothesis"]).click()
                accept(lambda:page.locator("#isolate").click())
                expect(node(pids["hypothesis"])).to_have_attribute("data-isolated","true")
                accept(lambda:page.locator("#remove").click())
                expect(node(pids["hypothesis"])).to_have_count(0)
                expect(page.locator("#recovery-list")).to_contain_text("Restore node: Unverified toy hypothesis")
                saved=apply_download(page,protected,td/"protected-candidate.json")
                assert saved["view"]["hidden_nodes"][pids["hypothesis"]] is True
                assert saved["view"]["hidden_edges"][edge["id"]] is True
                assert saved["view"]["isolated_nodes"][pids["hypothesis"]] is True
                assert load(protected)==original and (protected/DEMO_NOTE).read_bytes()==old_note
                assert pids["hypothesis"] not in {n["id"] for n in project(graph,saved,METHODS)["nodes"]}
                assert "Unverified toy hypothesis" in Path(build_plan(protected)["path"]).read_text(encoding="utf-8")
                page.locator("#restore-view").click()
                expect(node(pids["hypothesis"])).to_have_count(1)
                # Re-open the saved state and use the recovery UI from disk.
                build_hierarchy(protected);page.on("dialog",lambda d:d.accept() if d.type=="beforeunload" else None);page.reload()
                expect(page.locator("#view-recovery")).to_be_visible()
                page.locator("#restore-view").click()
                page.locator("#expand-tree").click()
                row(pids["hypothesis"]).click()
                expect(node(pids["hypothesis"])).to_have_count(1)
                expect(page.locator("#boundary")).to_contain_text("tests")
                assert load(protected)==original and (protected/DEMO_NOTE).read_bytes()==old_note
                assert not errors,errors
                if screenshots:page.screenshot(path=str(screenshots/"09-protected-restored.png"))
            except Exception:
                if screenshots:page.screenshot(path=str(screenshots/"usability-protected-failure.png"))
                raise
            finally:browser.close()
    print("Workspace usability and file-preservation browser UAT: PASS")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--screenshots");run(p.parse_args().screenshots)
