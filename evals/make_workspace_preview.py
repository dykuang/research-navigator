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
    save(root, doc, expected_revision=0,
         expected_research_revision=graph["project_revision"])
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
        (output / "README.txt").write_text(
            "SYNTHETIC TEST DATA — NOT SCIENTIFIC EVIDENCE\n"
            "Extract the entire ZIP; open canvas/hierarchy.html in a browser.\n"
            "Try double-clicking Validation plan, then Experiment group.\n"
            "Drag, zoom, inspect statuses and create a draft reference.\n"
            "Draft export does not update a real project. Do not import it into one.\n"
            "Unified and classic canvases are offline snapshots, not live Agent sessions.\n"
            "See manifest.json for the tested commit and file hashes.\n", encoding="utf-8")
        (output / "manifest.json").write_text(json.dumps({
            "synthetic": True, "commit": revision(),
            "github_run_id": os.environ.get("GITHUB_RUN_ID"),
            "entrypoint": "canvas/hierarchy.html", "sha256": hashes,
        }, indent=2) + "\n", encoding="utf-8")
    return output

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    print(preview(args.output))
