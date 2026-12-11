#!/usr/bin/env python3
"""Chromium acceptance of the real offline hierarchy UI; synthetic data only."""
from pathlib import Path
import argparse
import json
import tempfile
import subprocess
import sys
from playwright.sync_api import sync_playwright, expect
from make_workspace_preview import fixture, METHODS, VALIDATION, EXPERIMENTS, RESOURCES, ALIAS, DEMO_NOTE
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
                # A backward wire between cards in the same row must route around them.
                assert page.evaluate("""() => {
                    const cards=new Map([['a',{x:620,y:0}],['b',{x:0,y:0}],['obstacle',{x:310,y:0}]]);
                    const wire=routeWire('a','b',cards,0);
                    const path=document.createElementNS('http://www.w3.org/2000/svg','path');
                    path.setAttribute('d',wire.d);document.getElementById('lines').append(path);
                    try {
                        const length=path.getTotalLength();
                        for(let t=0;t<=length;t+=3){
                            const p=path.getPointAtLength(t);
                            for(const c of cards.values())
                                if(p.x>c.x+1&&p.x<c.x+204&&p.y>c.y+1&&p.y<c.y+145)return false;
                        }
                        return length>0;
                    } finally {path.remove()}
                }"""), "Backward wire crossed a node body"
                if screenshots:
                    page.screenshot(path=str(screenshots / "01-overview.png"))
                # Existing canonical node and its linked file have a real parameter profile.
                node(METHODS).dblclick()
                method=node(ids["method"])
                expect(method).to_contain_text("Mechanism")
                expect(method.locator(".node-doc")).to_have_attribute("title", DEMO_NOTE)
                method.click()
                expect(page.locator("#field-mechanism")).to_have_value("Weighted combination of two fictional retrieval scores")
                expect(page.locator("#document-list a")).to_have_attribute("href","../../"+DEMO_NOTE)
                assert (root/DEMO_NOTE).is_file()
                crumb("Project").click()
                node(VALIDATION).dblclick()
                expect(crumb("Validation plan")).to_be_visible()
                node(EXPERIMENTS).dblclick()
                expect(crumb("Experiment group")).to_be_visible()
                expect(node(ALIAS)).to_have_class(__import__("re").compile(r"\balias\b"))
                node(ALIAS).click()
                expect(page.locator("#detail")).to_contain_text(ids["dataset"])
                expect(page.locator("#field-size")).to_have_value("100 synthetic rows")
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
                # Create a genuinely empty Group from the same node palette.
                page.locator("#add-node").click()
                page.locator('#palette-list [data-type="Group"]').click()
                page.locator("#group-name").fill("Synthetic draft group")
                page.locator("#group-rename").click()
                group = page.locator(".node").filter(has_text="Synthetic draft group")
                expect(group).to_be_visible()
                gid = group.get_attribute("data-id")
                assert_separate(group, node(ALIAS))
                assert node(ALIAS).bounding_box() == alias_before, "Existing alias moved on group creation"
                expect(group).to_contain_text("Empty")
                # Drop a real canonical node onto the group card (no force click).
                def drop_into(source, destination):
                    a, b = source.bounding_box(), destination.bounding_box()
                    assert a is not None and b is not None
                    page.mouse.move(a["x"]+45,a["y"]+35)
                    page.mouse.down()
                    page.mouse.move(b["x"]+b["width"]/2,b["y"]+b["height"]/2,steps=15)
                    expect(destination).to_have_class(__import__("re").compile(r"\bdrop-target\b"))
                    page.mouse.up()
                drop_into(target, group)
                expect(target).to_have_count(0)
                expect(group).to_contain_text("1 children")
                assert_separate(group, node(ALIAS))
                assert node(ALIAS).bounding_box() == alias_before, "Existing alias moved on reparenting"
                # A group is a valid explicit draft relation endpoint.
                peer = page.locator(".node:not(.Group):not(.alias)").first
                peer_id = peer.get_attribute("data-id")
                def drag_link(source,destination):
                    a = source.locator(".socket.out").bounding_box()
                    b = destination.locator(".socket.in").bounding_box()
                    assert a is not None and b is not None
                    page.mouse.move(a["x"]+a["width"]/2,a["y"]+a["height"]/2)
                    page.mouse.down()
                    page.mouse.move(b["x"]+b["width"]/2,b["y"]+b["height"]/2,steps=12)
                    page.mouse.up()
                page.locator("#relation").select_option("precedes")
                drag_link(group,peer)
                expect(page.locator('#lines path[data-relation="precedes"][stroke-dasharray]')).to_have_count(1)
                page.locator('#link-list select').select_option("motivates")
                expect(page.locator('#lines path[data-relation="motivates"][stroke-dasharray]')).to_have_count(1)
                page.locator("#link-list button").click()
                expect(page.locator('#lines path[data-relation="motivates"][stroke-dasharray]')).to_have_count(0)
                page.locator("#relation").select_option("precedes")
                drag_link(group,peer)
                expect(page.locator('#lines path[data-relation="precedes"][stroke-dasharray]')).to_have_count(1)
                if screenshots:
                    page.screenshot(path=str(screenshots / "04-group-links.png"))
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
                page.locator("#node-summary").fill("Planned evidence note")
                page.locator("#field-claim").fill("Toy claim only")
                page.locator("#field-source").fill("Synthetic artifact")
                page.locator("#node-documents").fill("../escape.md")
                page.locator("#save-content").click()
                expect(page.locator("#notice")).to_contain_text("safe project-relative")
                page.locator("#node-documents").fill("research/workspace/notes/planned-evidence.md")
                page.locator("#save-content").click()
                expect(node(did)).to_contain_text("Toy claim only")
                expect(node(did).locator(".node-doc")).to_have_attribute("title","research/workspace/notes/planned-evidence.md")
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
                # Evidence summary intentionally contains "note"; type, not text,
                # identifies the newly created Note node.
                expect(node(did)).to_contain_text("Planned evidence note")
                note=page.locator('.node.draft[data-node-type="Note"]')
                expect(note).to_have_count(1)
                note_id=note.get_attribute("data-id")
                assert note_id != did
                note=node(note_id)
                page.once("dialog", lambda d: d.accept("Temporary ungroup test"))
                page.locator("#add").click()
                temp_group=page.locator(".node.Group").filter(has_text="Temporary ungroup test")
                drop_into(note,temp_group)
                expect(node(note_id)).to_have_count(0)
                temp_group.click()
                page.once("dialog", lambda d: d.accept())
                page.locator("#remove").click()
                expect(temp_group).to_have_count(0)
                expect(node(note_id)).to_be_visible()
                node(note_id).click()
                page.once("dialog", lambda d: d.accept())
                page.locator("#remove").click()
                expect(page.locator(".node.draft")).to_have_count(1)
                # Layout is opt-in, changes only view positions and survives export.
                page.locator("#auto-layout").click()
                expect(page.locator("#notice")).to_contain_text("Auto layout applied")
                assert_separate(target,node(did))
                page.locator("#frame-all").click()
                # Find a genuinely hit-testable point on the actual draft wire.
                edge_id=page.locator('#lines path[data-relation="supports"][stroke-dasharray]').get_attribute("data-edge-id")
                wire_point=page.evaluate("""id=>{
                    const p=[...document.querySelectorAll('.edge-hit')].find(e=>e.dataset.hitEdge===id);
                    const total=p.getTotalLength(),matrix=p.getScreenCTM();
                    for(let i=4;i<17;i++){
                        const q=p.getPointAtLength(total*i/20).matrixTransform(matrix);
                        if(document.elementFromPoint(q.x,q.y)===p)return {x:q.x,y:q.y};
                    }
                    return null;
                }""",edge_id)
                assert wire_point is not None, "No clickable point on draft wire"
                page.mouse.dblclick(wire_point["x"],wire_point["y"])
                handle=page.locator(".reroute-handle")
                expect(handle).to_have_count(1)
                old_point=handle.get_attribute("cy")
                box=handle.bounding_box()
                assert box is not None
                page.mouse.move(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
                page.mouse.down()
                page.mouse.move(box["x"]+box["width"]/2,box["y"]+box["height"]/2+25,steps=8)
                page.mouse.up()
                assert handle.get_attribute("cy")!=old_point, "Waypoint did not move"
                expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_attribute("data-manual","true")
                if screenshots:
                    page.screenshot(path=str(screenshots / "05-typed-content.png"))
                assert load(root) == before, "Browser draft mutated scientific state"
                with page.expect_download() as dl:
                    page.locator("#export").click()
                dl.value.save_as(str(draft_file))
                candidate = json.loads(draft_file.read_text(encoding="utf-8"))
                assert candidate["hierarchy"]["parents"][ids["experiment"]] == gid
                assert candidate["hierarchy"]["draft_nodes"][did]["title"] == "Synthetic planned evidence"
                assert candidate["hierarchy"]["node_details"][did]["fields"]["claim"] == "Toy claim only"
                assert candidate["hierarchy"]["layout"][did] != candidate["hierarchy"]["layout"][ids["experiment"]]
                assert len(candidate["hierarchy"]["wire_routes"][edge_id]["points"])==1
                links=list(candidate["hierarchy"]["draft_edges"].values())
                assert {"from":did,"to":ids["experiment"],"type":"supports"} in links
                assert {"from":gid,"to":peer_id,"type":"precedes"} in links
                assert len(links)==2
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
            expect(page.locator('#lines path[data-relation="precedes"][stroke-dasharray]')).to_have_count(1)
            page.locator('.node[data-id="' + gid + '"]').dblclick()
            expect(page.locator('.node[data-id="' + ids["experiment"] + '"]')).to_be_visible()
            expect(page.locator('.node[data-id="' + did + '"]')).to_contain_text("Synthetic planned evidence")
            expect(page.locator('.node[data-id="' + did + '"]')).to_contain_text("Toy claim only")
            assert page.locator('.node[data-id="' + did + '"]').evaluate("(n)=>parseFloat(n.style.left)") == candidate["hierarchy"]["layout"][did]["x"]
            expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_count(1)
            expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_attribute("data-manual","true")
            browser.close()
    print("Hierarchy browser UAT: PASS (temporary project removed)")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--screenshots", type=Path)
    main(p.parse_args().screenshots)
