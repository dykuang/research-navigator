"""Research brief tests: synthetic private records, no scientific validation."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import ResearchError, init_project, load, set_project
from rn_interview import start, add_questions, answer, read, request_exit, confirm_exit
from research_brief import view, preview, apply, markdown, brief_path, projection
from build_dashboard import build
from canvas_lifecycle import generate, inspect


class ResearchBriefTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="rn-v08-brief-")
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        init_project(self.root,"SYNTHETIC project","Original synthetic question")

    def questions(self):
        doc=start(self.root,topic="SYNTHETIC topic")
        add_questions(self.root,[{"text":"Which objective?","why":"Scope",
             "options":"A or B","recommendation":"A","lowest_cost_check":"Toy check","depends_on":[]}])
        add_questions(self.root,[{"text":"Which test?","why":"Protocol",
             "options":"One or two","recommendation":"One","lowest_cost_check":"Toy control","depends_on":["Q-0001"]}])
        return {"kind":"question","interview_id":doc["interview_id"],"question_id":"Q-0001"}

    def commit(self,section,text,refs):
        plan=preview(self.root,section,text,refs)
        return apply(self.root,section,text,refs,approval_digest=plan["approval_digest"],confirmed=True)

    def test_live_confirmed_document_and_revision_invalidation(self):
        before=load(self.root)
        self.assertFalse(brief_path(self.root).exists())
        self.assertEqual(view(self.root)["sections"],[])
        self.assertFalse(brief_path(self.root).exists())
        ref=self.questions()
        with self.assertRaises(ResearchError):
            preview(self.root,"question","Toy objective",[ref])
        answer(self.root,"Q-0001","Original confirmed answer")
        answer(self.root,"Q-0002","Dependent confirmed answer")
        self.assertEqual(len(view(self.root)["confirmed_answers"]),2)
        plan=preview(self.root,"question","Curated old objective",[ref])
        with self.assertRaises(ResearchError):
            apply(self.root,"question","Curated old objective",[ref],approval_digest=plan["approval_digest"])
        self.commit("question","Curated old objective",[ref])
        doc=view(self.root)
        self.assertEqual(len(doc["sections"]),1)
        self.assertEqual(len(doc["confirmed_answers"]),1)
        self.assertNotIn("Original confirmed answer",markdown(doc))
        self.assertIn("Dependent confirmed answer",markdown(doc))
        self.assertEqual(load(self.root),before)
        answer(self.root,"Q-0001","Revised confirmed answer",revise=True)
        doc=view(self.root)
        self.assertEqual(doc["sections"],[])
        self.assertEqual(doc["pending_review"][0]["key"],"question")
        self.assertNotIn("Curated old objective",markdown(doc))
        self.assertNotIn("Dependent confirmed answer",markdown(doc))
        self.assertIn("Revised confirmed answer",markdown(doc))
        with self.assertRaises(ResearchError):
            apply(self.root,"question","Curated old objective",[ref],approval_digest=plan["approval_digest"],confirmed=True)
        self.commit("question","Curated new objective",[ref])
        self.assertIn("Curated new objective",markdown(view(self.root)))
        self.assertNotIn("Curated old objective",markdown(view(self.root)))

    def test_restart_requires_review_but_completed_sources_can_be_carried(self):
        ref=self.questions()
        answer(self.root,"Q-0001","Confirmed scope")
        answer(self.root,"Q-0002","Confirmed method")
        self.commit("question","Current compact scope",[ref])
        request_exit(self.root,"Synthetic agreement")
        confirm_exit(self.root,actor="user")
        start(self.root,topic="Follow-up",restart=True)
        self.assertEqual(view(self.root)["sections"],[])
        self.assertEqual(len(view(self.root)["pending_review"]),1)
        self.commit("question","Carry verified interview decision",[ref])
        self.assertEqual(view(self.root)["sections"][0]["text"],"Carry verified interview decision")
        set_project(self.root,research_question="New scope",actor="user")
        self.assertEqual(view(self.root)["sections"],[])
        self.assertEqual(len(view(self.root)["pending_review"]),1)

    def test_brief_build_updates_freshness_and_rejects_foreign_sidecar(self):
        ref=self.questions()
        answer(self.root,"Q-0001","Toy confirmed answer")
        self.assertEqual(generate(self.root,confirmed=True)["freshness"],"fresh")
        self.commit("question","Current confirmed text <script>window.bad=true</script>",[ref])
        self.assertEqual(inspect(self.root)["freshness"],"stale")
        self.assertEqual(generate(self.root,confirmed=True)["freshness"],"fresh")
        dashboard=(self.root/"research/dashboard/index.html").read_text(encoding="utf-8")
        self.assertIn("Current confirmed text",dashboard)
        self.assertNotIn("<script>window.bad=true</script>",dashboard)
        self.assertIn('id="view-brief"',dashboard)
        doc=json.loads(brief_path(self.root).read_text(encoding="utf-8"))
        doc["project_id"]="foreign"
        brief_path(self.root).write_text(json.dumps(doc),encoding="utf-8")
        with self.assertRaises(ResearchError):
            view(self.root)
        self.assertIn("warning",projection(self.root))
        self.assertTrue(build(self.root).exists())


if __name__=="__main__":
    unittest.main()
