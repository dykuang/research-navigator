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
                node(METHODS).click()
                page.locator("#node-planning-status").select_option("incomplete")
                page.locator("#apply-node").click()
                expect(node(METHODS)).to_have_attribute("data-planning-status","incomplete")
                node(METHODS).dblclick()
                method=node(ids["method"])
                expect(method).to_contain_text("Mechanism")
                expect(method.locator(".node-doc")).to_have_attribute("title", DEMO_NOTE)
                method.click()
                expect(page.locator("#field-mechanism")).to_have_value("Weighted combination of two fictional retrieval scores")
                expect(page.locator("#document-list a")).to_have_attribute("href","../../"+DEMO_NOTE)
                assert (root/DEMO_NOTE).is_file()
                page.locator("#node-planning-status").select_option("completed")
                page.locator("#apply-node").click()
                expect(method).to_have_attribute("data-planning-status","completed")
                expect(method).to_contain_text("Mechanism")
                expect(page.locator("#document-list a")).to_have_attribute("href","../../"+DEMO_NOTE)
                page.locator("#undo-all").click()
                expect(method).to_have_attribute("data-planning-status","")
                page.locator("#redo-all").click()
                expect(method).to_have_attribute("data-planning-status","completed")
                crumb("Project").click()
                node(VALIDATION).dblclick()
                expect(crumb("Validation plan")).to_be_visible()
                node(EXPERIMENTS).dblclick()
                expect(crumb("Experiment group")).to_be_visible()
                expect(node(ALIAS)).to_have_class(__import__("re").compile(r"\balias\b"))
                node(ALIAS).click()
                expect(page.locator("#detail")).to_contain_text(ids["dataset"])
                expect(page.locator("#field-size")).to_have_value("100 synthetic rows")
                page.locator("#node-planning-status").select_option("inactive")
                page.locator("#apply-node").click()
                expect(node(ALIAS)).to_have_attribute("data-planning-status","inactive")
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
                page.locator("#apply-node").click()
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
                expect(group).to_contain_text("1 child")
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
                # Flow direction differs from stored semantic direction for dependencies.
                assert "Times New Roman" in page.locator("body").evaluate("(n)=>getComputedStyle(n).fontFamily")
                page.locator("#relation").select_option("depends-on")
                drag_link(group,peer)
                dependency=page.locator('#lines path[data-relation="depends-on"][stroke-dasharray]')
                expect(dependency).to_have_count(1)
                expect(dependency).to_have_attribute("data-flow-source",group.get_attribute("data-id"))
                expect(dependency).to_have_attribute("data-flow-target",peer_id)
                assert dependency.get_attribute("stroke")=="#79b8ff"
                page.locator("#link-list .draft-link-remove").click()
                page.locator("#relation").select_option("precedes")
                drag_link(group,peer)
                expect(page.locator('#lines path[data-relation="precedes"][stroke-dasharray]')).to_have_count(1)
                page.locator('#link-list select').select_option("motivates")
                expect(page.locator('#lines path[data-relation="motivates"][stroke-dasharray]')).to_have_count(1)
                page.locator("#link-list .draft-link-remove").click()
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
                page.locator("#node-planning-status").select_option("active")
                page.locator("#apply-node").click()
                expect(node(did)).to_contain_text("Synthetic planned evidence")
                page.locator("#node-summary").fill("Planned evidence note")
                page.locator("#field-claim").fill("Toy claim only")
                page.locator("#field-source").fill("Synthetic artifact")
                page.locator("#node-documents").fill("../escape.md")
                page.locator("#apply-node").click()
                expect(page.locator("#notice")).to_contain_text("safe project-relative")
                page.locator("#node-documents").fill("research/workspace/notes/planned-evidence.md")
                page.locator("#apply-node").click()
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
                page.locator("#link-list .draft-link-remove").click()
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
                # Direct edge operations: use the rendered hit path, not a node's text.
                page.locator("#frame-all").click()
                wire=page.locator('#lines path[data-relation="supports"][stroke-dasharray]')
                edge_id=wire.get_attribute("data-edge-id")
                def hit_point(edge):
                    point=page.evaluate("""id=>{
                        const p=[...document.querySelectorAll('.edge-hit')].find(e=>e.dataset.hitEdge===id);
                        const length=p.getTotalLength(),matrix=p.getScreenCTM();
                        for(let i=3;i<18;i++){
                            const q=p.getPointAtLength(length*i/20).matrixTransform(matrix);
                            if(document.elementFromPoint(q.x,q.y)===p)return {x:q.x,y:q.y};
                        }
                        return null;
                    }""",edge)
                    assert point is not None, "No clickable point on wire"
                    return point
                point=hit_point(edge_id)
                page.mouse.click(point["x"],point["y"],button="right")
                expect(page.locator("#edge-menu")).to_be_visible()
                expect(page.locator("#menu-disconnect")).to_be_enabled()
                page.locator("#menu-edit").click()
                expect(page.locator("#edge-editor")).to_be_visible()
                page.locator("#edge-type").select_option("motivates")
                page.locator("#edge-label").fill("Planned support")
                page.locator("#edge-rationale").fill("Testable, not verified.")
                page.locator("#edge-status").select_option("active")
                page.locator("#edge-save").click()
                expect(page.locator('#lines path[data-relation="motivates"][stroke-dasharray]')).to_have_count(1)
                expect(page.locator("#edge-labels")).to_contain_text("Planned support")
                page.locator("#edge-type").select_option("supports")
                page.locator("#edge-save").click()
                # Reconnect one endpoint by dragging the selected wire handle.
                def drag_endpoint(side, destination):
                    a=page.locator('.endpoint-handle[data-endpoint="'+side+'"]').bounding_box()
                    b=destination.bounding_box()
                    assert a is not None and b is not None
                    page.mouse.move(a["x"]+a["width"]/2,a["y"]+a["height"]/2)
                    page.mouse.down()
                    page.mouse.move(b["x"]+b["width"]/2,b["y"]+b["height"]/2,steps=12)
                    page.mouse.up()
                drag_endpoint("to",note.locator(".socket.in"))
                expect(page.locator("#edge-endpoints")).to_contain_text("→ Note")
                drag_endpoint("to",target.locator(".socket.in"))
                expect(page.locator("#edge-endpoints")).to_contain_text("→ Baseline comparison")
                # Delete acts on the selected wire, never on the originating node.
                point=hit_point(edge_id)
                page.mouse.click(point["x"],point["y"],button="right")
                page.locator("#menu-disconnect").click()
                expect(wire).to_have_count(0)
                expect(node(did)).to_have_count(1)
                page.locator("#undo-edge").click()
                expect(wire).to_have_count(1)
                expect(page.locator("#edge-label")).to_have_value("Planned support")
                # Drag off an endpoint into verified empty canvas to disconnect.
                blank=page.evaluate("""()=>{
                    const r=document.getElementById('stage').getBoundingClientRect();
                    for(let y=r.bottom-25;y>r.top+20;y-=30)for(let x=r.right-25;x>r.left+20;x-=30){
                        const p=document.elementFromPoint(x,y);
                        if(p&&p.closest('#stage')&&!p.closest('.node,.edge-hit,.endpoint-handle,.reroute-handle,#edge-labels'))return {x,y};
                    }
                    return null;
                }""")
                assert blank is not None
                a=page.locator('.endpoint-handle[data-endpoint="to"]').bounding_box()
                assert a is not None
                page.mouse.move(a["x"]+a["width"]/2,a["y"]+a["height"]/2)
                page.mouse.down()
                page.mouse.move(blank["x"],blank["y"],steps=12)
                page.mouse.up()
                expect(wire).to_have_count(0)
                page.locator("#undo-edge").click()
                expect(wire).to_have_count(1)
                # Keyboard disconnect must preserve nodes and metadata on undo.
                point=hit_point(edge_id)
                page.mouse.click(point["x"],point["y"])
                page.keyboard.press("Delete")
                expect(wire).to_have_count(0)
                expect(node(did)).to_have_count(1)
                page.locator("#undo-edge").click()
                expect(wire).to_have_count(1)
                if screenshots:
                    page.screenshot(path=str(screenshots / "06-edge-properties.png"))
                page.locator("#fit").click()
                page.once("dialog", lambda d: d.accept("Temporary ungroup test"))
                page.locator("#add").click()
                temp_group=page.locator(".node.Group").filter(has_text="Temporary ungroup test")
                page.locator("#frame-all").click()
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
                # Reproduce the collision intentionally: first select the edge,
                # measure the revealed endpoint handles, then deselect it.
                page.mouse.click(wire_point["x"],wire_point["y"])
                expect(page.locator(".endpoint-handle")).to_have_count(2)
                candidates=page.locator(".endpoint-handle").evaluate_all("""dots=>dots.map(dot=>{
                    const b=dot.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2};
                })""")
                node(did).click()
                expect(page.locator(".endpoint-handle")).to_have_count(0)
                collision=page.evaluate("""({id,candidates})=>candidates.find(q=>{
                    const hit=document.elementFromPoint(q.x,q.y);
                    return hit?.dataset.hitEdge===id;
                })||null""",{"id":edge_id,"candidates":candidates})
                assert collision is not None, "No visible endpoint/line overlap for regression"
                # Do not force events or choose a point away from the handles.
                # A single click must select without changing the hit target.
                page.mouse.click(collision["x"],collision["y"])
                expect(page.locator(".endpoint-handle[data-wait-for-exit='true']")).to_have_count(1)
                assert page.evaluate("""q=>document.elementFromPoint(q.x,q.y)?.dataset.hitEdge""",collision)==edge_id
                page.mouse.dblclick(collision["x"],collision["y"])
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
                assert candidate["hierarchy"]["node_statuses"][METHODS]=="incomplete"
                assert candidate["hierarchy"]["node_statuses"][ids["method"]]=="completed"
                assert candidate["hierarchy"]["node_statuses"][ids["dataset"]]=="inactive"
                assert candidate["hierarchy"]["draft_nodes"][did]["title"] == "Synthetic planned evidence"
                assert candidate["hierarchy"]["node_details"][did]["fields"]["claim"] == "Toy claim only"
                assert candidate["hierarchy"]["layout"][did] != candidate["hierarchy"]["layout"][ids["experiment"]]
                assert len(candidate["hierarchy"]["wire_routes"][edge_id]["points"])==1
                links=list(candidate["hierarchy"]["draft_edges"].values())
                edited=next(e for e in links if e["from"]==did)
                assert edited == {"from":did,"to":ids["experiment"],"type":"supports",
                                  "label":"Planned support","rationale":"Testable, not verified.","status":"active"}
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
            expect(page.locator('.node[data-id="'+ALIAS+'"]')).to_have_attribute("data-planning-status","inactive")
            page.locator('.node[data-id="' + gid + '"]').dblclick()
            expect(page.locator('.node[data-id="' + ids["experiment"] + '"]')).to_be_visible()
            expect(page.locator('.node[data-id="' + did + '"]')).to_contain_text("Synthetic planned evidence")
            expect(page.locator('.node[data-id="' + did + '"]')).to_contain_text("Toy claim only")
            assert page.locator('.node[data-id="' + did + '"]').evaluate("(n)=>parseFloat(n.style.left)") == candidate["hierarchy"]["layout"][did]["x"]
            expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_count(1)
            expect(page.locator('#lines path[data-relation="supports"][stroke-dasharray]')).to_have_attribute("data-manual","true")
            expect(page.locator("#edge-labels")).to_contain_text("Planned support")
            browser.close()
    print("Hierarchy browser UAT: PASS (temporary project removed)")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--screenshots", type=Path)
    main(p.parse_args().screenshots)
