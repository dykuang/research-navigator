#!/usr/bin/env python3
"""Build a self-contained, offline hierarchy workspace without changing state."""
import argparse
from pathlib import Path
from rn_core import paths, atomic_text, ResearchError
from unified_graph import unified_graph
from workspace_hierarchy import read, NODE_TYPES, DRAFT_TYPES, DRAFT_RELATIONS, DRAFT_STATUS, NODE_FIELDS, document_refs, PORT_SOURCE_TYPES
from build_canvas import embedded_json
from workspace_blueprint import template_rows
from rn_canvas_semantics import SAFE_RELATIONS
from rn_proposals import PUBLIC_ITEM_TYPES

def build_hierarchy(root, *, preview=False):
    graph = unified_graph(root)
    doc = read(root, graph)
    template = Path(__file__).resolve().parents[1] / "templates" / "hierarchy_canvas.html"
    src = template.read_text(encoding="utf-8")
    if src.count("__RN_HIERARCHY_JSON__") != 1:
        raise ResearchError("Invalid hierarchy template")
    dest = paths(root)["root"] / "research" / "canvas" / "hierarchy.html"
    from rich_text import inject
    atomic_text(dest, inject(src.replace("__RN_HIERARCHY_JSON__", embedded_json({"graph":graph,"hierarchy":doc,"node_types":NODE_TYPES,"draft_types":DRAFT_TYPES,"draft_relations":DRAFT_RELATIONS,"draft_status":DRAFT_STATUS,"node_fields":NODE_FIELDS,"starter_template":template_rows(),"safe_relations":SAFE_RELATIONS,"port_source_types":PORT_SOURCE_TYPES,"public_item_types":PUBLIC_ITEM_TYPES,"document_refs":document_refs(root, doc),"document_base":"../" if preview else "../../"}))))
    return dest

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root")
    a=p.parse_args()
    try:
        print(build_hierarchy(a.root))
    except (ResearchError, ValueError, OSError) as exc:
        p.error(str(exc))
