#!/usr/bin/env python3
"""Generate an isolated synthetic research project and an allowlisted offline preview."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rn_core import init_project, add_item, add_relation, load
from unified_graph import unified_graph
from workspace_hierarchy import read, save
from build_dashboard import build

METHODS = "group:" + "a" * 32
VALIDATION = "group:" + "b" * 32
EXPERIMENTS = "group:" + "c" * 32
RESOURCES = "group:" + "d" * 32
ALIAS = "ref:" + "e" * 32
DEMO_NOTE = "research/workspace/notes/toy-method.md"

def fixture(root):
    """Only call with a new, disposable project directory."""
    root = Path(root)
    if root.exists():
        raise ValueError("Fixture root must not exist")
    init_project(root, "SYNTHETIC DEMO — Research Node Workspace",
                 "Can a toy retrieval algorithm improve a fictional metric? Not real research.")
    def add(kind, title, module, **kwargs):
        return add_item(root, kind=kind, title=title, module=module,
                        description="SYNTHETIC UI TEST ONLY — not academic evidence.", **kwargs)
    q = add("ResearchQuestion", "Toy research question", "topic")
    method = add("Method", "Candidate fusion method", "topic")
    hypothesis = add("Hypothesis", "Unverified toy hypothesis", "topic")
    dataset = add("DatasetOrMaterial", "Shared toy dataset", "experiment")
    experiment = add("Experiment", "Baseline comparison", "experiment")
    ablation = add("Experiment", "Ablation plan", "experiment")
    task = add("Task", "Review experiment protocol", "experiment", workflow="ready-for-agent")
    add_relation(root, method["id"], q["id"], "depends-on")
    add_relation(root, experiment["id"], hypothesis["id"], "tests")
    add_relation(root, experiment["id"], dataset["id"], "depends-on")
    add_relation(root, ablation["id"], method["id"], "depends-on")
    add_relation(root, task["id"], experiment["id"], "depends-on")
    before = load(root)
    graph = unified_graph(root)
    doc = read(root, graph)
    def key(item):
        return "item:" + item["id"]
    doc["containers"] = {METHODS: "Methods", VALIDATION: "Validation plan",
                         EXPERIMENTS: "Experiment group", RESOURCES: "Resources"}
    doc["parents"] = {key(method): METHODS, key(hypothesis): METHODS,
                      EXPERIMENTS: VALIDATION, key(experiment): EXPERIMENTS,
                      key(ablation): EXPERIMENTS, key(task): VALIDATION,
                      key(dataset): RESOURCES}
    doc["references"] = {ALIAS: {"target": key(dataset), "parent": EXPERIMENTS}}
    doc["node_details"] = {
        key(method): {"summary":"Explore score fusion as a toy planning example.",
                      "fields":{"mechanism":"Weighted combination of two fictional retrieval scores",
                                "inputs":"Toy scores A and B","outputs":"Candidate ranking"},
                      "documents":[DEMO_NOTE]},
        key(dataset): {"summary":"Fictional dataset for UI acceptance only.",
                       "fields":{"size":"100 synthetic rows","version":"demo-v1","split":"80 / 10 / 10"},
                       "documents":[]},
    }
    from workspace_hierarchy import initialize_note
    save(root, doc, expected_revision=0,
         expected_research_revision=graph["project_revision"])
    initialize_note(root, key(method), DEMO_NOTE)
    assert load(root) == before, "Organization changed scientific state"
    build(root, require_unified=True)
    assert load(root) == before, "Preview generation changed scientific state"
    return {"question": key(q), "dataset": key(dataset), "experiment": key(experiment),
            "task": key(task), "method": key(method)}

def revision():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[1], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"

def preview(output):
    output = Path(output).resolve()
    if output.exists():
        raise ValueError("Preview output must be a new directory (no overwrite)")
    with tempfile.TemporaryDirectory(prefix="rn-synthetic-preview-") as td:
        root = Path(td) / "project"
        fixture(root)
        from build_hierarchy_canvas import build_hierarchy
        build_hierarchy(root, preview=True)
        output.mkdir(parents=True)
        # Explicit HTML allowlist; never package raw project state, logs or chat.
        files = ("canvas/hierarchy.html", "canvas/unified.html",
                 "canvas/index.html", "canvas/decisions.html", "dashboard/index.html")
        hashes = {}
        for name in files:
            src = root / "research" / name
            if not src.is_file():
                raise RuntimeError("Missing preview page: " + name)
            dest = output / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            hashes[name] = hashlib.sha256(dest.read_bytes()).hexdigest()
        # Exactly one explicitly named synthetic Markdown example, never raw project files.
        source_note = root / DEMO_NOTE
        note = output / DEMO_NOTE
        note.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_note, note)
        hashes[DEMO_NOTE] = hashlib.sha256(note.read_bytes()).hexdigest()
        # One unmistakable start page; preserve historical pages under canvas/.
        landing = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Research Navigator v0.9 Preview</title>
<style>body{background:#20242a;color:#e4eaf1;font:16px system-ui;margin:8vh auto;max-width:720px;padding:24px}a{display:block;color:#b5d8ff;margin:16px 0}a.primary{background:#33577a;padding:18px;border-radius:8px;font-weight:bold;text-decoration:none}small{color:#acb8c5}</style>
<h1>Research Navigator · v0.9 preview</h1><p>SYNTHETIC TEST DATA — not scientific evidence.</p>
<a class="primary" href="canvas/hierarchy.html">Open Research Node Editor →</a>
<p>Infinite canvas · typed nodes · draft links · nested subgraphs</p>
<a href="canvas/unified.html">Unified editor (legacy)</a><a href="canvas/index.html">Classic canvas (legacy)</a><a href="dashboard/index.html">Project dashboard</a>
<small>Offline preview. Draft changes are not canonical research results.</small></html>"""
        (output / "index.html").write_text(landing, encoding="utf-8")
        hashes["index.html"] = hashlib.sha256((output / "index.html").read_bytes()).hexdigest()
        (output / "README.txt").write_text(
            "SYNTHETIC TEST DATA — NOT SCIENTIFIC EVIDENCE\n"
            "Extract the entire ZIP; open index.html, then Open Research Node Editor.\n"
            "Try double-clicking Validation plan, then Experiment group.\n"
            "Shift+A adds a typed planning node. Drag output socket to input socket to link. Delete draft nodes or unlink via Inspector.\n"
            "Enter Methods and select Candidate fusion method to see parameters and open its synthetic Markdown note.\n"
            "Auto layout arranges the current scope. Double-click a wire to add a routing waypoint.\n"
            "Draft export does not update a real project. Do not import it into one.\n"
            "Unified and classic canvases are offline snapshots, not live Agent sessions.\n"
            "See manifest.json for the tested commit and file hashes.\n", encoding="utf-8")
        (output / "manifest.json").write_text(json.dumps({
            "synthetic": True, "commit": revision(),
            "github_run_id": os.environ.get("GITHUB_RUN_ID"),
            "entrypoint": "index.html", "sha256": hashes,
        }, indent=2) + "\n", encoding="utf-8")
    return output

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    print(preview(args.output))
