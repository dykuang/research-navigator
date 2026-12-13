#!/usr/bin/env python3
"""Synthetic direct-entry browser journey; no interview, no scientific writes."""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import init_project, load
from rn_interview import interview_path
from build_hierarchy_canvas import build_hierarchy
from unified_graph import unified_graph
from workspace_hierarchy import save

def main(screenshots=None):
    if screenshots:
        screenshots=Path(screenshots).resolve();screenshots.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rn-v09-direct-uat-") as td:
        root=Path(td)/"project";init_project(root,"SYNTHETIC direct canvas")
        before=load(root);path=build_hierarchy(root)
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page(viewport={"width":1800,"height":1100},accept_downloads=True)
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            try:
                page.goto(path.as_uri())
                expect(page.locator(".node")).to_have_count(0)
                page.once("dialog",lambda d:d.accept())
                page.locator("#starter").click()
                expect(page.locator(".node.draft")).to_have_count(9)
                page.locator("#frame-all").click()
                idea=page.locator('.node[data-node-type="Idea"]')
                method=page.locator('.node[data-node-type="Method"]')
                idea.click()
                page.locator("#edit-desc").fill(r"Formula: $x^2+y^2$ and **plan**.")
                page.locator("#apply-node").click()
                expect(page.locator("#detail math")).to_have_count(1)
                # History does not intercept typing inside input controls.
                page.locator("#undo-all").click()
                idea.click()
                expect(page.locator("#edit-desc")).to_have_value("")
                page.locator("#redo-all").click()
                idea.click()
                expect(page.locator("#edit-desc")).to_have_value(r"Formula: $x^2+y^2$ and **plan**.")
                idea_id=idea.get_attribute("data-id")
                page.locator("#node-planning-status").select_option("incomplete")
                page.locator("#apply-node").click()
                expect(idea).to_have_attribute("data-planning-status","incomplete")
                expect(page.locator("#node-planning-status")).to_have_value("incomplete")
                expect(page.locator("#edit-desc")).to_have_value(r"Formula: $x^2+y^2$ and **plan**.")
                idea.click(modifiers=["Shift"])
                method.click(modifiers=["Shift"])
                expect(page.locator(".multi-selected")).to_have_count(1)
                # The first Shift-click toggles an already selected card off;
                # add it again for a two-card selection.
                idea.click(modifiers=["Shift"])
                expect(page.locator(".multi-selected")).to_have_count(2)
                page.once("dialog",lambda d:d.accept("Selected plan"))
                page.locator("#group-selection").click()
                group=page.locator('.node[data-node-type="Group"]').filter(has_text="Selected plan")
                expect(group).to_have_count(1)
                expect(group).to_contain_text("2 children")
                expect(idea).to_have_count(0)
                page.locator("#undo-all").click()
                expect(idea).to_have_count(1)
                page.locator("#redo-all").click()
                expect(group).to_have_count(1)
                page.locator("#frame-all").click()
                if screenshots:page.screenshot(path=str(screenshots/"07-direct-blueprint.png"))
                with page.expect_download() as dl:page.locator("#export").click()
                file=Path(td)/"candidate.json";dl.value.save_as(str(file))
                candidate=json.loads(file.read_text(encoding="utf-8"))
                assert candidate["hierarchy"]["cameras"]
                assert candidate["hierarchy"]["draft_nodes"][idea_id]["status"]=="incomplete"
                graph=unified_graph(root)
                save(root,candidate["hierarchy"],expected_revision=candidate["hierarchy"]["revision"],
                     expected_research_revision=candidate["research_revision"])
                assert load(root)==before
                assert not interview_path(root).exists()
                assert not errors,errors
            except Exception:
                if screenshots:page.screenshot(path=str(screenshots/"completion-failure.png"))
                raise
            finally:browser.close()
    print("Canvas-first completion browser UAT: PASS")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--screenshots");main(p.parse_args().screenshots)
