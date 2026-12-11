#!/usr/bin/env python3
"""Build one offline unified research node editor, preserving the classic Canvas."""
from pathlib import Path
import html
from rn_core import now
import argparse

from rn_core import paths, atomic_text, ResearchError
from unified_graph import unified_graph
from canvas_views import load_views
from build_canvas import embedded_json

def build_unified(root):
    graph = unified_graph(root)
    views = load_views(root)
    template = Path(__file__).resolve().parents[1] / "templates" / "unified_canvas.html"
    src = template.read_text(encoding="utf-8")
    if src.count("__RN_GRAPH_JSON__") != 1 or src.count("__RN_VIEWS_JSON__") != 1:
        raise ResearchError("unified canvas template payload markers are invalid")
    # Insert the provenance before embedding user-controlled graph text.
    stamp = ("Offline snapshot | generated " + now() +
             " | research revision " + str(graph["project_revision"]) +
             " | interview revision " + str(graph["interview"]["revision"]) +
             " | context revision " + str(graph["context_revision"]) +
             " | regenerate and reload manually; current freshness is unknown offline.")
    if "<aside><div>" not in src:
        raise ResearchError("unified canvas provenance insertion point missing")
    src = src.replace("<aside><div>", '<aside><div><p id="rn-snapshot-provenance" class="info">' + html.escape(stamp) + '</p>', 1)
    # Split the original template once; never replace placeholders inside injected JSON.
    import re
    payloads = {"__RN_GRAPH_JSON__": embedded_json(graph), "__RN_VIEWS_JSON__": embedded_json(views)}
    output = re.sub(r"__RN_GRAPH_JSON__|__RN_VIEWS_JSON__", lambda m: payloads[m.group()], src)
    from build_hierarchy_canvas import build_hierarchy
    build_hierarchy(root)
    output = output.replace("<aside><div>", '<aside><div><p><a href="hierarchy.html">Hierarchical Workspace (v0.9 preview)</a></p>', 1)
    destination = paths(root)["root"] / "research" / "canvas" / "unified.html"
    from rich_text import inject
    atomic_text(destination, inject(output))
    return destination

if __name__=="__main__":
    p=argparse.ArgumentParser(description="Generate offline unified Research Node Editor")
    p.add_argument("root")
    args=p.parse_args()
    try:
        from build_dashboard import build
        build(args.root, require_unified=True)
        print(paths(args.root)["root"] / "research" / "canvas" / "unified.html")
    except (ResearchError,ValueError,OSError) as exc: p.error(str(exc))
