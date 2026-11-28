"""Synthetic real-project lifecycle UAT; independent CLI processes; auto cleanup."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from rn_core import init_project, add_item, load, ResearchError
from rn_interview import start, add_questions, answer, request_exit, confirm_exit, read
from rn_domain import create_branch, create_milestone
from canvas_lifecycle import (inspect, record_offer, decide, generate, checkpoint,
                              registry_path, canvas_path)
from build_unified_canvas import build_unified


class ConversationCanvasTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rn-v061-synthetic-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        init_project(self.root, "SYNTHETIC lifecycle", "Does robustness improve?")

    def cli(self, *args, script="canvas_lifecycle.py", check=True):
        result = subprocess.run([sys.executable, str(SCRIPTS / script),
                                 *map(str, args)], text=True, encoding="utf-8",
                                capture_output=True, timeout=90)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        return result

    def candidates(self):
        add_item(self.root, kind="Hypothesis", title="Synthetic A", module="topic")
        add_item(self.root, kind="Hypothesis", title="Synthetic B", module="topic")

    def offer(self):
        p = inspect(self.root)["preview"]
        self.assertTrue(p["should_offer"])
        return record_offer(self.root, p["structure"])

    def test_seven_rounds_and_independent_sessions(self):
        # 1: vague question, no requirement to open HTML; read-only preview.
        base = load(self.root)
        self.assertFalse(inspect(self.root)["preview"]["should_offer"])
        self.assertFalse(registry_path(self.root).exists())
        self.assertFalse(canvas_path(self.root).exists())
        self.assertEqual(load(self.root), base)
        # 2: open Grilling; unconfirmed placeholder answers do not trigger.
        start(self.root, topic="Synthetic objective")
        add_questions(self.root, [{"text": "Which metric?", "why": "defines test",
            "options": "accuracy or compute", "recommendation": "accuracy",
            "lowest_cost_check": "synthetic comparison", "depends_on": [],
            "choices": [{"id": "acc", "label": "Accuracy", "description": "F1"},
                        {"id": "cost", "label": "Cost", "description": "GPU hours"}]}])
        self.assertFalse(inspect(self.root)["preview"]["should_offer"])
        # 3: real confirmed custom answer; offer and defer.
        answer(self.root, "Q-0001", choice_id="other",
               custom_answer="Robustness", supplement="under shift", actor="user")
        s = self.offer()
        self.assertIn("confirmed-interview-answer", s["preview"]["why_now"])
        fingerprint = s["lifecycle"]["last_offered"]
        decide(self.root, "defer", confirmed=True, structure=fingerprint)
        recovered = self.cli(self.root, "status")
        self.assertEqual(recovered["lifecycle"]["decision"], "deferred")
        self.assertFalse(recovered["preview"]["should_offer"])
        self.assertFalse(canvas_path(self.root).exists())
        # 4: structural development, accept in a new process.
        self.candidates()
        s = self.offer()
        self.assertNotEqual(s["lifecycle"]["last_offered"], fingerprint)
        before = load(self.root)
        interview_before = read(self.root)
        denied = self.cli(self.root, "generate", check=False)
        self.assertNotEqual(denied.returncode, 0)
        self.assertFalse(canvas_path(self.root).exists())
        built = self.cli(self.root, "generate", "--confirm")
        self.assertEqual(built["freshness"], "fresh")
        self.assertTrue(built["rebuilt"])
        self.assertEqual(load(self.root), before)
        self.assertEqual(read(self.root), interview_before)
        self.assertEqual(built["lifecycle"]["update_policy"], "manual")
        self.assertFalse(built["browser_refresh_known"])
        payload = canvas_path(self.root).read_bytes()
        second = self.cli(self.root, "generate", "--confirm")
        self.assertEqual(second["freshness"], "fresh")
        self.assertFalse(second.get("rebuilt", False))
        self.assertEqual(canvas_path(self.root).read_bytes(), payload)
        # 5: enrich graph; manual policy remains stale.
        create_branch(self.root, "Route C", "Synthetic goal", ["Stop if invalid"])
        create_milestone(self.root, "Synthetic review", ["Evidence required"])
        self.assertEqual(checkpoint(self.root)["freshness"], "stale")
        self.assertEqual(canvas_path(self.root).read_bytes(), payload)
        # 6: separate user update approval; complete Grilling and keep normal mode.
        self.cli(self.root, "decide", "on-change", "--confirm")
        request_exit(self.root, "Synthetic scope confirmed")
        confirm_exit(self.root, actor="user")
        refreshed = self.cli(self.root, "checkpoint")
        self.assertEqual(refreshed["freshness"], "fresh")
        self.assertGreater(refreshed["preview"]["node_count"], built["preview"]["node_count"])
        self.assertEqual(read(self.root)["status"], "completed")
        self.assertNotEqual(canvas_path(self.root).read_bytes(), payload)
        # 7: later normal-mode science update, independent process recovers policy.
        add_item(self.root, kind="Idea", title="Further synthetic work", module="topic")
        self.assertEqual(self.cli(self.root, "checkpoint")["freshness"], "fresh")
        self.assertEqual(read(self.root)["status"], "completed")
        self.assertFalse(self.cli(self.root, "status")["preview"]["should_offer"])

    def test_never_and_manual_generation(self):
        self.candidates()
        self.offer()
        decide(self.root, "never", confirmed=True)
        create_branch(self.root, "More", "Synthetic", ["Stop"])
        self.assertFalse(self.cli(self.root, "status")["preview"]["should_offer"])
        self.assertEqual(generate(self.root, confirmed=True)["freshness"], "fresh")
        self.assertEqual(inspect(self.root)["lifecycle"]["suggestion_preference"], "never")

    def test_legacy_and_deleted_artifact(self):
        self.candidates()
        build_unified(self.root)
        status = inspect(self.root)
        self.assertEqual(status["freshness"], "legacy-untracked")
        self.assertFalse(status["preview"]["should_offer"])
        self.assertFalse(registry_path(self.root).exists())
        generate(self.root, confirmed=True)
        canvas_path(self.root).unlink()
        self.assertEqual(inspect(self.root)["freshness"], "stale")

    def test_corrupt_registry_and_failure_do_not_erase_science(self):
        self.candidates()
        generate(self.root, confirmed=True)
        decide(self.root, "on-change", confirmed=True)
        add_item(self.root, kind="Idea", title="New synthetic work", module="topic")
        state = load(self.root)
        with patch("build_dashboard.build", side_effect=OSError("synthetic write denied")):
            result = checkpoint(self.root)
            self.assertEqual(result["freshness"], "regeneration-failed")
            self.assertEqual(load(self.root), state)
            self.assertEqual(checkpoint(self.root)["freshness"], "regeneration-failed")
        self.assertEqual(generate(self.root, confirmed=True)["freshness"], "fresh")
        registry_path(self.root).write_text('{"schema_version":"future"}', encoding="utf-8")
        original = registry_path(self.root).read_bytes()
        with self.assertRaises(ResearchError):
            generate(self.root, confirmed=True)
        self.assertEqual(registry_path(self.root).read_bytes(), original)
        self.assertEqual(load(self.root), state)

    def test_concurrent_offer_cas(self):
        self.candidates()
        structure = inspect(self.root)["preview"]["structure"]
        args = [sys.executable, str(SCRIPTS / "canvas_lifecycle.py"),
                str(self.root), "offer", "--structure", structure]
        first = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        second = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        first.communicate(timeout=90)
        second.communicate(timeout=90)
        self.assertEqual(sorted([first.returncode, second.returncode]), [0, 2])
        self.assertFalse(inspect(self.root)["preview"]["should_offer"])

    def test_default_mutation_cli_does_not_generate(self):
        root = self.root / "new"
        self.cli("init", root, "--name", "SYNTHETIC new", script="update_project.py")
        self.assertFalse(canvas_path(root).exists())
        self.assertFalse(registry_path(root).exists())
        self.cli("add-item", root, "--type", "Idea", "--title", "Toy",
                 "--module", "topic", script="update_project.py")
        self.assertFalse(canvas_path(root).exists())

    def test_snapshot_escapes_malicious_title_and_literal_marker(self):
        add_item(self.root, kind="Idea", title="</script><script>alert(1)</script> __RN_VIEWS_JSON__",
                 module="topic")
        self.assertEqual(generate(self.root, confirmed=True)["freshness"], "fresh")
        page = canvas_path(self.root).read_text(encoding="utf-8")
        self.assertNotIn("</script><script>alert(1)", page)
        self.assertIn("rn-snapshot-provenance", page)
        self.assertIn("current freshness is unknown offline", page)


    def test_pending_offer_not_repeated_after_structure_changes(self):
        self.candidates()
        offered = self.offer()["lifecycle"]["last_offered"]
        create_branch(self.root, "New route", "Synthetic", ["Stop"])
        self.assertFalse(inspect(self.root)["preview"]["should_offer"])
        decide(self.root, "defer", confirmed=True, structure=offered)
        self.assertTrue(inspect(self.root)["preview"]["should_offer"])
        self.offer()
        decide(self.root, "never", confirmed=True)
        self.assertFalse(inspect(self.root)["preview"]["should_offer"])
        decide(self.root, "ask", confirmed=True)
        self.assertTrue(inspect(self.root)["preview"]["should_offer"])

    def test_legacy_classic_identity_and_truncated_snapshot(self):
        from build_canvas import build_canvas
        self.candidates()
        classic = build_canvas(self.root)
        canvas_path(self.root).unlink()
        status = inspect(self.root)
        self.assertEqual(status["freshness"], "legacy-classic-only")
        self.assertTrue(status["usable_classic_snapshot"])
        self.assertFalse(status["preview"]["should_offer"])
        classic.write_text("not a Research Canvas", encoding="utf-8")
        self.assertTrue(inspect(self.root)["preview"]["should_offer"])
        self.assertEqual(generate(self.root, confirmed=True)["freshness"], "fresh")
        page = canvas_path(self.root).read_text(encoding="utf-8")
        canvas_path(self.root).write_text(page.rsplit("</html>", 1)[0], encoding="utf-8")
        state = inspect(self.root)
        self.assertFalse(state["usable_snapshot"])
        self.assertEqual(state["freshness"], "stale")

    def test_authorized_cli_checkpoints_and_legacy_stdout(self):
        exp = add_item(self.root, kind="Experiment", title="Synthetic protocol",
                       module="experiment")
        self.assertEqual(generate(self.root, confirmed=True)["freshness"], "fresh")
        def mutate(script, *args):
            p = self.cli(*args, script=script, check=False)
            self.assertEqual(p.returncode, 0, p.stderr)
            json.loads(p.stdout)
            return p.stderr
        before = canvas_path(self.root).read_bytes()
        stderr = mutate("v02_project.py", "branch-create", self.root,
                        "--title", "Manual route", "--goal", "Toy",
                        "--stop-condition", "Stop")
        self.assertIn('"freshness": "stale"', stderr)
        self.assertEqual(canvas_path(self.root).read_bytes(), before)
        decide(self.root, "on-change", confirmed=True)
        operations = [
            ("interview.py", self.root, "start", "--topic", "Synthetic"),
            ("v02_project.py", "milestone-create", self.root, "--title",
             "Synthetic review", "--criterion", "Evidence required"),
            ("v03_project.py", "run-plan", self.root, "--experiment", exp["id"],
             "--title", "Synthetic planned run", "--attempt", "1"),
        ]
        for script, *args in operations:
            self.assertIn('"rebuilt": true', mutate(script, *args))
            self.assertEqual(inspect(self.root)["freshness"], "fresh")
        state = load(self.root)
        layout = self.root / "layout.json"
        layout.write_text(json.dumps({"schema_version": "canvas-layout-v1",
            "project_id": state["project"]["project_id"],
            "graph_revision": state["project"]["revision"], "view_name": "default",
            "author": "synthetic", "positions": {}, "viewport": {"x": 0, "y": 0, "z": 1},
            "collapsed": [], "pinned_groups": []}), encoding="utf-8")
        self.assertIn('"rebuilt": true', mutate("canvas_views.py", "save", self.root, layout))
        self.assertEqual(inspect(self.root)["freshness"], "fresh")
        self.assertEqual(load(self.root), state)
        # Read-only calls must not trigger a rebuild, even if a snapshot is stale.
        add_item(self.root, kind="Idea", title="Later work", module="topic")
        self.assertEqual(mutate("v02_project.py", "session-list", self.root), "")
        self.assertEqual(inspect(self.root)["freshness"], "stale")

    def test_cli_failure_report_preserves_committed_result(self):
        self.candidates()
        generate(self.root, confirmed=True)
        decide(self.root, "on-change", confirmed=True)
        registry_path(self.root).write_text('{"schema_version":"invalid"}', encoding="utf-8")
        p = self.cli("branch-create", self.root, "--title", "Committed synthetic route",
                     "--goal", "Toy", "--stop-condition", "Stop",
                     script="v02_project.py", check=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout))
        self.assertIn('"mutation_committed": true', p.stderr)
        self.assertIn('"freshness": "regeneration-failed"', p.stderr)
        self.assertTrue(any(i["title"] == "Committed synthetic route"
                            for i in load(self.root)["items"]))


if __name__ == "__main__":
    unittest.main()
