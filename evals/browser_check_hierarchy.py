#!/usr/bin/env python3
"""Chromium acceptance of the real offline hierarchy UI; synthetic data only."""
from pathlib import Path
import argparse
import json
import tempfile
import subprocess
import sys
from playwright.sync_api import sync_playwright, expect
from make_workspace_preview import fixture, VALIDATION, EXPERIMENTS, RESOURCES, ALIAS
from rn_core import load, ResearchError
from workspace_hierarchy import save, read
from unified_graph import unified_graph
from build_hierarchy_canvas import build_hierarchy

def main(screenshots=None):
    if screenshots:
        screenshots = Path(screenshots).resolve()
        screenshots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rn-hierarchy-uat-") as td:
        root = Path(td) / "project"
        ids = fixture(root)
        before = load(root)
        path = root / "research" / "canvas" / "hierarchy.html"
        draft_file = Path(td) / "draft.json"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            context = browser.new_context(viewport={"width": 1600, "height": 1000},
                                          accept_downloads=True, offline=True)
            page = context.new_page()
            errors, remote = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: remote.append(r.url) if r.url.startswith(("https://", "http://")) else None)
            def node(ident):
                return page.locator('.node[data-id="' + ident + '"]')
            def crumb(label):
                return page.locator("#crumb").get_by_role("button", name=label, exact=True)
            try:
                page.goto(path.as_uri())
                expect(node(VALIDATION)).to_be_visible()
                expect(page.locator("#notice")).to_contain_text("Offline snapshot")
                expect(page.locator("#lines path[data-relation]").first).to_be_attached()
                if screenshots:
                    page.screenshot(path=str(screenshots / "01-overview.png"))
                node(VALIDATION).dblclick()
                expect(crumb("Validation plan")).to_be_visible()
                node(EXPERIMENTS).dblclick()
                expect(crumb("Experiment group")).to_be_visible()
                expect(node(ALIAS)).to_have_class(__import__("re").compile(r"\balias\b"))
                node(ALIAS).click()
                expect(page.locator("#detail")).to_contain_text(ids["dataset"])
                expect(page.locator("#boundary")).to_contain_text("depends-on")
                target = node(ids["experiment"])
                box = target.bounding_box()
                assert box is not None
                old = target.evaluate("(n) => n.style.left")
                page.mouse.move(box["x"] + 35, box["y"] + 35)
                page.mouse.down()
                page.mouse.move(box["x"] + 95, box["y"] + 55, steps=5)
                page.mouse.up()
                assert target.evaluate("(n) => n.style.left") != old, "Node did not move"
                old_transform = page.locator("#world").evaluate("(n) => n.style.transform")
                page.locator("#stage").hover(position={"x": 400, "y": 250})
                page.mouse.wheel(0, -200)
                page.wait_for_function("(old) => document.getElementById('world').style.transform !== old", arg=old_transform)
                page.locator("#fit").click()
                if screenshots:
                    page.screenshot(path=str(screenshots / "02-subgraph.png"))
                # New placements must not overlap existing cached positions.
                def assert_separate(first, second):
                    a, b = first.bounding_box(), second.bounding_box()
                    assert a is not None and b is not None
                    assert (a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                            or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"]), (
                                "Automatic placement overlaps existing card", a, b)
                alias_before = node(ALIAS).bounding_box()
                # Create a draft group and move a canonical node under it.
                page.once("dialog", lambda d: d.accept("Synthetic draft group"))
                page.locator("#add").click()
                group = page.locator(".node").filter(has_text="Synthetic draft group")
                expect(group).to_be_visible()
                gid = group.get_attribute("data-id")
                assert_separate(group, node(ALIAS))
                assert node(ALIAS).bounding_box() == alias_before, "Existing alias moved on group creation"
                target.click()
                page.locator("#parent").select_option(gid)
                page.locator("#move").click()
                expect(target).to_have_count(0)
                assert_separate(group, node(ALIAS))
                assert node(ALIAS).bounding_box() == alias_before, "Existing alias moved on reparenting"
                group.dblclick()
                expect(target).to_be_visible()
                target.click()
                page.locator("#ref").click()
                expect(page.locator(".node.alias")).to_have_count(1)
                assert_separate(target, page.locator(".node.alias"))
                # Real node-editor UAT: create, edit, drag sockets, unlink, delete.
                page.locator("#add-node").click()
                page.locator("#palette-search").fill("evidence")
                page.locator('#palette-list [data-type="EvidenceLink"]').click()
                draft_node = page.locator(".node.draft")
                expect(draft_node).to_have_count(1)
                did = draft_node.get_attribute("data-id")
                page.locator("#edit-title").fill("Synthetic planned evidence")
                page.locator("#edit-desc").fill("Not a verified research finding")
                page.locator("#edit-status").select_option("active")
                page.locator("#edit-save").click()
                expect(node(did)).to_contain_text("Synthetic planned evidence")
                assert node(did).evaluate("(n) => n.style.getPropertyValue('--type-color')") != target.evaluate("(n) => n.style.getPropertyValue('--type-color')")
                page.locator("#relation").select_option("supports")
                def connect_draft():
                    a = node(did).locator(".socket.out").bounding_box()
                    b = target.locator(".socket.in").bounding_box()
                    assert a is not None and b is not None
                    page.mouse.move(a["x"] + a["width"]/2, a["y"] + a["height"]/2)
                    page.mouse.down()
                    page.mouse.move(b["x"] + b["width"]/2, b["y"] + b["height"]/2, steps=12)
                    page.mouse.up()
                    expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_count(1)
                connect_draft()
                page.locator("#link-list button").click()
                expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_count(0)
                connect_draft()
                page.locator("#add-node").click()
                page.locator('#palette-list [data-type="Note"]').click()
                expect(page.locator(".node.draft")).to_have_count(2)
                page.once("dialog", lambda d: d.accept())
                page.locator("#remove").click()
                expect(page.locator(".node.draft")).to_have_count(1)
                assert load(root) == before, "Browser draft mutated scientific state"
                with page.expect_download() as dl:
                    page.locator("#export").click()
                dl.value.save_as(str(draft_file))
                candidate = json.loads(draft_file.read_text(encoding="utf-8"))
                assert candidate["hierarchy"]["parents"][ids["experiment"]] == gid
                assert candidate["hierarchy"]["draft_nodes"][did]["title"] == "Synthetic planned evidence"
                assert list(candidate["hierarchy"]["draft_edges"].values()) == [{"from":did,"to":ids["experiment"],"type":"supports"}]
                if screenshots:
                    page.screenshot(path=str(screenshots / "03-draft.png"))
                assert not errors, errors
                assert not remote, remote
            except Exception:
                if screenshots:
                    page.screenshot(path=str(screenshots / "failure.png"))
                raise
            finally:
                context.close()
                browser.close()
        # Exercise the same public CLI as the user, not a browser write bypass.
        cli = Path(__file__).resolve().parents[1] / "scripts" / "workspace_hierarchy.py"
        cmd = [sys.executable, str(cli), str(root), "apply", "--candidate", str(draft_file)]
        subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8")
        assert load(root) == before
        assert read(root, unified_graph(root))["parents"][ids["experiment"]] == gid
        stale = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        assert stale.returncode != 0 and "Stale" in stale.stderr
        assert load(root) == before
        build_hierarchy(root)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width":1600,"height":1000})
            page.goto(path.as_uri())
            page.locator('.node[data-id="' + VALIDATION + '"]').dblclick()
            page.locator('.node[data-id="' + EXPERIMENTS + '"]').dblclick()
            page.locator('.node[data-id="' + gid + '"]').dblclick()
            expect(page.locator('.node[data-id="' + ids["experiment"] + '"]')).to_be_visible()
            expect(page.locator('.node[data-id="' + did + '"]')).to_contain_text("Synthetic planned evidence")
            expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_count(1)
            browser.close()
    print("Hierarchy browser UAT: PASS (temporary project removed)")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--screenshots", type=Path)
    main(p.parse_args().screenshots)
