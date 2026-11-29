"""Standalone Blueprint Lite is a projection, not a scientific mutation."""
from pathlib import Path
import tempfile
import unittest
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import ResearchError, init_project, load
from rn_interview import start, add_questions, answer, read
from research_brief import preview as brief_preview, apply as brief_apply, brief_path
from blueprint import status, preview, build, output_path


class BlueprintTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="rn-lite-")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        init_project(self.root,"SYNTHETIC Lite","Toy question")

    def start_questions(self):
        doc=start(self.root,topic="Toy")
        for title in ("What goal?", "What design?", "What remains unknown?"):
            add_questions(self.root,[{"text":title,"why":"Toy scope","options":"A or B",
                 "recommendation":"A","lowest_cost_check":"Toy check","depends_on":[]}])
        return doc["interview_id"]

    def test_explicit_partial_export_without_canvas_or_exit(self):
        self.assertFalse(status(self.root)["should_suggest"])
        with self.assertRaises(ResearchError):
            build(self.root,confirmed=True)
        iid=self.start_questions()
        answer(self.root,"Q-0001","First confirmed answer")
        self.assertFalse(status(self.root)["recommendable"])
        before,interview=load(self.root),read(self.root)
        with self.assertRaises(ResearchError):
            build(self.root)
        self.assertFalse(output_path(self.root).exists())
        plan=preview(self.root)
        out=build(self.root,confirmed=True,expected_digest=plan["preview_digest"])
        self.assertTrue(out["generated"])
        self.assertEqual(out["freshness"],"fresh")
        self.assertEqual(load(self.root),before)
        self.assertEqual(read(self.root),interview)
        self.assertFalse((self.root/"research/canvas").exists())
        self.assertFalse(brief_path(self.root).exists())
        self.assertIn("First confirmed answer",output_path(self.root).read_text(encoding="utf-8"))
        self.assertFalse(build(self.root,confirmed=True)["generated"])
        self.assertFalse(status(self.root)["should_suggest"])

    def test_recommendation_and_stale_preview(self):
        self.start_questions()
        answer(self.root,"Q-0001","Old answer")
        answer(self.root,"Q-0002","Confirmed design")
        plan=preview(self.root)
        self.assertTrue(plan["status"]["should_suggest"])
        self.assertFalse(output_path(self.root).exists())
        build(self.root,confirmed=True,expected_digest=plan["preview_digest"])
        answer(self.root,"Q-0001","New answer",revise=True)
        self.assertEqual(status(self.root)["freshness"],"stale")
        with self.assertRaises(ResearchError):
            build(self.root,confirmed=True,expected_digest=plan["preview_digest"])
        build(self.root,confirmed=True)
        page=output_path(self.root).read_text(encoding="utf-8")
        self.assertNotIn("Old answer",page)
        self.assertIn("New answer",page)
        self.assertIn("仍待明确的问题",page)
        self.assertNotIn("<script>window.bad=true</script>",page)
        self.assertIn("script-src",page)
        self.assertNotIn("<script src=",page)
        self.assertNotIn("<details open",page)

    def test_curated_plan_and_escaping(self):
        iid=self.start_questions()
        answer(self.root,"Q-0001","Toy objective")
        refs=[{"kind":"question","interview_id":iid,"question_id":"Q-0001"}]
        text="Plan 1\nPlan 2 <script>window.bad=true</script>"
        plan=brief_preview(self.root,"plan",text,refs)
        brief_apply(self.root,"plan",text,refs,approval_digest=plan["approval_digest"],confirmed=True)
        build(self.root,confirmed=True)
        page=output_path(self.root).read_text(encoding="utf-8")
        self.assertIn("Plan 1",page)
        self.assertIn("&lt;script&gt;",page)
        self.assertNotIn("<script>window.bad=true</script>",page)
        self.assertIn("script-src",page)
        self.assertNotIn("<script src=",page)
        self.assertIn('id="module-plan"',page)
        self.assertNotIn("Toy objective",page)
        output_path(self.root).write_text(page+"<!-- altered -->",encoding="utf-8")
        self.assertEqual(status(self.root)["freshness"],"modified")
        answer(self.root,"Q-0001","New objective",revise=True)
        build(self.root,confirmed=True)
        page=output_path(self.root).read_text(encoding="utf-8")
        self.assertNotIn("Plan 1",page)
        self.assertIn("待复核",page)


if __name__=="__main__":
    unittest.main()
