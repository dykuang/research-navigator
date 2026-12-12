import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from rn_core import init_project,load,add_item,add_relation,ResearchError,atomic_json,workspace_lock
from workspace_hierarchy import read,save,registry_path,project
from workspace_recovery import command,checkpoint_locked,commit_locked,raw_current
from unified_graph import unified_graph
from workspace_blueprint import preview,apply,build_plan
from workspace_handoff import edge_request,reconcile_edge
from rn_proposals import queue_proposal,approve_proposal

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="rn-recovery-")
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"project"
        init_project(self.root,"Recovery test")
        self.file=self.root/"research/experiments/raw.bin"
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(bytes(range(256)))
        self.note=self.root/"research/experiments/run.md"
        self.note.write_bytes(b"# Original experiment\n")
    def state(self):
        g=unified_graph(self.root);return g,read(self.root,g)
    def save(self,g,d):
        return save(self.root,d,expected_revision=d["revision"],expected_research_revision=g["project_revision"])
    def assert_files(self,before):
        self.assertEqual(load(self.root),before)
        self.assertEqual(self.file.read_bytes(),bytes(range(256)))
        self.assertEqual(self.note.read_bytes(),b"# Original experiment\n")
    def test_checkpoint_restore_and_corrupt_registry(self):
        before=load(self.root)
        g,d=self.state()
        ident="draft:"+"1"*32
        d["draft_nodes"]={ident:{"type":"Experiment","title":"Existing experiment","description":"Retain details","status":"incomplete"}}
        d["node_details"]={ident:{"summary":"Metadata","fields":{"objective":"Toy"},"documents":["research/experiments/run.md"]}}
        saved=self.save(g,d)
        snapshot=registry_path(self.root).read_bytes()
        d=copy.deepcopy(saved);d["draft_nodes"].clear();d["node_details"].clear()
        self.save(g,d)
        rows=command(self.root,"checkpoints")["checkpoints"]
        old=next(x["id"] for x in rows if x["revision"]==saved["revision"])
        plan=command(self.root,"restore",checkpoint=old)
        self.assertTrue(plan["read_only"]);self.assertNotIn(ident,self.state()[1]["draft_nodes"])
        with self.assertRaises(ResearchError):
            command(self.root,"restore",checkpoint=old,approval_digest="wrong",confirmed=True)
        restored=command(self.root,"restore",checkpoint=old,approval_digest=plan["approval_digest"],confirmed=True)
        g,d=self.state()
        self.assertGreater(d["revision"],saved["revision"])
        self.assertEqual(d["draft_nodes"][ident]["description"],"Retain details")
        self.assertEqual(d["node_details"][ident]["documents"],["research/experiments/run.md"])
        self.assert_files(before)
        with self.assertRaises(ResearchError):
            command(self.root,"restore",checkpoint=old,approval_digest=plan["approval_digest"],confirmed=True)
        # A corrupt current registry can be explicitly restored; raw bytes are preserved.
        registry_path(self.root).write_bytes(b'{broken')
        doctor=command(self.root,"doctor")
        self.assertFalse(doctor["valid"]);self.assertIsNone(doctor["repair"])
        plan=command(self.root,"restore",checkpoint=old)
        out=command(self.root,"restore",checkpoint=old,approval_digest=plan["approval_digest"],confirmed=True)
        self.assertGreater(out["revision"],restored["revision"])
        self.assertIn(ident,self.state()[1]["draft_nodes"])
        self.assertTrue(any(x["id"]==out["backup"] and x["revision"] is None for x in command(self.root,"checkpoints")["checkpoints"]))
        self.assert_files(before)
    def test_reviewed_dangling_repair_after_actual_relation_edit(self):
        a=add_item(self.root,kind="Experiment",title="Experiment",module="experiment")
        b=add_item(self.root,kind="Idea",title="Idea",module="topic")
        add_relation(self.root,a["id"],b["id"],"tests")
        g,d=self.state()
        e=next(e for e in g["edges"] if e["type"]=="tests")
        d["wire_routes"]={e["id"]:{"scope":None,"points":[{"x":1,"y":2}]}}
        d["view"]={"hidden_edges":{e["id"]:True}}
        self.save(g,d)
        req=edge_request(self.root,e["id"],"unlink-relation",reason="Reviewed removal")
        pid=queue_proposal(self.root,req)["proposal_id"]
        approve_proposal(self.root,pid,confirmed=True)
        before=load(self.root);raw=registry_path(self.root).read_bytes()
        report=command(self.root,"doctor")
        self.assertFalse(report["valid"])
        self.assertEqual(registry_path(self.root).read_bytes(),raw)
        plan=report["repair"]
        self.assertIsNotNone(plan)
        self.assertTrue(any(x["collection"]=="wire_routes" for x in plan["changes"]))
        # Another scientific edit invalidates the reviewed repair.
        add_item(self.root,kind="Idea",title="Concurrent addition",module="topic")
        before=load(self.root)
        with self.assertRaises(ResearchError):
            command(self.root,"repair",approval_digest=plan["approval_digest"],confirmed=True)
        self.assertEqual(registry_path(self.root).read_bytes(),raw)
        plan=command(self.root,"repair")
        out=command(self.root,"repair",approval_digest=plan["approval_digest"],confirmed=True)
        self.assertTrue(out["changed"]);self.assertTrue(command(self.root,"doctor")["valid"])
        self.assertNotIn(e["id"],self.state()[1]["wire_routes"])
        self.assertNotIn(e["id"],self.state()[1]["view"]["hidden_edges"])
        self.assert_files(before)
        with self.assertRaises(ResearchError):
            command(self.root,"restore",checkpoint=out["backup"])
    def test_dangling_parent_alias_profile_and_draft_edge(self):
        g,d=self.state()
        ident="draft:"+"2"*32;alias="ref:"+"3"*32;gone="item:REMOVED";link="draft-link:"+"4"*32
        d["draft_nodes"]={ident:{"type":"Experiment","title":"Keep me","description":"Original","status":"created"}}
        d["parents"]={ident:gone,gone:None}
        d["references"]={alias:{"target":gone,"parent":None}}
        d["draft_edges"]={link:{"from":ident,"to":gone,"type":"depends-on"}}
        d["layout"]={alias:{"x":1,"y":2}}
        d["node_details"]={gone:{"summary":"Retain in backup","fields":{},"documents":["research/experiments/run.md"]}}
        atomic_json(registry_path(self.root),d)
        before=load(self.root)
        report=command(self.root,"doctor")
        self.assertFalse(report["valid"]);self.assertIsNotNone(report["repair"])
        plan=report["repair"]
        out=command(self.root,"repair",approval_digest=plan["approval_digest"],confirmed=True)
        g,d=self.state()
        self.assertIsNone(d["parents"][ident])
        self.assertIn(ident,d["draft_nodes"]);self.assertNotIn(alias,d["references"])
        self.assertNotIn(link,d["draft_edges"]);self.assertNotIn(gone,d["node_details"])
        self.assertTrue(command(self.root,"doctor")["valid"])
        self.assert_files(before)
    def test_missing_document_warning_and_legacy_read(self):
        g,d=self.state()
        self.assertEqual(d["revision"],0)
        self.assertFalse(registry_path(self.root).exists())
        self.assertTrue(command(self.root,"doctor")["valid"])
        self.assertFalse(registry_path(self.root).exists())
        # Old hierarchy-v1 with no optional maps remains readable without mutation.
        atomic_json(registry_path(self.root),d);raw=registry_path(self.root).read_bytes()
        self.assertEqual(read(self.root,g),d);self.assertEqual(registry_path(self.root).read_bytes(),raw)
        ident="draft:"+"5"*32
        d["draft_nodes"]={ident:{"type":"Note","title":"Note","description":"","status":"created"}}
        d["node_details"]={ident:{"summary":"","fields":{},"documents":["research/absent.md"]}}
        self.save(g,d)
        report=command(self.root,"doctor")
        self.assertTrue(report["valid"]);self.assertEqual(report["documents"]["research/absent.md"],"missing")
        self.assertFalse((self.root/"research/absent.md").exists())
    def test_backup_failure_prevents_mutation_and_foreign_restore(self):
        g,d=self.state()
        self.save(g,d)
        g,d=self.state();raw=registry_path(self.root).read_bytes()
        with patch("workspace_recovery.checkpoint_locked",side_effect=OSError("disk full")):
            with self.assertRaises(OSError):self.save(g,d)
        self.assertEqual(registry_path(self.root).read_bytes(),raw)
        old=command(self.root,"checkpoints")["checkpoints"][0]["id"]
        foreign=copy.deepcopy(d);foreign["project_id"]="other"
        atomic_json(registry_path(self.root),foreign)
        with self.assertRaises(ResearchError):command(self.root,"restore",checkpoint=old)
        self.assertEqual(json.loads(registry_path(self.root).read_text(encoding="utf-8"))["project_id"],"other")
    def test_redirected_metadata_rejected(self):
        g,d=self.state()
        # Windows runners may lack symlink privilege; use hard link where available.
        p=registry_path(self.root);p.parent.mkdir(parents=True,exist_ok=True)
        try:
            p.hardlink_to(self.note)
        except OSError:
            self.skipTest("filesystem does not support hard links")
        with self.assertRaises(ResearchError):self.save(g,d)
        self.assertEqual(self.note.read_bytes(),b"# Original experiment\n")
    def test_cycles_are_not_silently_repaired(self):
        g,d=self.state();a="group:"+"a"*32;b="group:"+"b"*32
        d["containers"]={a:"A",b:"B"};d["parents"]={a:b,b:a}
        atomic_json(registry_path(self.root),d);raw=registry_path(self.root).read_bytes()
        report=command(self.root,"doctor")
        self.assertFalse(report["valid"]);self.assertIsNone(report["repair"])
        self.assertEqual(registry_path(self.root).read_bytes(),raw)

if __name__=="__main__":unittest.main()
