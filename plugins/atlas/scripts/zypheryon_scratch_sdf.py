#!/usr/bin/env python3
"""Build a disposable, scoped SDF project from a client repo: repo to scratch, never scratch to repo.

Usage:
  zypheryon_scratch_sdf.py build  <repo> <solution> [--out DIR] [--authid ID] [--prod]
  zypheryon_scratch_sdf.py verify <scratch-dir>

build copies only the files and objects on the solution's deploy list (the deploy-objects block in the
solution README; derived from the code when the README is missing) into a new project outside the repo.
README files are never copied, so a scratch deploy never puts a README in NetSuite. With --prod the repo must
be on its default branch, clean and level with origin, and the README deploy list is required.
verify compares a scratch project with the repo it was built from. The script never runs SuiteCloud and
never writes inside the repo. Exit 0 ok, 1 findings, 2 refused."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from zypheryon_readme_scan import find_project, solutions_dir, parse_objects, parse_deploy_block, scan_solution, git, README  # noqa: E402
from atlas_config import atlas_home  # noqa: E402

MARKER = ".atlas-scratch"
REF_ID = re.compile(r"\[scriptid=([a-z0-9_]+)(?:\.[A-Za-z0-9_.]+)?\]")
REF_FILE = re.compile(r"\[(/SuiteScripts/[^\]]+)\]")
DEPLOY_XML = """<deploy>
    <files>
        <path>~/FileCabinet/*</path>
    </files>
    <objects>
        <path>~/Objects/*</path>
    </objects>
</deploy>
"""
DEFAULT_CONFIG = 'module.exports = {\n\tdefaultProjectFolder: "src",\n\tcommands: {}\n};\n'


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "solution"


def default_branch(repo):
    b = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").replace("origin/", "")
    if b:
        return b
    for c in ("main", "master"):
        if git(repo, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/" + c):
            return c
    return "main"


def refuse(msg):
    print(json.dumps({"ok": False, "refused": msg}, indent=2))
    sys.exit(2)


def provenance(repo):
    return {"head": git(repo, "rev-parse", "HEAD"), "branch": git(repo, "rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": bool(git(repo, "status", "--porcelain"))}


def build(repo, solution, out, authid, prod):
    repo = os.path.abspath(repo)
    if not os.path.isdir(os.path.join(repo, ".git")):
        refuse("not a git clone: " + repo)
    project = find_project(repo)
    if not project:
        refuse("no SDF project (manifest.xml with FileCabinet) found under " + repo)
    folder = os.path.join(solutions_dir(project), solution)
    if not os.path.isdir(folder):
        refuse("solution folder not found: " + solution)
    prov = provenance(repo)
    if prod:
        db = default_branch(repo)
        if prov["branch"] != db:
            refuse("production builds come from %s; this clone is on %s" % (db, prov["branch"]))
        if prov["dirty"]:
            refuse("production builds need a clean working tree")
        remote = git(repo, "rev-parse", "origin/" + db)
        if remote and remote != prov["head"]:
            refuse("local %s is not level with origin/%s; fetch and pull first" % (db, db))
    warnings = []
    readme = os.path.join(folder, README)
    blk = parse_deploy_block(open(readme, encoding="utf-8").read()) if os.path.isfile(readme) else None
    if blk and (blk["files"] or blk["objects"]):
        source, lst = "README deploy-objects block", blk
        scan = scan_solution(repo, solution)
        miss_f = sorted(set(scan["deploy_list"]["files"]) - set(blk["files"]))
        miss_o = sorted(set(scan["deploy_list"]["objects"]) - set(blk["objects"]))
        if miss_f or miss_o:
            warnings.append("README deploy list is incomplete (code has: %s). Update the README." % ", ".join(miss_f + miss_o))
    else:
        if prod:
            refuse("production builds need a README with a deploy-objects block; run /atlas:readme")
        scan = scan_solution(repo, solution)
        source, lst = "derived from the code (README missing or has no deploy list)", scan["deploy_list"]
        warnings.append("no README deploy list; used the list derived from the code. Write the README before the PR.")
    cabinet = os.path.join(project, "FileCabinet")
    objs = parse_objects(project)
    nested = objs.pop("__nested__")
    files = sorted(set(lst["files"]))
    object_files, object_ids = {}, set()
    for oid in lst["objects"]:
        top = oid if oid in objs else nested.get(oid)
        if not top:
            refuse("deploy list names an object that is not in src/Objects: " + oid)
        object_files[top] = objs[top]["file"]
        object_ids.add(oid)
    for f in files:
        if os.path.basename(f).lower().endswith(".md"):
            refuse("deploy list contains a markdown file (%s); READMEs never deploy" % f)
        if not os.path.isfile(os.path.join(cabinet, f)):
            refuse("deploy list names a file that is not in src/FileCabinet: " + f)
    out = os.path.abspath(out or os.path.join(atlas_home(), "scratch", "%s-%s" % (os.path.basename(repo), slug(solution))))
    if os.path.commonpath([out, repo]) == repo:
        refuse("the scratch project must live outside the repo: " + out)
    if os.path.exists(out):
        if not os.path.isfile(os.path.join(out, MARKER)):
            refuse("%s exists and is not a scratch project; choose another --out or remove it" % out)
        shutil.rmtree(out)
    src = os.path.join(out, "src")
    os.makedirs(src)
    open(os.path.join(out, MARKER), "w").write("built by zypheryon_scratch_sdf.py; safe to delete\n")
    hashes = {}
    for f in files:
        dst = os.path.join(src, "FileCabinet", f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(cabinet, f), dst)
        hashes["FileCabinet/" + f] = sha(dst)
    os.makedirs(os.path.join(src, "Objects"))
    prereq_ids, prereq_files = set(), set()
    for top, fn in sorted(object_files.items()):
        dst = os.path.join(src, "Objects", fn)
        shutil.copy2(os.path.join(project, "Objects", fn), dst)
        hashes["Objects/" + fn] = sha(dst)
        text = open(dst, encoding="utf-8", errors="replace").read()
        prereq_ids |= set(REF_ID.findall(text))
        prereq_files |= {p for p in REF_FILE.findall(text) if p.lstrip("/") not in files}
    prereq_ids = {i for i in prereq_ids if i not in object_ids and i not in object_files and nested.get(i) not in object_files}
    manifest_src = os.path.join(project, "manifest.xml")
    manifest = open(manifest_src, encoding="utf-8").read() if os.path.isfile(manifest_src) else "<manifest projecttype=\"ACCOUNTCUSTOMIZATION\"><projectname>x</projectname><frameworkversion>1.0</frameworkversion></manifest>"
    name = ("scratch-%s-%s" % (os.path.basename(repo), slug(solution)))[:40]
    manifest = re.sub(r"<projectname>.*?</projectname>", "<projectname>%s</projectname>" % name, manifest)
    open(os.path.join(src, "manifest.xml"), "w", encoding="utf-8").write(manifest)
    open(os.path.join(src, "deploy.xml"), "w", encoding="utf-8").write(DEPLOY_XML)
    cfg = os.path.join(os.path.dirname(project), "suitecloud.config.js")
    open(os.path.join(out, "suitecloud.config.js"), "w").write(open(cfg).read() if os.path.isfile(cfg) else DEFAULT_CONFIG)
    if authid:
        json.dump({"defaultAuthId": authid}, open(os.path.join(out, "project.json"), "w"))
    prereqs = sorted(prereq_ids) + sorted(p.lstrip("/") for p in prereq_files) + ["shared solution: " + d for d in scan["other_solution_dependencies"]]
    info = {"built": time.strftime("%Y-%m-%dT%H:%M:%S"), "repo": repo, "project": os.path.relpath(project, repo), "solution": solution,
            "source": source, "prod": prod, **prov, "hashes": hashes, "prerequisites": prereqs}
    json.dump(info, open(os.path.join(out, "SCRATCH.json"), "w"), indent=2)
    res = {"ok": True, "scratch": out, "solution": solution, "deploy_list_source": source, "files": files, "objects": sorted(object_ids),
           "prerequisites_must_exist_in_target_account": prereqs, "warnings": warnings, "repo_head": prov["head"], "branch": prov["branch"],
           "repo_dirty": prov["dirty"], "never_copied": [README],
           "next": ["cd \"%s\"" % out, "suitecloud project:validate --authid SANDBOX_AUTHID",
                    "suitecloud project:deploy --authid SANDBOX_AUTHID"]}
    if prov["dirty"] and not prod:
        res["warnings"].append("the repo has uncommitted changes; the scratch project holds what is on disk now. Commit before a PR.")
    print(json.dumps(res, indent=2))
    return 0


def verify(scratch):
    scratch = os.path.abspath(scratch)
    try:
        info = json.load(open(os.path.join(scratch, "SCRATCH.json")))
    except (OSError, ValueError):
        refuse("not a scratch project built by this script: " + scratch)
    repo, problems = info["repo"], []
    project = os.path.join(repo, info["project"])
    for rel, h in info["hashes"].items():
        mine, theirs = os.path.join(scratch, "src", rel), os.path.join(project, rel)
        if not os.path.isfile(mine):
            problems.append("missing in scratch: " + rel)
        elif sha(mine) != h:
            problems.append("scratch file changed after build: " + rel)
        if not os.path.isfile(theirs):
            problems.append("no longer in repo: " + rel)
        elif sha(theirs) != h:
            problems.append("repo file differs from scratch: " + rel)
    for root, _, fs in os.walk(os.path.join(scratch, "src")):
        for f in fs:
            rel = os.path.relpath(os.path.join(root, f), os.path.join(scratch, "src"))
            if f.lower().endswith(".md"):
                problems.append("markdown file in scratch project: " + rel)
            elif rel not in info["hashes"] and rel not in ("manifest.xml", "deploy.xml"):
                problems.append("unexpected file in scratch project: " + rel)
    head = git(repo, "rev-parse", "HEAD")
    note = [] if head == info["head"] else ["repo HEAD moved since the build (%s to %s)" % (info["head"][:8], head[:8])]
    print(json.dumps({"ok": not problems, "problems": problems, "notes": note, "built_from": info["head"], "prod": info["prod"]}, indent=2))
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "verify"])
    ap.add_argument("target")
    ap.add_argument("solution", nargs="?")
    ap.add_argument("--out")
    ap.add_argument("--authid")
    ap.add_argument("--prod", action="store_true")
    a = ap.parse_args()
    if a.cmd == "verify":
        sys.exit(verify(a.target))
    if not a.solution:
        ap.error("build needs a solution name")
    sys.exit(build(a.target, a.solution, a.out, a.authid, a.prod))


if __name__ == "__main__":
    main()
