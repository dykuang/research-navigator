"""Presentation regression: pinned scripts, preserved raw input and offline CSP."""
from pathlib import Path
import base64
import hashlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rich_text import assets, inject, renderer_revision, svg_label
from rn_core import init_project, load, add_item
from rn_interview import start, add_questions, answer
from blueprint import build, output_path
from build_canvas import build_canvas
from research_lineage import preview, export, output_path as paper_path
from unified_graph import unified_graph
from install_harness import _bundle_files, NAMES


class RichTextTests(unittest.TestCase):
    def test_pinned_assets_and_csp(self):
        scripts=assets()
        self.assertEqual(len(scripts),2)
        self.assertIn("0.16.22",scripts[0])
        self.assertIn("window.RNMath",scripts[1])
        page=inject("""<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"></head><body></body></html>""",hashed_csp=True)
        actual=re.findall(r"<script>(.*?)</script>",page,re.S)
        self.assertEqual(actual,list(scripts))
        for script in actual:
            sri=base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode()
            self.assertIn("'sha256-"+sri+"'",page)
        self.assertNotIn("<script src=",page)
        self.assertNotIn("script-src 'unsafe-inline'",page)
        live=inject("<html><head></head><body></body></html>",nonce="test_abc-12")
        self.assertEqual(live.count('<script nonce="test_abc-12">'),2)
        self.assertRegex(renderer_revision(),r"^[a-f0-9]{64}$")
        self.assertIn("〔公式〕",svg_label(r"Loss $\frac{a}{b}$",23))
        self.assertNotIn(r"\frac",svg_label(r"Loss $\frac{a}{b}$",23))

    def test_all_generated_pages_include_local_renderer_without_state_change(self):
        with tempfile.TemporaryDirectory(prefix="rn-math-") as folder:
            root=Path(folder)
            question=r"Loss $\frac{1}{n}\sum_{i=1}^{n}x_i^2$"
            init_project(root,"SYNTHETIC math",question)
            start(root,topic=question)
            add_questions(root,[{"text":question,"why":"Test","options":"A/B","recommendation":"A","lowest_cost_check":"Toy"}])
            answer(root,"Q-0001",r"$$\begin{bmatrix}1&2\\3&4\end{bmatrix}$$ <script>window.bad=true</script>")
            claim=add_item(root,kind="Claim",title=question,module="synthesis")
            before=load(root)
            build(root,confirmed=True)
            build_canvas(root)
            plan=preview(root,[claim["id"]],[])
            export(root,[claim["id"]],[],approval_digest=plan["approval_digest"],confirmed=True)
            paths=[output_path(root),paper_path(root),root/"research/dashboard/index.html"]
            paths.extend(root/"research/canvas"/name for name in ("index.html","unified.html","interview.html","decisions.html"))
            for path in paths:
                text=path.read_text(encoding="utf-8")
                self.assertIn("window.RNMath",text,str(path))
                self.assertNotIn("<script>window.bad=true</script>",text,str(path))
                self.assertNotIn("<script src=",text,str(path))
            self.assertEqual(load(root),before)
            self.assertEqual(unified_graph(root)["renderer_revision"],renderer_revision())
        self.assertFalse(Path(folder).exists())

    def test_installer_includes_assets_and_license(self):
        source=Path(__file__).resolve().parents[1]
        files=_bundle_files(source,NAMES[0])
        for name in ("vendor/katex/katex.min.js","vendor/katex/LICENSE","vendor/rn-rich-text.js"):
            self.assertIn(name,files)
            self.assertTrue(files[name].is_file())


if __name__=="__main__":
    unittest.main()
