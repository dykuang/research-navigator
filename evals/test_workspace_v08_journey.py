"""Scripted user journey (synthetic only); real browser covered separately."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
from rn_core import ResearchError, init_project, load, set_project, add_item, add_relation, change_status, validate_state
from rn_interview import start, add_questions, answer, read, request_exit, confirm_exit
from research_brief import view, preview as bp, apply as ba
from blueprint import status, preview as lp, build as lb, output_path as lite_path
from canvas_lifecycle import generate
from research_lineage import preview as rp, export as re, output_path as paper_path
from rn_domain import create_branch, link_evidence
from rn_reasoning import create_run, record_run, invalidate_run

class WorkspaceJourney(unittest.TestCase):
    def test_lite_to_paper(self):
        steps=[]
        with tempfile.TemporaryDirectory(prefix="rn-v08-journey-") as folder:
            root=Path(folder)
            def step(name,fn):
                value=fn()
                self.assertEqual(validate_state(load(root)),[],name)
                steps.append(name)
                return value
            def cli(script,*args):
                result=subprocess.run([sys.executable,str(SCRIPTS/script),str(root),*args],
                    text=True,encoding="utf-8",capture_output=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stderr)
                return json.loads(result.stdout)
            def curate(section,text,refs):
                plan=bp(root,section,text,refs)
                return ba(root,section,text,refs,approval_digest=plan["approval_digest"],confirmed=True)
            def question(text,deps=None):
                return {"text":text,"why":"Toy scope","options":"A or B","recommendation":"A",
                        "lowest_cost_check":"Toy check","depends_on":deps or []}
            def item(kind,title,module="topic"):
                return add_item(root,kind=kind,title=title,module=module)
            step("01 initialize",lambda:init_project(root,"SYNTHETIC Lite to paper","Original scope"))
            iv=step("02 begin Grilling",lambda:start(root,topic="Toy objective"))
            ref=lambda q:{"kind":"question","interview_id":iv["interview_id"],"question_id":q}
            step("03 ask questions",lambda:add_questions(root,[question("What objective?"),question("Which method?")]))
            step("04 first confirmation",lambda:answer(root,"Q-0001","Old scope answer"))
            self.assertFalse(status(root)["recommendable"])
            step("05 explicit partial Lite",lambda:lb(root,confirmed=True))
            self.assertFalse((root/"research/canvas").exists())
            self.assertEqual(read(root)["status"],"active")
            step("06 second confirmation",lambda:answer(root,"Q-0002","Old method answer"))
            self.assertTrue(status(root)["should_suggest"])
            step("07 accept updated Lite",lambda:lb(root,confirmed=True))
            step("08 curate objective",lambda:curate("question","Old curated objective",[ref("Q-0001")]))
            old_preview=step("09 inspect before pivot",lambda:lp(root))
            step("10 change scope",lambda:set_project(root,research_question="Revised scope",actor="user"))
            doc=view(root)
            self.assertEqual(doc["confirmed_answers"],[])
            self.assertEqual(len(doc["pending_answers"]),2)
            self.assertEqual(len(doc["pending_review"]),1)
            self.assertFalse(status(root)["has_confirmed_content"])
            with self.assertRaises(ResearchError):
                lb(root,confirmed=True,expected_digest=old_preview["preview_digest"])
            step("11 reconfirm objective",lambda:answer(root,"Q-0001","New scope answer",revise=True))
            self.assertEqual(len(view(root)["confirmed_answers"]),1)
            step("12 reconfirm method",lambda:answer(root,"Q-0002","New method answer",revise=True))
            step("13 update objective",lambda:curate("question","Current objective",[ref("Q-0001")]))
            step("14 curate method",lambda:curate("method","Current design",[ref("Q-0002")]))
            step("15 regenerate Lite",lambda:lb(root,confirmed=True))
            page=lite_path(root).read_text(encoding="utf-8")
            self.assertNotIn("Old method answer",page)
            self.assertNotIn("Old curated objective",page)
            self.assertIn("Current design",page)
            self.assertFalse((root/"research/canvas").exists())
            step("16 resume independent process",lambda:cli("blueprint.py","status"))
            self.assertEqual(cli("blueprint.py","status")["freshness"],"fresh")
            step("17 request exit",lambda:request_exit(root,"Toy agreement"))
            step("18 confirm exit",lambda:confirm_exit(root,actor="user"))
            step("19 opt into full workspace",lambda:generate(root,confirmed=True))
            self.assertTrue((root/"research/dashboard/index.html").exists())
            route=step("20 add route",lambda:create_branch(root,"Toy route","Test revised method",["Stop"]))
            exp=step("21 add experiment",lambda:item("Experiment","Toy test","experiment"))
            step("22 attach experiment",lambda:add_relation(root,exp["id"],route["id"],"member-of"))
            run=step("23 register run",lambda:create_run(root,exp["id"],"Toy run",1))
            (root/"toy.log").write_text("SYNTHETIC observation",encoding="utf-8")
            result=step("24 record synthetic result",lambda:record_run(root,run["id"],dataset="toy",protocol="toy",
                code_revision="toy",seed=1,artifact_path="toy.log",observation="Toy observation",outcome="negative",
                metrics=[],started_at="2026-11-23T01:00:00+00:00",ended_at="2026-11-23T01:01:00+00:00",synthetic=True))["result"]
            claim=step("25 candidate claim",lambda:item("Claim","Toy claim","synthesis"))
            step("26 attach claim route",lambda:add_relation(root,claim["id"],route["id"],"member-of"))
            step("27 record scoped contradiction",lambda:link_evidence(root,claim["id"],result["id"],"contradicts","Toy scope",quality="experiment-observed"))
            plan=step("28 preview paper route",lambda:rp(root,[claim["id"]],["question","method"]))
            self.assertIn("synthetic-run",plan["scientific"]["claim_evidence"][0]["review_flags"])
            step("29 invalidate run",lambda:invalidate_run(root,run["id"],"Toy protocol leakage"))
            with self.assertRaises(ResearchError):
                re(root,[claim["id"]],["question","method"],approval_digest=plan["approval_digest"],confirmed=True)
            plan=step("30 review updated route",lambda:cli("research_lineage.py","preview","--target",claim["id"],"--section","question","--section","method"))
            self.assertIn("run-invalidated",plan["scientific"]["claim_evidence"][0]["review_flags"])
            before=load(root)
            step("31 approve material export",lambda:re(root,[claim["id"]],["question","method"],approval_digest=plan["approval_digest"],confirmed=True))
            step("32 inspect final material",lambda:paper_path(root).read_text(encoding="utf-8"))
            page=paper_path(root).read_text(encoding="utf-8")
            self.assertIn("Current design",page)
            self.assertNotIn("Old method answer",page)
            self.assertIn("run-invalidated",page)
            self.assertEqual(load(root),before)
            self.assertEqual(len(steps),32)
        self.assertFalse(Path(folder).exists())
        print("PASS: 32-step Lite to paper synthetic journey; temporary project removed")

if __name__=="__main__":
    unittest.main()
