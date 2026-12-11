#!/usr/bin/env python3
"""Build a self-contained, offline hierarchy workspace without changing state."""
import argparse
from pathlib import Path
from rn_core import paths, atomic_text, ResearchError
from unified_graph import unified_graph
from workspace_hierarchy import read
from build_canvas import embedded_json

def build_hierarchy(root):
    graph = unified_graph(root)
    doc = read(root, graph)
    template = Path(__file__).resolve().parents[1] / "templates" / "hierarchy_canvas.html"
    src = template.read_text(encoding="utf-8")
    if src.count("__RN_HIERARCHY_JSON__") != 1:
        raise ResearchError("Invalid hierarchy template")
    dest = paths(root)["root"] / "research" / "canvas" / "hierarchy.html"
    from rich_text import inject
    atomic_text(dest, inject(src.replace("__RN_HIERARCHY_JSON__", embedded_json({"graph":graph,"hierarchy":doc}))))
    return dest

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    a=p.parse_args()
    try:
        print(build_hierarchy(a.root))
    except (ResearchError, ValueError, OSError) as exc:
        p.error(str(exc))
