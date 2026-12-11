import copy
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import ResearchError, init_project, add_item, load
from workspace_hierarchy import empty, validate, project, read, save
from unified_graph import unified_graph
from build_hierarchy_canvas import build_hierarchy

G="group:"+"a"*32
H="group:"+"b"*32
R="ref:"+"c"*32
A="item:A"
B="item:B"
class HierarchyTests(unittest.TestCase):
    def setUp(self):
        self.graph={"project_id":"test","project_revision":1,
                    "nodes":[{"id":A,"label":"A","statuses":{}},{"id":B,"label":"B","statuses":{}}],
                    "edges":[{"id":"edge:1","from":A,"to":B,"type":"tests","provenance":{"collection":"relations"}}]}
        self.doc=empty("test")
        self.doc["containers"]={G:"Validation",H:"Nested"}
        self.doc["parents"]={H:G,A:H}
        self.doc["references"]={R:{"target":B,"parent":H}}
    def test_nested_projection(self):
        before=copy.deepcopy(self.graph)
        top=project(self.graph,self.doc)
        self.assertEqual({n["id"] for n in top["nodes"]},{G,B})
        self.assertEqual(top["edges"][0]["from"],G)
        self.assertEqual(top["edges"][0]["original_from"],A)
        inner=project(self.graph,self.doc,H)
        self.assertEqual({n["id"] for n in inner["nodes"]},{A,R})
        self.assertEqual(inner["external_edges"][0]["visible_endpoint"],A)
        self.assertEqual(next(n for n in inner["nodes"] if n["id"]==R)["canonical_ref"],B)
        self.assertEqual(self.graph,before)
    def test_draft_nodes_and_links_are_separate_from_canonical_graph(self):
        d="draft:"+"1"*32
        link="draft-link:"+"2"*32
        self.doc["draft_nodes"]={d:{"type":"EvidenceLink","title":"Planned evidence",
                                   "description":"Not verified","status":"created"}}
        self.doc["draft_edges"]={link:{"from":d,"to":A,"type":"supports"}}
        self.doc["parents"][d]=H
        before=copy.deepcopy(self.graph)
        projected=project(self.graph,self.doc,H)
        self.assertTrue(next(n for n in projected["nodes"] if n["id"]==d)["draft"])
        edge=next(e for e in projected["edges"] if e["id"]==link)
        self.assertTrue(edge["draft"])
        self.assertFalse(edge["provenance"]["scientifically_verified"])
        self.assertEqual(self.graph,before)
        for mutate in [lambda v:v["draft_nodes"][d].update(status="experimentally-supported"),
                       lambda v:v["draft_edges"][link].update(to="missing"),
                       lambda v:v["draft_edges"][link].update(to=d),
                       lambda v:v["draft_edges"].update({"draft-link:"+"3"*32:v["draft_edges"][link]})]:
            candidate=copy.deepcopy(self.doc);mutate(candidate)
            with self.assertRaises(ResearchError):validate(candidate,self.graph)

    def test_group_links_are_workspace_only_and_keep_original_endpoints(self):
        link="draft-link:"+"4"*32
        self.doc["draft_edges"]={link:{"from":G,"to":B,"type":"precedes"}}
        before=copy.deepcopy(self.graph)
        projected=project(self.graph,self.doc)
        edge=next(e for e in projected["edges"] if e["id"]==link)
        self.assertTrue(edge["group_link"])
        self.assertTrue(edge["draft"])
        self.assertEqual((edge["original_from"],edge["original_to"]),(G,B))
        self.assertFalse(edge["provenance"]["scientifically_verified"])
        self.assertEqual(self.graph,before)
        bad=copy.deepcopy(self.doc)
        bad["draft_edges"][link]["to"]=R
        with self.assertRaises(ResearchError):validate(bad,self.graph)
        # Ungroup must repair ownership and remove only links to the deleted group.
        del self.doc["containers"][G]
        self.doc["parents"][H]=None
        del self.doc["draft_edges"][link]
        validate(self.doc,self.graph)
        self.assertEqual(self.doc["parents"][A],H)
        self.assertEqual(self.doc["references"][R]["target"],B)
        self.assertEqual(self.graph,before)

    def test_invalid_documents(self):
        for mutate in [lambda d:d["parents"].update({G:H}),
                       lambda d:d["parents"].update({G:"missing"}),
                       lambda d:d["parents"].update({A:R}),
                       lambda d:d["references"][R].update(target="missing"),
                       lambda d:d.update(project_id="foreign"),
                       lambda d:d.update(revision=True)]:
            d=copy.deepcopy(self.doc);mutate(d)
            with self.assertRaises(ResearchError):validate(d,self.graph)
    def test_real_workspace_no_canonical_change(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"project"
            init_project(root,"Synthetic hierarchy")
            item=add_item(root,kind="Idea",title="Synthetic idea",module="topic")
            before=load(root);graph=unified_graph(root)
            doc=read(root,graph)
            self.assertEqual(doc["revision"],0)
            doc["containers"][G]="Group <script>alert(1)</script>"
            doc["parents"]["item:"+item["id"]]=G
            rev=graph["project_revision"]
            updated=save(root,doc,expected_revision=0,expected_research_revision=rev)
            self.assertEqual(updated["revision"],1)
            self.assertEqual(load(root),before)
            with self.assertRaises(ResearchError):save(root,doc,expected_revision=0,expected_research_revision=rev)
            with self.assertRaises(ResearchError):save(root,updated,expected_revision=1,expected_research_revision=rev+1)
            page=build_hierarchy(root).read_text(encoding="utf-8")
            self.assertIn("Hierarchical Research Workspace",page)
            self.assertNotIn("Group <script>alert(1)</script>",page)
            self.assertEqual(load(root),before)

if __name__=="__main__":unittest.main()
