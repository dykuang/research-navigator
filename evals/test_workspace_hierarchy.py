import copy
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import ResearchError, init_project, add_item, load
from workspace_hierarchy import empty, validate, project, read, save, initialize_note, document_refs, safe_document_path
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
    def test_view_visibility_is_separate_from_canonical_and_owned_data(self):
        d="draft:"+"9"*32
        link="draft-link:"+"8"*32
        self.doc["draft_nodes"]={d:{"type":"Note","title":"Child note",
                                    "description":"Retained text","status":"incomplete"}}
        self.doc["parents"][d]=A
        self.doc["draft_edges"]={link:{"from":d,"to":B,"type":"precedes"}}
        self.doc["view"]={"hidden_nodes":{A:True},"hidden_edges":{},"isolated_nodes":{}}
        before=copy.deepcopy(self.graph)
        old=copy.deepcopy(self.doc)
        self.assertEqual({n["id"] for n in project(self.graph,self.doc,H)["nodes"]},{R})
        self.assertEqual(project(self.graph,self.doc)["edges"],[])
        self.assertEqual(self.doc,old)
        self.doc["view"]["hidden_nodes"].clear()
        self.assertEqual({n["id"] for n in project(self.graph,self.doc,H)["nodes"]},{A,R})
        self.assertEqual(len(project(self.graph,self.doc)["edges"]),2)
        self.doc["view"]["isolated_nodes"][A]=True
        top=project(self.graph,self.doc)
        self.assertEqual({n["id"] for n in top["nodes"]},{G,B})
        self.assertEqual(len(top["edges"]),1) # child link is projected through the outer group
        self.assertEqual(project(self.graph,self.doc,H)["external_edges"],[])
        self.doc["view"]["isolated_nodes"].clear()
        self.doc["view"]["hidden_edges"]["edge:1"]=True
        self.assertEqual([e["id"] for e in project(self.graph,self.doc)["edges"]],[link])
        self.assertEqual(self.graph,before)
        self.assertEqual(self.doc["draft_nodes"][d]["description"],"Retained text")
        for key,ident,value in (("hidden_nodes",d,True),("hidden_edges",link,True),
                                ("isolated_nodes",R,True),("hidden_nodes",A,False),
                                ("hidden_edges","unknown",True)):
            bad=copy.deepcopy(self.doc);bad["view"][key][ident]=value
            with self.assertRaises(ResearchError):validate(bad,self.graph)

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

    def test_typed_content_paths_and_layout(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"project"
            init_project(root,"Synthetic content")
            item=add_item(root,kind="Idea",title="Toy idea",module="topic")
            graph=unified_graph(root)
            ident="item:"+item["id"]
            doc=read(root,graph)
            before=load(root)
            note="research/workspace/notes/idea.md"
            doc["node_details"]={ident:{"summary":"Toy summary","fields":{"core_idea":"Toy approach","risk":"Unknown"},"documents":[note]}}
            doc["layout"]={ident:{"x":-12.5,"y":210}}
            updated=save(root,doc,expected_revision=0,expected_research_revision=graph["project_revision"])
            self.assertEqual(document_refs(root,updated)[note],"missing")
            file=initialize_note(root,ident,note)
            self.assertIn("Toy approach",file.read_text(encoding="utf-8"))
            self.assertEqual(document_refs(root,updated)[note],"available")
            original=file.read_bytes()
            with self.assertRaises(FileExistsError):initialize_note(root,ident,note)
            self.assertEqual(file.read_bytes(),original)
            self.assertEqual(read(root,graph)["layout"][ident]["x"],-12.5)
            self.assertEqual(load(root),before)
            for unsafe in ("../outside.md","/absolute.md","C:/file.md","https://host/a.md","a/../b.md","a\\\\b.md","a.txt","a/%2e%2e.md"):
                self.assertFalse(safe_document_path(unsafe),unsafe)
            for mutation in [lambda d:d["node_details"][ident]["fields"].update(unknown="bad"),
                             lambda d:d["node_details"][ident].update(documents=["../bad.md"]),
                             lambda d:d["layout"][ident].update(x=float("inf")),
                             lambda d:d.update(wire_routes={"unknown":{"scope":None,"points":[{"x":0,"y":0}]}})]:
                invalid=copy.deepcopy(updated);mutation(invalid)
                with self.assertRaises(ResearchError):validate(invalid,graph)

    def test_optional_edge_properties_preserve_authority(self):
        link="draft-link:"+"5"*32
        self.doc["draft_edges"]={link:{"from":G,"to":B,"type":"precedes",
                                      "label":"Plan","rationale":"Not verified","status":"active"}}
        before=copy.deepcopy(self.graph)
        edge=next(e for e in project(self.graph,self.doc)["edges"] if e["id"]==link)
        self.assertEqual(edge["label"],"Plan")
        self.assertEqual(edge["rationale"],"Not verified")
        self.assertEqual(edge["status"],"active")
        self.assertFalse(edge["provenance"]["scientifically_verified"])
        self.assertEqual(self.graph,before)
        for mutation in [lambda d:d["draft_edges"][link].update(label="x"*121),
                         lambda d:d["draft_edges"][link].update(rationale="x"*2001),
                         lambda d:d["draft_edges"][link].update(status="verified"),
                         lambda d:d["draft_edges"][link].update(verified=True),
                         lambda d:d["draft_edges"][link].update(to=G)]:
            invalid=copy.deepcopy(self.doc);mutation(invalid)
            with self.assertRaises(ResearchError):validate(invalid,self.graph)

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
