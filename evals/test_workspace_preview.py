"""Preview packaging contract: fixture only, explicit HTML allowlist and manifest."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from make_workspace_preview import preview, DEMO_NOTE

class PreviewContractTests(unittest.TestCase):
    def test_preview_bundle(self):
        with tempfile.TemporaryDirectory(prefix="rn-preview-contract-") as td:
            output = Path(td) / "preview"
            preview(output)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertIs(manifest["synthetic"], True)
            self.assertEqual(manifest["entrypoint"], "index.html")
            self.assertIn('href="canvas/hierarchy.html"', (output / "index.html").read_text(encoding="utf-8"))
            self.assertEqual(set(manifest["sha256"]), {
                "index.html", "canvas/hierarchy.html", "canvas/protected-hierarchy.html", "canvas/unified.html", "canvas/index.html",
                "canvas/decisions.html", "dashboard/index.html", DEMO_NOTE})
            for name, digest in manifest["sha256"].items():
                self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), digest)
            self.assertEqual({p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()},
                             set(manifest["sha256"]) | {"README.txt", "manifest.json"})
            self.assertIn("Workspace planning note", (output / DEMO_NOTE).read_text(encoding="utf-8"))
            self.assertIn("SYNTHETIC", (output / "canvas/hierarchy.html").read_text(encoding="utf-8"))
            import re
            def data(name):
                html=(output/name).read_text(encoding="utf-8")
                # The editor embeds a JSON payload, not mutable project files.
                match=re.search(r'<script[^>]*id="[^"]*"[^>]*type="application/json"[^>]*>(.*?)</script>',html,re.S)
                if not match:
                    match=re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',html,re.S)
                self.assertIsNotNone(match)
                return json.loads(match.group(1))
            editable=data("canvas/hierarchy.html")
            protected=data("canvas/protected-hierarchy.html")
            self.assertFalse(editable["graph"]["nodes"])
            self.assertEqual(len(editable["hierarchy"]["draft_nodes"]),7)
            self.assertTrue(any(n["type"]=="Hypothesis" for n in editable["hierarchy"]["draft_nodes"].values()))
            self.assertTrue(protected["graph"]["nodes"])
            with self.assertRaises(ValueError):
                preview(output)
