import sys
import os
import subprocess
import shutil
from unittest.mock import patch
from pathlib import Path
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from install_harness import operate, NAMES, skill_root, MANIFEST

class InstallTests(unittest.TestCase):
    def test_preview_install_conflict_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)/"workspace"
            project.mkdir()
            root=skill_root("deepseek","project",project)
            self.assertFalse(operate(root,"install")["applied"])
            self.assertFalse(root.exists())
            self.assertTrue(operate(root,"install",True)["applied"])
            self.assertTrue(all(x["owned_unmodified"] for x in operate(root,"doctor")["skills"]))
            with self.assertRaises(ValueError): operate(root,"install",True)
            self.assertFalse(operate(root,"uninstall")["applied"])
            self.assertTrue(operate(root,"uninstall",True)["applied"])
            self.assertTrue(all(not (root/n).exists() for n in NAMES))
    def test_installed_cli_generates_only_owned_caches(self):
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)/"project"
            project.mkdir()
            root=skill_root("deepseek","project",project)
            operate(root,"install",True)
            cli=root/NAMES[0]/"scripts"/"update_project.py"
            env=dict(os.environ)
            env.pop("PYTHONDONTWRITEBYTECODE",None)
            env.pop("PYTHONPYCACHEPREFIX",None)
            subprocess.run([sys.executable,str(cli),"init",str(project),"--name","SYNTHETIC installed CLI"],env=env,check=True,capture_output=True)
            cache=root/NAMES[0]/"scripts"/"__pycache__"
            self.assertTrue(list(cache.glob("*.pyc")))
            self.assertTrue(all(x["owned_unmodified"] for x in operate(root,"doctor")["skills"]))
            marker=cache/"user-notes.txt"
            marker.write_text("preserve",encoding="utf-8")
            with self.assertRaises(ValueError): operate(root,"uninstall",True)
            self.assertEqual(marker.read_text(encoding="utf-8"),"preserve")
            marker.unlink()
            before=(project/"research"/"state"/"project.json").read_bytes()
            self.assertTrue(operate(root,"uninstall",True)["applied"])
            self.assertEqual((project/"research"/"state"/"project.json").read_bytes(),before)
    def test_modified_bundle_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"skills"
            operate(root,"install",True)
            marker=root/NAMES[0]/"user-note.txt"
            marker.write_text("local data",encoding="utf-8")
            with self.assertRaises(ValueError): operate(root,"uninstall",True)
            self.assertEqual(marker.read_text(encoding="utf-8"),"local data")
    def test_project_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            self.assertEqual(skill_root("shared","project",p),p.resolve()/".agents"/"skills")
            self.assertEqual(skill_root("deepseek","project",p),p.resolve()/".dsh"/"skills")
            (p/".git").mkdir()
            sub=p/"nested"
            sub.mkdir()
            with self.assertRaises(ValueError): skill_root("deepseek","project",sub)

    def test_upgrade_preview_backup_noop_and_modified_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);root=td/"skills"
            source=Path(__file__).resolve().parents[1]
            # Build a historical-shaped manifest from a disposable source copy.
            old=td/"old-source";old.mkdir()
            for name in ("SKILL.md","README.md","LICENSE","references","scripts","templates","vendor","ask-research-navigator"):
                p=source/name
                if p.is_dir():shutil.copytree(p,old/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
                else:shutil.copyfile(p,old/name)
            (old/"SKILL.md").write_text("Old owned skill",encoding="utf-8")
            operate(root,"install",True,source=old)
            before=(root/NAMES[0]/"SKILL.md").read_bytes()
            marker=td/"research-artifact.bin";marker.write_bytes(b"preserve")
            plan=operate(root,"upgrade",source=source)
            self.assertFalse(plan["applied"]);self.assertFalse(plan["up_to_date"])
            self.assertIn("SKILL.md",plan["changes"][NAMES[0]]["modified"])
            self.assertEqual((root/NAMES[0]/"SKILL.md").read_bytes(),before)
            result=operate(root,"upgrade",True,source=source)
            self.assertTrue(result["applied"])
            backup=Path(result["backup"])
            self.assertEqual((backup/NAMES[0]/"SKILL.md").read_bytes(),before)
            self.assertTrue((backup/NAMES[1]/MANIFEST).is_file())
            self.assertTrue(all(x["owned_unmodified"] for x in result["skills"]))
            self.assertTrue(operate(root,"upgrade",True,source=source)["up_to_date"])
            self.assertEqual(marker.read_bytes(),b"preserve")
            local=root/NAMES[1]/"local.txt";local.write_text("user edit",encoding="utf-8")
            with self.assertRaises(ValueError):operate(root,"upgrade",True,source=source)
            self.assertEqual(local.read_text(encoding="utf-8"),"user edit")

    def test_upgrade_rolls_back_after_second_publish_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp);root=td/"skills";source=Path(__file__).resolve().parents[1]
            old=td/"old-source";old.mkdir()
            for name in ("SKILL.md","README.md","LICENSE","references","scripts","templates","vendor","ask-research-navigator"):
                p=source/name
                if p.is_dir():shutil.copytree(p,old/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
                else:shutil.copyfile(p,old/name)
            (old/"SKILL.md").write_text("Previous version",encoding="utf-8")
            operate(root,"install",True,source=old)
            prior={n:(root/n/MANIFEST).read_bytes() for n in NAMES}
            original=Path.rename
            def fail_second(src,dest):
                if src.parent.name.startswith(".rn-upgrade-stage-") and src.name==NAMES[1] and Path(dest)==root/NAMES[1]:
                    raise OSError("synthetic second publish failure")
                return original(src,dest)
            with patch.object(Path,"rename",fail_second):
                with self.assertRaisesRegex(ValueError,"previous installation restored"):
                    operate(root,"upgrade",True,source=source)
            self.assertTrue(all((root/n/MANIFEST).read_bytes()==prior[n] for n in NAMES))
            self.assertTrue(all(x["owned_unmodified"] for x in operate(root,"doctor")["skills"]))
            self.assertFalse((root/".research-navigator-install.lock").exists())
