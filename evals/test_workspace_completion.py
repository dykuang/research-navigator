"""End-to-end workspace completion tests. No real project writes."""
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import init_project, load, add_item, add_relation, ResearchError
from rn_interview import start, add_questions, answer, read as read_interview, interview_path
from rn_proposals import queue_proposal, approve_proposal, preview_proposal
from workspace_blueprint import preview, apply, build_plan
from workspace_handoff import promotion, reconcile, edge_request, reconcile_edge
from workspace_hierarchy import read, save, validate, project
from unified_graph import unified_graph

class CompletionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(prefix="rn-v09-completion-")
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)/"project"
        init_project(self.root,"Synthetic completion","Toy research")
    def state(self):
        g=unified_graph(self.root)
        return g,read(self.root,g)
    def save(self,g,d):
        return save(self.root,d,expected_revision=d["revision"],expected_research_revision=g["project_revision"])
    def test_direct_entry_and_starter(self):
        before=load(self.root)
        cli=Path(__file__).resolve().parents[1]/"scripts"/"workspace_blueprint.py"
        subprocess.run([sys.executable,str(cli),str(self.root),"open"],check=True,capture_output=True,text=True,encoding="utf-8")
        self.assertTrue((self.root/"research/canvas/hierarchy.html").exists())
        self.assertFalse(interview_path(self.root).exists())
        self.assertEqual(load(self.root),before)
        plan=preview(self.root,"starter")
        with self.assertRaises(ResearchError):apply(self.root,"starter",approval_digest=plan["approval_digest"])
        result=apply(self.root,"starter",approval_digest=plan["approval_digest"],confirmed=True)
        g,d=self.state()
        self.assertEqual(len(d["draft_nodes"]),9)
        self.assertTrue(all(n["status"]=="created" for n in d["draft_nodes"].values()))
        self.assertEqual(set(d["parents"][i] for i in d["draft_nodes"]),{result["group"]})
        with self.assertRaises(ResearchError):apply(self.root,"starter",approval_digest=plan["approval_digest"],confirmed=True)
        path=Path(build_plan(self.root)["path"])
        self.assertIn("Candidate idea",path.read_text(encoding="utf-8"))
        self.assertIn("not verified evidence",path.read_text(encoding="utf-8"))
        self.assertFalse(interview_path(self.root).exists())
        self.assertEqual(load(self.root),before)
    def test_confirmed_brief_import_and_stale_guard(self):
        with self.assertRaises(ResearchError):preview(self.root,"brief")
        start(self.root,topic="Toy")
        for q in ("Goal?","Unanswered?"):
            add_questions(self.root,[{"text":q,"why":"Toy","options":"A or B","recommendation":"A","lowest_cost_check":"Toy check","depends_on":[]}])
        answer(self.root,"Q-0001","First answer")
        p=preview(self.root,"brief")
        answer(self.root,"Q-0001","Changed answer",revise=True)
        with self.assertRaises(ResearchError):apply(self.root,"brief",approval_digest=p["approval_digest"],confirmed=True)
        before=load(self.root);interview=read_interview(self.root)
        p=preview(self.root,"brief")
        apply(self.root,"brief",approval_digest=p["approval_digest"],confirmed=True)
        _,d=self.state()
        rows=list(d["draft_nodes"].values())
        self.assertTrue(any("Changed answer" in n["description"] for n in rows))
        self.assertFalse(any("First answer" in n["description"] for n in rows))
        self.assertTrue(any("Unresolved; not confirmed" in n["description"] for n in rows))
        self.assertEqual(load(self.root),before);self.assertEqual(read_interview(self.root),interview)
    def test_approved_promotion_and_reconciliation(self):
        target=add_item(self.root,kind="Experiment",title="Toy experiment",module="experiment")
        ident="draft:"+"a"*32;edge="draft-link:"+"b"*32;group="group:"+"c"*32
        g,d=self.state()
        d["containers"][group]="Plan";d["parents"][ident]=group
        d["draft_nodes"]={ident:{"type":"Idea","title":"Toy idea","description":"Unverified","status":"incomplete"}}
        d["draft_edges"]={edge:{"from":ident,"to":"item:"+target["id"],"type":"depends-on"}}
        d["node_details"]={ident:{"summary":"Toy","fields":{"core_idea":"Test"},"documents":[]}}
        d["layout"]={ident:{"x":12,"y":25}}
        d["cameras"]={ident:{"x":10,"y":20,"z":.8}}
        self.save(g,d)
        before=load(self.root)
        req=promotion(self.root,ident,"topic")
        pid=queue_proposal(self.root,req)["proposal_id"]
        self.assertEqual(load(self.root),before)
        with self.assertRaises(ResearchError):reconcile(self.root,ident,pid,confirmed=True)
        approve_proposal(self.root,pid,confirmed=True)
        after=load(self.root)
        new=reconcile(self.root,ident,pid,confirmed=True)["canonical_id"]
        g,d=self.state()
        self.assertNotIn(ident,d["draft_nodes"])
        self.assertEqual(d["parents"][new],group)
        self.assertEqual(d["draft_edges"][edge]["from"],new)
        self.assertEqual(d["node_details"][new]["fields"]["core_idea"],"Test")
        self.assertEqual(d["layout"][new]["x"],12)
        self.assertEqual(d["cameras"][new]["z"],.8)
        self.assertEqual(d["node_statuses"][new],"incomplete")
        self.assertEqual(load(self.root),after)
        with self.assertRaises(ResearchError):reconcile(self.root,ident,pid,confirmed=True)
    def test_safe_canonical_replacement_and_route_repair(self):
        a=add_item(self.root,kind="Experiment",title="Toy experiment",module="experiment")
        b=add_item(self.root,kind="Idea",title="Toy idea",module="topic")
        add_relation(self.root,a["id"],b["id"],"tests")
        g,d=self.state()
        e=next(e for e in g["edges"] if e["provenance"].get("collection")=="relations")
        d["wire_routes"]={e["id"]:{"scope":None,"points":[{"x":30,"y":50}]}}
        self.save(g,d)
        with self.assertRaises(ResearchError):
            preview_proposal(self.root,edge_request(self.root,e["id"],"replace-relation",new_relation="supports"))
        before=load(self.root)
        req=edge_request(self.root,e["id"],"replace-relation",new_relation="depends-on")
        pid=queue_proposal(self.root,req)["proposal_id"]
        self.assertEqual(load(self.root),before)
        approve_proposal(self.root,pid,confirmed=True)
        self.assertTrue(reconcile_edge(self.root,pid,confirmed=True)["removed"])
        g,d=self.state()
        self.assertNotIn(e["id"],d["wire_routes"])
        self.assertIn({"from":a["id"],"to":b["id"],"type":"depends-on"},load(self.root)["relations"])
        self.assertNotIn({"from":a["id"],"to":b["id"],"type":"tests"},load(self.root)["relations"])
    def test_independent_status_for_populated_nodes_groups_and_aliases(self):
        item=add_item(self.root,kind="Hypothesis",title="Populated hypothesis",module="topic",
                      description="Detailed existing content")
        graph,d=self.state()
        canonical="item:"+item["id"]
        group="group:"+"1"*32
        alias="ref:"+"2"*32
        draft="draft:"+"3"*32
        d["containers"][group]="Plan"
        d["references"][alias]={"target":canonical,"parent":group}
        d["draft_nodes"]={draft:{"type":"Idea","title":"Populated draft",
                                 "description":"Existing draft content","status":"incomplete"}}
        d["node_details"]={canonical:{"summary":"Existing summary","fields":{"statement":"Toy proposition"},
                                     "documents":["research/notes/hypothesis.md"]}}
        d["node_statuses"]={canonical:"active",group:"incomplete"}
        before=load(self.root)
        updated=self.save(graph,d)
        original=next(n for n in graph["nodes"] if n["id"]==canonical)
        # A projected annotation must leave every original scientific field intact.
        rows={n["id"]:n for n in project(graph,updated)["nodes"]}
        self.assertEqual(rows[canonical]["statuses"],dict(original["statuses"],planning_status="active"))
        self.assertEqual(rows[group]["statuses"]["planning_status"],"incomplete")
        self.assertEqual(rows[draft]["statuses"]["planning_status"],"incomplete")
        linked=next(n for n in project(graph,updated,group)["nodes"] if n["id"]==alias)
        self.assertEqual(linked["statuses"]["planning_status"],"active")
        self.assertEqual(linked["workspace_details"],d["node_details"][canonical])
        self.assertEqual(load(self.root),before)
        self.assertEqual(read(self.root,graph)["node_statuses"],d["node_statuses"])
        for key,value in ((canonical,"verified"),(alias,"active"),(draft,"active"),("unknown","created")):
            bad=copy.deepcopy(updated);bad["node_statuses"][key]=value
            with self.assertRaises(ResearchError):validate(bad,graph)
        # Old registries with no status annotation remain valid.
        legacy=copy.deepcopy(updated);del legacy["node_statuses"]
        validate(legacy,graph)

    def test_port_policy_and_camera_bounds(self):
        p=preview(self.root,"starter");apply(self.root,"starter",approval_digest=p["approval_digest"],confirmed=True)
        g,d=self.state();nodes=d["draft_nodes"]
        idea=next(k for k,v in nodes.items() if v["type"]=="Idea")
        method=next(k for k,v in nodes.items() if v["type"]=="Method")
        d["draft_edges"]["draft-link:"+"f"*32]={"from":idea,"to":method,"type":"tests"}
        with self.assertRaises(ResearchError):self.save(g,d)
        g,d=self.state();d["cameras"]={"root":{"x":0,"y":0,"z":99}}
        with self.assertRaises(ResearchError):validate(d,g)

if __name__=="__main__":unittest.main()
