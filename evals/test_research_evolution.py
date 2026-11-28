"""Synthetic v0.7 foundation tests; no real scientific claims or client activation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from rn_core import (ResearchError, add_item, add_relation, change_status,
                     init_project, load, set_project)
from rn_domain import create_branch, create_milestone
from rn_interview import start
from research_scratchpad import (add, discard, edit, inbox_path, inspect,
                                 promote)
from research_checkpoint import create, directory, list_checkpoints, read
from research_diff import preview, impact_preview


class EvolutionFoundationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="rn-v07-synthetic-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        init_project(self.root, "SYNTHETIC research", "Does method improve transfer?")

    def cli(self, script, *args):
        result = subprocess.run([sys.executable, str(SCRIPTS / script),
                                 str(self.root), *args], capture_output=True,
                                text=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_draft_edit_discard_and_read_only_recovery(self):
        before = load(self.root)
        self.assertEqual(inspect(self.root)["drafts"], [])
        self.assertFalse(inbox_path(self.root).exists())
        a = self.cli("research_scratchpad.py", "add", "--text", "Toy candidate")
        b = add(self.root, "Second toy")
        edit(self.root, a["id"], "Refine candidate", expected_revision=1)
        with self.assertRaises(ResearchError):
            edit(self.root, a["id"], "Stale update", expected_revision=1)
        with self.assertRaises(ResearchError):
            discard(self.root, b["id"], expected_revision=1)
        discard(self.root, b["id"], expected_revision=1, confirmed=True)
        rows = self.cli("research_scratchpad.py", "list")["drafts"]
        self.assertEqual([r["text"] for r in rows], ["Refine candidate"])
        self.assertEqual(load(self.root), before)
        self.assertFalse((self.root / "research/canvas/unified.html").exists())

    def test_promotion_is_unverified_and_idempotent(self):
        draft = add(self.root, "Synthetic untested method")
        args = dict(expected_revision=1, kind="Hypothesis", title="Toy hypothesis", module="topic")
        with self.assertRaises(ResearchError):
            promote(self.root, draft["id"], **args)
        a = promote(self.root, draft["id"], confirmed=True, **args)
        b = promote(self.root, draft["id"], confirmed=True, **args)
        self.assertTrue(a["created"])
        self.assertFalse(b["created"])
        self.assertEqual(a["item"]["id"], b["item"]["id"])
        item = a["item"]
        self.assertEqual(item["epistemic_status"], "hypothesis")
        self.assertEqual(item["review_status"], "needs-user-confirmation")
        self.assertEqual(item["evidence_refs"], [])
        self.assertEqual(item["outcome"], "unknown")
        self.assertEqual(len(load(self.root)["items"]), 1)
        self.assertEqual(inspect(self.root)["drafts"][0]["promoted_item_id"], item["id"])
        with self.assertRaises(ResearchError):
            discard(self.root, draft["id"], expected_revision=1, confirmed=True)
        with self.assertRaises(ResearchError):
            edit(self.root, draft["id"], "Rewrite history", expected_revision=1)

    def test_checkpoint_integrity_and_no_restore(self):
        before = load(self.root)
        self.assertEqual(list_checkpoints(self.root), [])
        self.assertFalse(directory(self.root).exists())
        with self.assertRaises(ResearchError):
            create(self.root, "Unapproved")
        cp = self.cli("research_checkpoint.py", "create", "--label", "Initial", "--confirm")
        self.assertEqual(load(self.root), before)
        start(self.root, topic="Synthetic Grilling")
        add_item(self.root, kind="Idea", title="New idea", module="topic")
        newer = create(self.root, "Later", confirmed=True)
        self.assertNotEqual(cp["id"], newer["id"])
        self.assertIsNone(read(self.root, cp["id"])["payload"]["snapshot"]["interview"])
        self.assertIsNotNone(read(self.root, newer["id"])["payload"]["snapshot"]["interview"])
        self.assertEqual(len(self.cli("research_checkpoint.py", "list")), 2)
        current = load(self.root)
        path = directory(self.root) / (cp["id"] + ".json")
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["payload"]["label"] = "Tampered"
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaises(ResearchError):
            read(self.root, cp["id"])
        self.assertEqual(load(self.root), current)

    def test_diff_and_scoped_impact_preserve_shared_resources(self):
        a = create_branch(self.root, "Route A", "Synthetic", ["Stop"])
        b = create_branch(self.root, "Route B", "Synthetic", ["Stop"])
        shared = add_item(self.root, kind="Baseline", title="Shared control", module="literature")
        m = create_milestone(self.root, "Review", ["Evidence"])
        for branch in (a,b):
            add_relation(self.root, shared["id"], branch["id"], "member-of")
        add_relation(self.root, a["id"], m["id"], "contributes-to")
        cp = create(self.root, "Both routes", confirmed=True)
        change_status(self.root, a["id"], "lifecycle_status", "parked", "Toy limitation",
                      actor="user", failure_scope="One toy split", revival_triggers="New data")
        # A local route archive does not alter another route or shared inputs.
        local_diff = preview(self.root, cp["id"])
        self.assertIn(a["id"], local_diff["items"]["changed"])
        self.assertNotIn(shared["id"], local_diff["items"]["changed"])
        self.assertNotIn(b["id"], local_diff["items"]["changed"])
        # A global question change intentionally requires broader scope review.
        set_project(self.root, research_question="Revised synthetic objective", actor="user")
        current = load(self.root)
        diff = preview(self.root, cp["id"])
        self.assertTrue(diff["read_only"])
        self.assertTrue(diff["scope_review_required"])
        self.assertIn(a["id"], diff["items"]["changed"])
        self.assertNotIn(shared["id"], diff["items"]["changed"])
        self.assertIn(b["id"], diff["items"]["changed"])
        self.assertEqual(diff["items"]["changed"][b["id"]]["impact_status"]["after"], "needs-review")
        impact = impact_preview(current, [a["id"]])
        self.assertIn(m["id"], impact["potential_review"])
        self.assertIn(shared["id"], impact["not_reached"])
        self.assertIn(b["id"], impact["not_reached"])
        self.assertEqual(load(self.root), current)
        self.assertEqual(diff["comparison_digest"], preview(self.root, cp["id"])["comparison_digest"])

    def test_foreign_sidecars_fail_closed(self):
        another = self.root.parent / "foreign"
        init_project(another, "SYNTHETIC foreign")
        add(another, "Foreign material")
        cp = create(another, "Foreign checkpoint", confirmed=True)
        inbox_path(self.root).parent.mkdir(parents=True)
        inbox_path(self.root).write_bytes(inbox_path(another).read_bytes())
        with self.assertRaises(ResearchError):
            inspect(self.root)
        directory(self.root).mkdir()
        dest = directory(self.root) / (cp["id"] + ".json")
        dest.write_bytes((directory(another) / dest.name).read_bytes())
        with self.assertRaises(ResearchError):
            read(self.root, cp["id"])


    def request(self, mode, parents, **extra):
        return {"mode": mode, "parents": parents, "title": "Synthetic new candidate",
                "description": "Candidate, not verified", "reason": "Researcher considered alternatives",
                **extra}

    def execute(self, spec):
        from research_evolution import preview, apply
        plan = preview(self.root, spec)
        before = load(self.root)
        self.assertTrue(plan["read_only"])
        self.assertEqual(load(self.root), before)
        self.assertFalse(plan["execution_approved"])
        with self.assertRaises(ResearchError):
            apply(self.root, spec, approval_digest=plan["approval_digest"])
        result = apply(self.root, spec, approval_digest=plan["approval_digest"], confirmed=True)
        self.assertEqual(result["candidate"]["epistemic_status"], "hypothesis")
        self.assertEqual(result["candidate"]["review_status"], "needs-user-confirmation")
        self.assertEqual(result["candidate"]["evidence_refs"], [])
        self.assertEqual(result["candidate"]["outcome"], "unknown")
        return result

    def test_revision_core_question_marks_scope_without_overwriting_history(self):
        question = add_item(self.root, kind="ResearchQuestion",
                            title="Does method improve transfer?", module="topic")
        hypothesis = add_item(self.root, kind="Hypothesis", title="Old hypothesis", module="topic")
        baseline = add_item(self.root, kind="Baseline", title="Shared control", module="literature")
        add_relation(self.root, hypothesis["id"], question["id"], "depends-on")
        cp = create(self.root, "Original scope", confirmed=True)
        result = self.execute(self.request("revise", [question["id"]],
            title="Does method improve robust transfer?", replace_project_question=True))
        state = load(self.root)
        by = {i["id"]: i for i in state["items"]}
        self.assertEqual(state["project"]["research_question"], "Does method improve robust transfer?")
        self.assertEqual(by[question["id"]]["title"], question["title"])
        self.assertEqual(by[hypothesis["id"]]["impact_status"], "needs-review")
        self.assertEqual(by[baseline["id"]], baseline)
        self.assertEqual(result["candidate"]["derived_from"], question["id"])
        self.assertEqual(read(self.root, cp["id"])["payload"]["snapshot"]["state"]["project"]["research_question"],
                         question["title"])

    def test_fallback_and_stale_approval_do_not_erase_later_work(self):
        from research_evolution import preview as evolution_preview, apply
        hyp = add_item(self.root, kind="Hypothesis", title="Toy original", module="topic")
        cp = create(self.root, "Before failure", confirmed=True)
        spec = self.request("fallback", [hyp["id"]], checkpoint=cp["id"])
        plan = evolution_preview(self.root, spec)
        later = add_item(self.root, kind="Idea", title="Later work", module="topic")
        with self.assertRaises(ResearchError):
            apply(self.root, spec, approval_digest=plan["approval_digest"], confirmed=True)
        out = self.execute(spec)
        self.assertEqual(out["anchors"][0]["checkpoint"], cp["id"])
        self.assertTrue(any(i["id"] == later["id"] for i in load(self.root)["items"]))
        with self.assertRaises(ResearchError):
            apply(self.root, spec, approval_digest=plan["approval_digest"], confirmed=True)

    def test_fork_compare_and_recombine_explicit_shared_resources(self):
        from research_evolution import compare_routes, preview as evolution_preview
        a = create_branch(self.root, "A", "Test A", ["Stop A"])
        b = create_branch(self.root, "B", "Test B", ["Stop B"])
        shared = add_item(self.root, kind="Baseline", title="Shared control", module="literature")
        idea = add_item(self.root, kind="Idea", title="Unverified A idea", module="topic")
        for parent in (a, b):
            add_relation(self.root, shared["id"], parent["id"], "member-of")
        add_relation(self.root, idea["id"], a["id"], "member-of")
        cp = create(self.root, "Routes A/B", confirmed=True)
        spec = self.request("fork", [a["id"]], checkpoint=cp["id"], goal="New route",
                            stop_conditions=["Stop if no gain"], shared_ids=[shared["id"]])
        fork = self.execute(spec)["candidate"]
        comparison = compare_routes(self.root, [a["id"], fork["id"]])
        self.assertEqual(comparison["shared_members"], [shared["id"]])
        self.assertNotIn(idea["id"], [r["from"] for r in load(self.root)["relations"]
                                     if r["to"] == fork["id"] and r["type"] == "member-of"])
        with self.assertRaises(ResearchError):
            evolution_preview(self.root, {**spec, "shared_ids": [idea["id"]]})
        merged = self.execute(self.request("recombine", [a["id"], b["id"]],
            goal="Synthesize A and B", stop_conditions=["No improvement"],
            shared_ids=[shared["id"]]))["candidate"]
        state = load(self.root)
        parents = {r["to"] for r in state["relations"] if r["from"] == merged["id"]
                   and r["type"] == "derived-from"}
        self.assertEqual(parents, {a["id"], b["id"]})
        self.assertEqual(next(i for i in state["items"] if i["id"] == shared["id"]), shared)

    def test_cherry_pick_requires_two_separate_review_steps(self):
        from research_evolution import preview as evolution_preview
        item = add_item(self.root, kind="Method", title="Toy old module", module="topic")
        change_status(self.root, item["id"], "lifecycle_status", "parked", "Toy failure",
                      actor="user", failure_scope="Original toy split", revival_triggers="New test")
        route = create_branch(self.root, "Target B", "New test", ["Stop"])
        spec = self.request("cherry-pick", [item["id"]], new_conditions="New independent test", target_route=route["id"])
        with self.assertRaises(ResearchError):
            evolution_preview(self.root, spec)
        old = next(i for i in load(self.root)["items"] if i["id"] == item["id"])
        change_status(self.root, item["id"], "lifecycle_status", "under-revival-review",
                      "Review component", actor="user", revival_question="Reusable part?",
                      new_conditions=spec["new_conditions"])
        with self.assertRaises(ResearchError):
            evolution_preview(self.root, {**spec, "new_conditions": "Unapproved conditions"})
        result = self.execute(spec)
        state = load(self.root)
        current = next(i for i in state["items"] if i["id"] == item["id"])
        self.assertEqual(current["lifecycle_status"], "parked")
        self.assertEqual(current["archive"], old["archive"])
        self.assertIn({"from": result["candidate"]["id"], "to": route["id"], "type": "member-of"}, state["relations"])
        self.assertTrue(any(r["type"] == "revives" and r["from"] == result["candidate"]["id"]
                            and r["to"] == item["id"] for r in state["relations"]))
        with self.assertRaises(ResearchError):
            evolution_preview(self.root, spec)



    def test_focus_and_checkpoint_projection_no_science_write(self):
        from research_workspace import set_focus, summary, focus_path
        from unified_graph import unified_graph
        from canvas_lifecycle import generate, inspect as canvas_status
        route = create_branch(self.root, "Focus route", "Toy goal", ["Stop"])
        before = load(self.root)
        self.assertFalse(focus_path(self.root).exists())
        self.assertIsNone(summary(self.root)["active_focus_id"])
        self.assertFalse(focus_path(self.root).exists())
        with self.assertRaises(ResearchError):
            set_focus(self.root, route["id"], expected_revision=0)
        set_focus(self.root, route["id"], expected_revision=0, confirmed=True)
        self.assertEqual(self.cli("research_workspace.py", "status")["active_focus_id"], route["id"])
        with self.assertRaises(ResearchError):
            set_focus(self.root, None, expected_revision=0, confirmed=True)
        create(self.root, "Toy historical anchor", confirmed=True)
        add(self.root, "SECRET UNPROMOTED TEXT")
        graph = unified_graph(self.root)
        self.assertEqual(graph["evolution"]["active_focus_id"], route["id"])
        self.assertEqual(graph["evolution"]["draft_count"], 1)
        self.assertEqual(len(graph["evolution"]["checkpoints"]), 1)
        self.assertNotIn("SECRET UNPROMOTED TEXT", json.dumps(graph))
        self.assertEqual(load(self.root), before)
        self.assertEqual(generate(self.root, confirmed=True)["freshness"], "fresh")
        set_focus(self.root, None, expected_revision=1, confirmed=True)
        self.assertEqual(canvas_status(self.root)["freshness"], "stale")
        self.assertEqual(load(self.root), before)
        focus_path(self.root).write_text('{"invalid":true}', encoding="utf-8")
        self.assertTrue(unified_graph(self.root)["evolution"]["warnings"])
        self.assertEqual(load(self.root), before)


    def test_legacy_scope_change_preserves_history_and_marks_review(self):
        question = add_item(self.root, kind="ResearchQuestion",
                            title="Does method improve transfer?", module="topic")
        claim = add_item(self.root, kind="Claim", title="Prior claim", module="synthesis")
        branch = create_branch(self.root, "Prior route", "Toy goal", ["Stop"])
        milestone = create_milestone(self.root, "Prior gate", ["Evidence"])
        baseline = add_item(self.root, kind="Baseline", title="Shared control", module="literature")
        change_status(self.root, claim["id"], "impact_status", "blocked",
                      "Earlier independent block", actor="user")
        old = load(self.root)
        with self.assertRaises(ResearchError):
            set_project(self.root, research_question="Unapproved scope", actor="agent")
        self.assertEqual(load(self.root), old)
        set_project(self.root, focus_module="pivot", actor="agent")
        self.assertEqual(load(self.root)["items"], old["items"])
        result = set_project(self.root, research_question="New approved scope",
                             reason="Reconsider old objective", actor="user")
        state = load(self.root)
        self.assertEqual(result["research_question"], "New approved scope")
        by = {i["id"]: i for i in state["items"]}
        for ident in (question["id"], branch["id"], milestone["id"]):
            self.assertEqual(by[ident]["impact_status"], "needs-review")
        self.assertEqual(by[claim["id"]]["impact_status"], "blocked")
        self.assertEqual(by[baseline["id"]], baseline)
        self.assertEqual(by[question["id"]]["title"], question["title"])
        self.assertTrue(any(e["action"] == "project-updated" and
                            e.get("after", {}).get("research_question") == "New approved scope"
                            and e["before"]["research_question"] == old["project"]["research_question"]
                            for e in state["events"]))
        current = load(self.root)
        set_project(self.root, research_question="New approved scope", actor="user")
        self.assertEqual(load(self.root), current)



if __name__ == "__main__":
    unittest.main()
