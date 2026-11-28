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
        set_project(self.root, research_question="Revised synthetic objective", actor="user")
        current = load(self.root)
        diff = preview(self.root, cp["id"])
        self.assertTrue(diff["read_only"])
        self.assertTrue(diff["scope_review_required"])
        self.assertIn(a["id"], diff["items"]["changed"])
        self.assertNotIn(shared["id"], diff["items"]["changed"])
        self.assertNotIn(b["id"], diff["items"]["changed"])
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


if __name__ == "__main__":
    unittest.main()
