#!/usr/bin/env python3
"""Installed-bundle UAT using actual release checkouts; NOT native client activation."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from install_harness import operate,skill_root,NAMES
from rn_core import load

def call(*args):
    r=subprocess.run([sys.executable,*map(str,args)],check=True,capture_output=True,text=True,encoding="utf-8")
    return r.stdout

def journey(source,legacy,version,provider):
    with tempfile.TemporaryDirectory(prefix="rn-v092-installed-") as td:
        project=Path(td)/"project";project.mkdir()
        root=skill_root(provider,"project",project)
        call(legacy/"scripts/install_harness.py","install","--provider",provider,"--scope","project","--project",project,"--apply")
        scripts=root/NAMES[0]/"scripts"
        call(scripts/"update_project.py","init",project,"--name","SYNTHETIC upgrade "+version)
        if version=="v0.9.0":
            plan=json.loads(call(scripts/"workspace_blueprint.py",project,"preview","--mode","starter"))
            call(scripts/"workspace_blueprint.py",project,"apply","--mode","starter","--approval-digest",plan["approval_digest"],"--confirm")
        file=project/"research/experiments/original.md";file.parent.mkdir(parents=True)
        file.write_bytes(b"# Retained experimental record\n")
        before=load(project)
        metadata=project/"research/workspace/hierarchy.json"
        old=metadata.read_bytes() if metadata.exists() else None
        state_files={p.relative_to(project):p.read_bytes() for p in (project/"research/state").glob("*.json")}
        plan=operate(root,"upgrade",source=source)
        assert not plan["applied"] and not plan["up_to_date"]
        result=operate(root,"upgrade",True,source=source)
        assert result["applied"] and Path(result["backup"]).is_dir()
        assert all(x["owned_unmodified"] for x in operate(root,"doctor")["skills"])
        report=json.loads(call(scripts/"workspace_hierarchy.py",project,"doctor"))
        assert report["valid"],report
        assert (metadata.read_bytes() if metadata.exists() else None)==old
        call(scripts/"workspace_blueprint.py",project,"open")
        assert (project/"research/canvas/hierarchy.html").is_file()
        assert (metadata.read_bytes() if metadata.exists() else None)==old
        if old:
            d=json.loads(call(scripts/"workspace_hierarchy.py",project,"show"))
            assert len(d["draft_nodes"])==9
        assert load(project)==before
        assert file.read_bytes()==b"# Retained experimental record\n"
        assert all((project/p).read_bytes()==raw for p,raw in state_files.items())
        assert all(x["owned_unmodified"] for x in operate(root,"doctor")["skills"])
        print(json.dumps({"release":version,"provider":provider,"installed_bundle_uat":"PASS","native_client_verified":False}))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--legacy-v07",type=Path,required=True);p.add_argument("--legacy-v09",type=Path,required=True)
    a=p.parse_args();source=Path(__file__).resolve().parents[1]
    for legacy,version in ((a.legacy_v07.resolve(),"v0.7.0"),(a.legacy_v09.resolve(),"v0.9.0")):
        for provider in ("shared","codex","deepseek"):
            journey(source,legacy,version,provider)
