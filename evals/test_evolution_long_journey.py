"""Long-cycle scripted research UAT; synthetic data only, temporary project."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from rn_core import (ResearchError, init_project, add_item, add_relation,
                     change_status, load, validate_state)
from rn_domain import create_branch, create_session, session_entity_link, link_evidence
from rn_reasoning import create_run, record_run, invalidate_run
from rn_interview import start, add_questions, answer, request_exit, confirm_exit, read
from research_scratchpad import add, edit, promote, inspect as drafts
from research_checkpoint import create, read as checkpoint_read
from research_diff import preview as diff
from research_evolution import preview, apply, compare_routes
from research_workspace import set_focus, summary
from canvas_lifecycle import generate, decide, checkpoint, inspect as canvas_status


class EvolutionLongJourney(unittest.TestCase):
    def test_researcher_journey(self):
        turns = []
        with tempfile.TemporaryDirectory(prefix="rn-v07-long-journey-") as temp:
            root = Path(temp) / "project"

            def turn(name, fn):
                result = fn()
                if root.exists():
                    self.assertEqual(validate_state(load(root)), [], name)
                turns.append(name)
                return result

            def candidate(kind, title, module="topic"):
                return add_item(root, kind=kind, title=title, module=module)

            def evolve(mode, parents, **extra):
                spec = {"mode": mode, "parents": parents, "title": "Synthetic "+mode,
                        "description": "Unvalidated toy candidate", "reason": "Explicit synthetic decision",
                        **extra}
                plan = preview(root, spec)
                before = load(root)
                self.assertFalse(plan["execution_approved"])
                self.assertEqual(load(root), before)
                result = apply(root, spec, approval_digest=plan["approval_digest"], confirmed=True)
                self.assertEqual(result["candidate"]["review_status"], "needs-user-confirmation")
                self.assertEqual(result["candidate"]["evidence_refs"], [])
                return result["candidate"]

            def independent(script, *args):
                p = subprocess.run([sys.executable, str(SCRIPTS / script), str(root), *args],
                                   text=True, encoding="utf-8", capture_output=True, timeout=90)
                self.assertEqual(p.returncode, 0, p.stderr)
                return json.loads(p.stdout)

            def archive(ident, reason):
                return change_status(root, ident, "lifecycle_status", "parked", reason, actor="user",
                                     failure_scope="One synthetic setting", revival_triggers="New independent test")

            q0 = "Does the toy method improve accuracy?"
            turn("01 initialize", lambda: init_project(root, "SYNTHETIC journey", q0))
            d = turn("02 capture a vague thought", lambda: add(root, "Toy attention"))
            turn("03 refine the draft", lambda: edit(root, d["id"], "Toy attention under shift", expected_revision=1))
            self.assertFalse((root / "research/canvas/unified.html").exists())
            turn("04 start grilling", lambda: start(root, topic="Toy objective"))
            turn("05 ask question", lambda: add_questions(root, [{
                "text":"Which objective?", "why":"Scope", "options":"accuracy or robustness",
                "recommendation":"robustness", "lowest_cost_check":"Toy control", "depends_on":[],
                "choices":[{"id":"a","label":"Accuracy","description":"Toy metric"},
                           {"id":"b","label":"Robustness","description":"Toy shift"}]}]))
            turn("06 other answer", lambda: answer(root,"Q-0001",choice_id="other",
                custom_answer="Robust transfer",supplement="Toy only",actor="user"))
            h = turn("07 promote draft", lambda: promote(root,d["id"],expected_revision=2,
                kind="Hypothesis",title="Toy hypothesis",module="topic",confirmed=True))["item"]
            q = turn("08 record question",lambda: candidate("ResearchQuestion",q0))
            a = turn("09 route A",lambda: create_branch(root,"Route A","Test toy attention",["Stop if negative"]))
            b = turn("10 route B",lambda: create_branch(root,"Route B","Test toy control",["Stop if negative"]))
            base = turn("11 shared baseline",lambda: candidate("Baseline","Toy baseline","literature"))
            turn("12 reference baseline A",lambda: add_relation(root,base["id"],a["id"],"member-of"))
            turn("13 reference baseline B",lambda: add_relation(root,base["id"],b["id"],"member-of"))
            exp = turn("14 plan experiment",lambda: candidate("Experiment","Toy A experiment","experiment"))
            turn("15 attach experiment",lambda: add_relation(root,exp["id"],a["id"],"member-of"))
            turn("16 link hypothesis",lambda: add_relation(root,exp["id"],h["id"],"tests"))
            cp = turn("17 record initial checkpoint",lambda: create(root,"Initial plan",confirmed=True))
            turn("18 approve first canvas",lambda: generate(root,confirmed=True))
            turn("19 authorize updates",lambda: decide(root,"on-change",confirmed=True))
            run = turn("20 plan synthetic run",lambda: create_run(root,exp["id"],"Toy run",1))
            (root/"toy.log").write_text("SYNTHETIC negative observation",encoding="utf-8")
            data = turn("21 record negative run",lambda: record_run(root,run["id"],
                dataset="toy",protocol="toy",code_revision="synthetic",seed=1,artifact_path="toy.log",
                observation="Synthetic negative",outcome="negative",metrics=[],
                started_at="2026-11-23T01:00:00+00:00",ended_at="2026-11-23T01:01:00+00:00",synthetic=True))
            claim = turn("22 record claim",lambda: candidate("Claim","Toy performance claim","synthesis"))
            turn("23 contradict claim",lambda: link_evidence(root,claim["id"],data["result"]["id"],
                "contradicts","Toy setting",quality="experiment-observed"))
            turn("24 invalidate flawed evaluation",lambda: invalidate_run(root,run["id"],"Synthetic leaked split"))
            turn("25 revise question",lambda: evolve("revise",[q["id"]],
                title="Does toy method improve robust transfer?",replace_project_question=True))
            turn("26 inspect historical diff",lambda: diff(root,cp["id"]))
            turn("27 fallback without losing results",lambda: evolve("fallback",[h["id"]],checkpoint=cp["id"]))
            c = turn("28 fork B",lambda: evolve("fork",[b["id"]],checkpoint=cp["id"],
                goal="New toy route",stop_conditions=["Stop"],shared_ids=[base["id"]]))
            old = turn("29 identify reusable method",lambda: candidate("Method","Toy component"))
            turn("30 park component",lambda: archive(old["id"],"Toy conditions failed"))
            turn("31 park route A",lambda: archive(a["id"],"Only synthetic evidence"))
            turn("32 formal component review",lambda: change_status(root,old["id"],"lifecycle_status",
                "under-revival-review","Explicit first review",actor="user",
                revival_question="Borrow only the component?",new_conditions="New independent toy test"))
            # A scope revision deliberately marked B for review; choose the new current route C.
            picked = turn("33 approved selective revival",lambda: evolve("cherry-pick",[old["id"]],
                new_conditions="New independent toy test",target_route=c["id"]))
            turn("34 compare branches",lambda: compare_routes(root,[b["id"],c["id"]]))
            merged = turn("35 recombine B and C",lambda: evolve("recombine",[b["id"],c["id"]],
                goal="Toy combined route",stop_conditions=["Stop"],shared_ids=[base["id"]]))
            turn("36 select focus",lambda: set_focus(root,merged["id"],expected_revision=0,confirmed=True))
            turn("37 request explicit grilling exit",lambda: request_exit(root,"Synthetic scope agreed"))
            turn("38 confirm exit",lambda: confirm_exit(root,actor="user"))
            sref = turn("39 register independent harness",lambda: create_session(root,"deepseek","toy","new-session"))
            turn("40 associate session",lambda: session_entity_link(root,sref["id"],merged["id"],"discussion"))
            turn("41 checkpoint canvas",lambda: checkpoint(root))
            turn("42 resume independent process",lambda: independent("research_workspace.py","status"))
            self.assertEqual(independent("research_workspace.py","status")["active_focus_id"],merged["id"])
            self.assertEqual(independent("interview.py","status")["status"],"completed")
            self.assertEqual(independent("canvas_lifecycle.py","status")["freshness"],"fresh")
            state = load(root)
            by = {i["id"]:i for i in state["items"]}
            self.assertEqual(by[a["id"]]["lifecycle_status"],"parked")
            self.assertEqual(by[old["id"]]["lifecycle_status"],"parked")
            self.assertEqual(by[data["result"]["id"]]["outcome"],"negative")
            self.assertEqual(by[data["result"]["id"]]["impact_status"],"blocked")
            self.assertEqual(by[base["id"]],base)
            self.assertIn({"from":picked["id"],"to":c["id"],"type":"member-of"},state["relations"])
            self.assertEqual({r["to"] for r in state["relations"] if r["from"]==merged["id"]
                              and r["type"]=="derived-from"},{b["id"],c["id"]})
            self.assertEqual(checkpoint_read(root,cp["id"])["payload"]["snapshot"]["state"]["project"]["research_question"],q0)
            self.assertEqual(len(turns),42)
        self.assertFalse(Path(temp).exists())
        print("PASS: 42-step synthetic research evolution journey; temporary project removed")


if __name__ == "__main__":
    unittest.main()
