"""Synthetic route review tests; no actual scientific results."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import ResearchError, init_project, load, add_item, add_relation, add_source, change_status
from rn_domain import create_branch, link_evidence, create_milestone, attach_milestone_evidence
from rn_reasoning import create_run, record_run, invalidate_run, create_decision_trace
from research_evolution import preview as evo_preview, apply as evo_apply
from research_brief import preview as brief_preview, apply as brief_apply
from research_lineage import preview, export, output_path


class ResearchLineageTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="rn-lineage-")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        init_project(self.root,"SYNTHETIC route","Toy research question")

    def item(self,kind,title,module="topic"):
        return add_item(self.root,kind=kind,title=title,module=module)

    def confirm(self,item):
        change_status(self.root,item["id"],"review_status","user-confirmed","Toy human review",actor="user")

    def test_selected_branch_and_historical_idea_not_scientific_inheritance(self):
        old=create_branch(self.root,"Old route","Old toy",["Stop"])
        sibling=create_branch(self.root,"Sibling route","Independent",["Stop"])
        shared=self.item("Baseline","Shared control","literature")
        for r in (old,sibling):
            add_relation(self.root,shared["id"],r["id"],"member-of")
        prior=self.item("Claim","Unrelated old claim","synthesis")
        add_relation(self.root,prior["id"],old["id"],"member-of")
        spec={"mode":"fork","parents":[old["id"]],"title":"New route","description":"Toy",
              "reason":"Independent review","goal":"New plan","stop_conditions":["Stop"],
              "shared_ids":[shared["id"]]}
        plan=evo_preview(self.root,spec)
        route=evo_apply(self.root,spec,approval_digest=plan["approval_digest"],confirmed=True)["candidate"]
        target=self.item("Claim","Selected claim","synthesis")
        add_relation(self.root,target["id"],route["id"],"member-of")
        add_relation(self.root,target["id"],shared["id"],"depends-on")
        self.confirm(target)
        refs=[{"kind":"item","id":target["id"]}]
        plan=brief_preview(self.root,"contributions","Current candidate contribution",refs)
        brief_apply(self.root,"contributions","Current candidate contribution",refs,
                    approval_digest=plan["approval_digest"],confirmed=True)
        before=load(self.root)
        report=preview(self.root,[target["id"]],["contributions"])
        self.assertEqual(load(self.root),before)
        scientific={n["id"] for n in report["scientific"]["nodes"]}
        idea={n["id"] for n in report["evolution"]["nodes"]}
        self.assertIn(shared["id"],scientific)
        self.assertIn(old["id"],idea)
        self.assertNotIn(sibling["id"],scientific|idea)
        # The shared baseline has membership in multiple routes, but no
        # traversal from those routes to their other claims.
        self.assertNotIn(prior["id"],scientific|idea)
        self.assertEqual(report["scientific"]["claim_evidence"],[])
        self.assertFalse(output_path(self.root).exists())
        with self.assertRaises(ResearchError):
            export(self.root,[target["id"]],["contributions"],approval_digest=report["approval_digest"])
        result=export(self.root,[target["id"]],["contributions"],
                      approval_digest=report["approval_digest"],confirmed=True)
        self.assertFalse(result["scientific_validation"])
        page=output_path(self.root).read_text(encoding="utf-8")
        self.assertIn("Current candidate contribution",page)
        self.assertIn("Recorded route science",page)
        self.assertNotIn("Unrelated old claim",page)
        self.assertEqual(load(self.root),before)

    def test_recorded_run_hash_and_invalidated_evidence(self):
        exp=self.item("Experiment","Toy experiment","experiment")
        run=create_run(self.root,exp["id"],"Toy run",1)
        (self.root/"toy.log").write_text("SYNTHETIC observation",encoding="utf-8")
        data=record_run(self.root,run["id"],dataset="toy",protocol="toy",code_revision="synthetic",
             seed=1,artifact_path="toy.log",observation="Synthetic result",outcome="negative",metrics=[],
             started_at="2026-11-23T01:00:00+00:00",ended_at="2026-11-23T01:01:00+00:00",synthetic=True)
        claim=self.item("Claim","Toy claim","synthesis")
        result=data["result"]
        link_evidence(self.root,claim["id"],result["id"],"contradicts","Toy scope",quality="experiment-observed")
        report=preview(self.root,[claim["id"]],[])
        self.assertEqual(report["scientific"]["runs"][0]["artifact_integrity"],"matches")
        self.assertIn("synthetic-run",report["scientific"]["claim_evidence"][0]["review_flags"])
        (self.root/"toy.log").write_text("Changed artifact",encoding="utf-8")
        changed=preview(self.root,[claim["id"]],[])
        self.assertEqual(changed["scientific"]["runs"][0]["artifact_integrity"],"changed")
        with self.assertRaises(ResearchError):
            export(self.root,[claim["id"]],[],approval_digest=report["approval_digest"],confirmed=True)
        invalidate_run(self.root,run["id"],"Toy leakage")
        out=preview(self.root,[claim["id"]],[])
        flags=out["scientific"]["claim_evidence"][0]["review_flags"]
        self.assertIn("run-invalidated",flags)
        self.assertIn("impact-blocked",flags)
        self.assertFalse(out["scientific_validation"])

    def test_source_quality_milestone_and_legacy_approval_not_inferred(self):
        claim=self.item("Claim","Toy claim","synthesis")
        decision=self.item("Decision","Toy decision","pivot")
        unrelated=self.item("Idea","Unrelated approval")
        self.confirm(unrelated)
        approval=next(e["event_id"] for e in load(self.root)["events"]
                      if e.get("item_id")==unrelated["id"] and e["action"]=="status-changed")
        trace=create_decision_trace(self.root,decision_id=decision["id"],title="Toy trace",
             scope="Toy",options=["A","B"],selected="A",rationale="Toy reasons",
             claim_ids=[claim["id"]],approval_event_id=approval)
        source=add_source(self.root,"Toy unverified paper",url="https://example.org/toy")
        link_evidence(self.root,claim["id"],source["id"],"supports","Toy scope")
        milestone=create_milestone(self.root,"Toy gate",["Check evidence"])
        attach_milestone_evidence(self.root,milestone["id"],"C-001",source["id"])
        add_relation(self.root,claim["id"],milestone["id"],"contributes-to")
        out=preview(self.root,[milestone["id"]],[])
        self.assertIn("original-source-not-inspected",out["scientific"]["claim_evidence"][0]["review_flags"])
        self.assertFalse(out["scientific"]["milestones"][0]["accepted"])
        self.assertEqual(out["decisions"]["traces"][0]["id"],trace["id"])
        self.assertFalse(out["decisions"]["traces"][0]["approval_scope_verified"])
        self.assertEqual(out["decisions"]["traces"][0]["approval_pointer"]["item_id"],unrelated["id"])
        self.assertTrue(any("Criterion" in g["reason"] for g in out["gaps"]))
        with self.assertRaises(ResearchError):
            preview(self.root,[decision["id"]],[])
        with self.assertRaises(ResearchError):
            preview(self.root,[claim["id"]],["method"])


if __name__=="__main__":
    unittest.main()
