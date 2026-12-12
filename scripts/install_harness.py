#!/usr/bin/env python3
"""Opt-in installation of both Research Navigator skills; no project-state writes."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import sys
import tempfile

NAMES = ("research-navigator", "ask-research-navigator")
MANIFEST = ".research-navigator-install.json"

def skill_root(provider, scope, project=None, home=None):
    if provider not in ("shared", "codex", "deepseek") or scope not in ("project","user"):
        raise ValueError("unknown provider/scope")
    if scope == "project":
        if project is None or not Path(project).is_dir():
            raise ValueError("explicit existing project root required")
        root = Path(project).resolve()
        # DSH finds nearest git root; refuse a nested cwd rather than silently writing there.
        if provider in ("shared","deepseek") and not (root/".git").exists():
            if any((p/".git").exists() for p in root.parents):
                raise ValueError("select the Git project root, not a nested directory")
        return root / (".dsh" if provider == "deepseek" else ".agents") / "skills"
    home = Path(home or Path.home()).resolve()
    if provider == "deepseek":
        return Path(os.environ.get("DSH_HOME", str(home/".dsh"))).expanduser().resolve()/"skills"
    if provider == "codex":
        return Path(os.environ.get("CODEX_HOME", str(home/".codex"))).expanduser().resolve()/"skills"
    return Path(os.environ.get("DSH_AGENTS_HOME", str(home/".agents"))).expanduser().resolve()/"skills"

def _regular_files(root):
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("symlinks not supported: "+str(p))
        if p.is_file():
            yield p
        elif not p.is_dir():
            raise ValueError("non-regular file not supported: "+str(p))

def _bundle_files(source, name):
    if name == NAMES[0]:
        includes = ["SKILL.md","README.md","LICENSE","references","scripts","templates","vendor"]
        root = source
        if (source/"VERSION").is_file():includes.append("VERSION")
    else:
        includes = ["SKILL.md","references"]
        root = source / name
    files = {}
    for item in includes:
        entry = root / item
        if entry.is_symlink():
            raise ValueError("symlink source: "+str(entry))
        if not entry.exists():
            raise ValueError("incomplete source: "+str(entry))
        for p in ([entry] if entry.is_file() else _regular_files(entry)):
            if "__pycache__" in p.parts or p.suffix in (".pyc",".pyo"):
                continue
            files[p.relative_to(root).as_posix()] = p
    return files

def _hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def _generated_cache(rel, tracked):
    """Recognize only conventional interpreter caches for manifest-owned .py files."""
    if rel.parent.name != "__pycache__":
        return False
    match=re.fullmatch(r"(.+)\.(?:cpython|pypy)-[0-9]+[a-z]*(?:\.opt-[12])?\.pyc",rel.name)
    if not match:
        return False
    return (rel.parent.parent/(match.group(1)+".py")).as_posix() in tracked

def _owned(dest, name):
    if dest.is_symlink() or not dest.is_dir():
        return False
    try:
        manifest = dest / MANIFEST
        if manifest.is_symlink():
            return False
        obj = json.loads(manifest.read_text(encoding="utf-8"))
        if obj.get("format") != 1 or obj.get("skill") != name:
            return False
        tracked=obj.get("files")
        if not isinstance(tracked,dict) or not tracked:
            return False
        actual={}
        cache_dirs=set()
        for p in _regular_files(dest):
            if p == manifest:
                continue
            rel=p.relative_to(dest)
            key=rel.as_posix()
            if key not in tracked and _generated_cache(rel,tracked):
                cache_dirs.add(str(rel.parent))
                continue
            actual[key]=_hash(p)
        # Unknown cache contents and arbitrary extra directories still block removal.
        expected_dirs={str(parent) for key in actual for parent in Path(key).parents if str(parent)!="."}
        actual_dirs={str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_dir()}
        return actual == tracked and actual_dirs == expected_dirs | cache_dirs
    except (OSError, ValueError, TypeError, AttributeError):
        return False

def _inspect(root):
    rows=[]
    for name in NAMES:
        dest=root/name
        exists=dest.exists() or dest.is_symlink()
        owned=_owned(dest,name) if exists else False
        row={"skill":name,"path":str(dest),"exists":exists,
             "owned_unmodified":owned,
             "skill_file_present":not dest.is_symlink() and (dest/"SKILL.md").is_file()}
        if owned:
            try:
                manifest=json.loads((dest/MANIFEST).read_text(encoding="utf-8"))
                row["bundle_sha256"]=_fingerprint(manifest["files"])
                row["version"]=(dest/"VERSION").read_text(encoding="utf-8").strip() if "VERSION" in manifest["files"] else None
            except (OSError,ValueError,KeyError,TypeError):
                row["owned_unmodified"]=False
        rows.append(row)
    return rows

def _manifest_files(dest):
    return json.loads((dest/MANIFEST).read_text(encoding="utf-8"))["files"]

def _bundle_hashes(files):
    return {rel:_hash(p) for rel,p in files.items()}

def _fingerprint(hashes):
    return hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def _stage_bundle(dest,name,files,hashes):
    dest.mkdir()
    for rel,p in files.items():
        out=dest/rel
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,out)
    if _bundle_hashes({rel:dest/rel for rel in files})!=hashes:
        raise ValueError("source changed during staging; retry after inspection")
    manifest={"format":1,"skill":name,"files":hashes,"bundle_sha256":_fingerprint(hashes)}
    (dest/MANIFEST).write_text(json.dumps(manifest,indent=2,sort_keys=True),encoding="utf-8")
    if not _owned(dest,name):
        raise ValueError("staged skill failed integrity check")

def _upgrade_locked(root,bundles,new_hashes,old_hashes):
    # Retain both previous bundles in one private backup. No project files are
    # touched. A failed swap restores the old directories when safe; otherwise
    # keep ALL copies and report their paths instead of overwriting user edits.
    backup=Path(tempfile.mkdtemp(prefix=".rn-upgrade-backup-",dir=root.parent))
    stage=Path(tempfile.mkdtemp(prefix=".rn-upgrade-stage-",dir=root.parent))
    moved=[];published=[]
    try:
        for name in NAMES:
            _stage_bundle(stage/name,name,bundles[name],new_hashes[name])
        for name in NAMES:
            dest=root/name
            if not _owned(dest,name) or _manifest_files(dest)!=old_hashes[name]:
                raise ValueError("installed skill changed during upgrade")
            dest.rename(backup/name);moved.append(name)
        for name in NAMES:
            if not _owned(backup/name,name) or _manifest_files(backup/name)!=old_hashes[name]:
                raise ValueError("backup integrity check failed")
        for name in NAMES:
            dest=root/name
            if dest.exists() or dest.is_symlink():
                raise ValueError("destination appeared during upgrade")
            (stage/name).rename(dest);published.append(name)
        if not all(_owned(root/n,n) and _manifest_files(root/n)==new_hashes[n] for n in NAMES):
            raise ValueError("published bundle failed integrity check")
    except Exception as exc:
        for name in reversed(published):
            dest=root/name
            try:
                if _owned(dest,name) and _manifest_files(dest)==new_hashes[name]:
                    dest.rename(stage/name)
            except (OSError,ValueError,KeyError):
                pass
        for name in reversed(moved):
            dest=root/name
            try:
                if not dest.exists() and not dest.is_symlink():
                    (backup/name).rename(dest)
            except OSError:
                pass
        restored=all(_owned(root/n,n) and _manifest_files(root/n)==old_hashes[n] for n in NAMES)
        if restored:
            shutil.rmtree(stage)
            if not any(backup.iterdir()):backup.rmdir()
            raise ValueError("upgrade failed; previous installation restored: "+str(exc)) from exc
        raise ValueError("upgrade interrupted; preserve and inspect backup "+str(backup)+" and stage "+str(stage)+": "+str(exc)) from exc
    stage.rmdir()
    return str(backup)

def operate(root, action, apply=False, source=None):
    root=Path(root).expanduser().absolute()
    source=Path(source or Path(__file__).resolve().parents[1]).resolve()
    if action not in ("install","uninstall","doctor","upgrade"):
        raise ValueError("unknown action")
    rows=_inspect(root)
    result={"action":action,"root":str(root),"applied":False,"skills":rows,
            "runtime_verified":False}
    if action=="doctor":
        return result
    if action=="install":
        if any(r["exists"] for r in rows):
            raise ValueError("installation conflict; refusing to overwrite existing skills")
        bundles={n:_bundle_files(source,n) for n in NAMES}
    elif action=="upgrade":
        if not all(r["owned_unmodified"] for r in rows):
            raise ValueError("upgrade requires both manifest-owned, unmodified bundles; back up manual/local edits separately")
        bundles={n:_bundle_files(source,n) for n in NAMES}
        old_hashes={n:_manifest_files(root/n) for n in NAMES}
        new_hashes={n:_bundle_hashes(bundles[n]) for n in NAMES}
        result["changes"]={n:{"before":_fingerprint(old_hashes[n]),"after":_fingerprint(new_hashes[n]),"added":sorted(set(new_hashes[n])-set(old_hashes[n])),"removed":sorted(set(old_hashes[n])-set(new_hashes[n])),"modified":sorted(k for k in set(old_hashes[n]) & set(new_hashes[n]) if old_hashes[n][k]!=new_hashes[n][k])} for n in NAMES}
        result["up_to_date"]=old_hashes==new_hashes
        result["target_version"]=(source/"VERSION").read_text(encoding="utf-8").strip() if (source/"VERSION").is_file() else None
    else:
        if not all(r["owned_unmodified"] for r in rows):
            raise ValueError("refusing to delete missing, modified, or unowned skills")
    for row in rows:
        dest=Path(row["path"]).resolve()
        if dest==source or dest in source.parents or source in dest.parents:
            raise ValueError("target overlaps source repository")
    if not apply or (action=="upgrade" and result["up_to_date"]):
        return result
    root.mkdir(parents=True,exist_ok=True)
    lock=root/".research-navigator-install.lock"
    lock.mkdir()  # exclusive among installer processes; stale lock needs manual review
    try:
        if _inspect(root)!=rows:
            raise ValueError("installation changed during preview; retry after inspection")
        if action=="upgrade":
            if any(_manifest_files(root/n)!=old_hashes[n] for n in NAMES):
                raise ValueError("installed bundle changed during preview")
            result["backup"]=_upgrade_locked(root,bundles,new_hashes,old_hashes)
        elif action=="install":
            with tempfile.TemporaryDirectory(prefix=".rn-stage-",dir=root) as tmp:
                stage=Path(tmp)
                for name,files in bundles.items():
                    _stage_bundle(stage/name,name,files,_bundle_hashes(files))
                published=[]
                try:
                    for name in NAMES:
                        dest=root/name
                        if dest.exists() or dest.is_symlink():
                            raise ValueError("destination appeared during install")
                        (stage/name).rename(dest)
                        published.append(name)
                except Exception:
                    for name in reversed(published):
                        dest=root/name
                        if _owned(dest,name):
                            dest.rename(stage/name)
                    raise
        else:
            # Rename only verified bundles into a private staging directory.
            # If either move fails, restore earlier moves; never delete user edits.
            stage=Path(tempfile.mkdtemp(prefix=".rn-remove-",dir=root))
            moved=[]
            try:
                for name in NAMES:
                    dest=root/name
                    if not _owned(dest,name):
                        raise ValueError("skill changed during uninstall")
                    dest.rename(stage/name)
                    moved.append(name)
                if not all(_owned(stage/n,n) for n in moved):
                    raise ValueError("staged skill changed during uninstall")
            except Exception:
                for name in reversed(moved):
                    dest=root/name
                    if not dest.exists() and not dest.is_symlink():
                        try:
                            (stage/name).rename(dest)
                        except OSError:
                            pass
                if any(stage.iterdir()):
                    raise ValueError("uninstall interrupted; recover staged files at "+str(stage))
                stage.rmdir()
                raise
            shutil.rmtree(stage)
        result.update(applied=True,skills=_inspect(root))
        return result
    finally:
        lock.rmdir()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("install","uninstall","doctor","upgrade"))
    p.add_argument("--provider",choices=("shared","codex","deepseek"),default="shared")
    p.add_argument("--scope",choices=("project","user"),default="project")
    p.add_argument("--project",type=Path)
    p.add_argument("--skills-dir",type=Path,help="Explicit custom skill root; caller verifies runtime configuration")
    p.add_argument("--apply",action="store_true",help="Actually install/upgrade/remove owned skill bundles")
    a=p.parse_args()
    try:
        root=a.skills_dir or skill_root(a.provider,a.scope,a.project)
        print(json.dumps(operate(root,a.action,a.apply),ensure_ascii=False,indent=2))
        return 0
    except (OSError,ValueError) as exc:
        print("Skill install error: "+str(exc),file=sys.stderr)
        return 2

if __name__=="__main__":
    sys.exit(main())
