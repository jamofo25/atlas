#!/usr/bin/env python3
"""Solution README helper for Zypheryon client SDF repos. Reads the repo so the model does not have to.

Usage:
  zypheryon_readme_scan.py list  <repo>                 solutions and their README status (JSON)
  zypheryon_readme_scan.py scan  <repo> <solution>      facts for one solution (JSON)
  zypheryon_readme_scan.py check <readme> [--repo R]    structure, voice and secret check of a README (JSON)

Standard library only. Never writes. Exit 1 from check when any error is found."""
import json, os, re, subprocess, sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lint_voice import RULES, scan_secrets  # noqa: E402

SOLUTIONS_ROOT = ("SuiteScripts", "Zypheryon")
README = "README.md"
SECTIONS = ["What it does and why", "How it works", "Scripts and deployments", "Data objects",
            "Dependencies", "Client quirks and preferences", "Known limits and history", "Deploy objects"]
FIELDS = ["Client", "Status", "Owner", "Backup", "Last updated", "Tickets"]
ID_RE = re.compile(r"\b(cust(?:body|col|record|entity|item|field|list|om)[a-z]*_[a-z0-9_]+|customscript_[a-z0-9_]+|customdeploy_[a-z0-9_]+|customsearch_[a-z0-9_]+)\b")
PARAM_RE = re.compile(r"\bcustscript_[a-z0-9_]+\b")
ZY_RE = re.compile(r"ZY[-.\s]?(\d{4})", re.I)
IGNORE_DIRS = {"node_modules", ".git"}


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def find_project(repo):
    """Return the src directory that holds manifest.xml (one SDF project per client repo)."""
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        if "manifest.xml" in files and os.path.isdir(os.path.join(root, "FileCabinet")):
            return root
        if root[len(repo):].count(os.sep) >= 3:
            dirs[:] = []
    return None


def solutions_dir(project):
    return os.path.join(project, "FileCabinet", *SOLUTIONS_ROOT)


def js_files(folder):
    out = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        out += [os.path.join(root, f) for f in sorted(files) if f.endswith(".js")]
    return sorted(out)


def parse_js(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    tag = lambda n: (re.search(r"@%s\s+(\S+)" % n, text) or [None, None])[1]
    blocks = re.findall(r"/\*\*(.*?)\*/", text, re.S)
    header = ""
    for b in blocks:
        if "@NScriptType" in b or "@NApiVersion" in b:
            continue
        header = "\n".join(re.sub(r"^\s*\* ?", "", ln) for ln in b.strip("\n").splitlines()).strip()
        break
    d = re.search(r"define\s*\(\s*\[(.*?)\]", text, re.S)
    deps = re.findall(r"['\"]([^'\"]+)['\"]", d.group(1)) if d else []
    return {"file": path, "api_version": tag("NApiVersion"), "script_type": tag("NScriptType"),
            "header": header[:1800], "has_purpose": bool(re.search(r"purpose", header, re.I)),
            "dependencies": deps, "ids": sorted(set(ID_RE.findall(text))), "params": sorted(set(PARAM_RE.findall(text))),
            "lines": text.count("\n") + 1}


def parse_objects(project):
    objs = {}
    nested = {}
    odir = os.path.join(project, "Objects")
    for f in sorted(os.listdir(odir)) if os.path.isdir(odir) else []:
        if not f.endswith(".xml"):
            continue
        try:
            root = ET.parse(os.path.join(odir, f)).getroot()
        except ET.ParseError:
            continue
        sid = root.get("scriptid") or f[:-4]
        t = lambda tag, el=root: ((el.find(tag).text or "").strip() if el.find(tag) is not None else "")
        for el in root.iter():
            if el is not root and el.get("scriptid") and not el.tag.startswith("scriptdeployment"):
                nested[el.get("scriptid")] = sid
        o = {"id": sid, "kind": root.tag, "file": f, "name": t("name") or t("label") or t("recordname"), "description": t("description"),
             "scriptfile": t("scriptfile").strip("[]"), "deployments": []}
        for dep in root.iter("scriptdeployment"):
            o["deployments"].append({"id": dep.get("scriptid"), "record": t("recordtype", dep), "status": t("status", dep),
                                     "deployed": t("isdeployed", dep), "loglevel": t("loglevel", dep)})
        objs[sid] = o
    objs["__nested__"] = nested
    return objs


def git_facts(repo, folder):
    rel = os.path.relpath(folder, repo)
    log = git(repo, "log", "--format=%an|%ad|%s", "--date=short", "--", rel).splitlines()
    rows = [l.split("|", 2) for l in log if l.count("|") >= 2]
    authors = []
    for a, _, _ in reversed(rows):
        if a not in authors:
            authors.append(a)
    tickets = sorted({"ZY-" + m for _, _, s in rows for m in ZY_RE.findall(s)})
    return {"commits": len(rows), "authors_oldest_first": authors, "first_author": authors[0] if authors else None,
            "first_date": rows[-1][1] if rows else None, "last_date": rows[0][1] if rows else None, "tickets": tickets}


def readme_status(repo, folder):
    p = os.path.join(folder, README)
    if not os.path.isfile(p):
        return "missing"
    rel = os.path.relpath(folder, repo)
    rd = git(repo, "log", "-1", "--format=%ct", "--", os.path.relpath(p, repo))
    other = git(repo, "log", "-1", "--format=%ct", "--", rel, ":(exclude)%s/%s" % (rel, README))
    if rd and other and int(other) > int(rd):
        return "stale"
    return "current"


def deploy_includes_cabinet(project):
    p = os.path.join(project, "deploy.xml")
    return bool(os.path.isfile(p) and re.search(r"~/FileCabinet/\*", open(p, encoding="utf-8", errors="replace").read()))


def list_solutions(repo):
    project = find_project(repo)
    if not project:
        return {"error": "no SDF project (manifest.xml with FileCabinet) found under " + repo}
    base = solutions_dir(project)
    out = {"project": project, "solutions": [], "loose_files": []}
    if not os.path.isdir(base):
        return {**out, "note": "no SuiteScripts/Zypheryon folder; scope by script folder"}
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if os.path.isfile(p):
            out["loose_files"].append(name)
        elif name not in IGNORE_DIRS:
            out["solutions"].append({"name": name, "scripts": len(js_files(p)), "readme": readme_status(repo, p)})
    return out


def scan_solution(repo, name):
    project = find_project(repo)
    if not project:
        return {"error": "no SDF project found"}
    folder = os.path.join(solutions_dir(project), name)
    if not os.path.isdir(folder):
        return {"error": "solution folder not found: " + name}
    cab = os.path.join(project, "FileCabinet")
    scripts = [parse_js(f) for f in js_files(folder)]
    objs = parse_objects(project)
    nested = objs.pop("__nested__")
    fpaths = {"/" + os.path.relpath(s["file"], cab) for s in scripts}
    script_objs = [o for o in objs.values() if o["scriptfile"] in fpaths]
    sids = {o["id"] for o in script_objs}
    referenced = sorted({i for s in scripts for i in s["ids"]})
    resolved = {i: (i if i in objs else nested.get(i)) for i in referenced}
    parents = sorted({p for i, p in resolved.items() if p and p not in sids and not i.startswith(("customscript", "customdeploy"))})
    data_objs = [objs[p] for p in parents]
    missing = [i for i in referenced if not resolved[i] and not i.startswith(("customscript", "customdeploy", "customsearch"))]
    deps = sorted({d for s in scripts for d in s["dependencies"] if d.startswith("SuiteScripts/") or d.startswith("./") or d.startswith("../")})
    other = sorted({d.split("/")[2] for d in deps if d.startswith("SuiteScripts/Zypheryon/") and len(d.split("/")) > 3 and d.split("/")[2] != name})
    for s in scripts:
        s["file"] = os.path.relpath(s["file"], cab)
    orphans = sorted(fp for fp in fpaths if not any(o["scriptfile"] == fp for o in script_objs))
    return {
        "solution": name, "folder": os.path.relpath(folder, repo), "readme": readme_status(repo, folder),
        "scripts": scripts,
        "script_objects": [{k: v for k, v in o.items() if k != "kind"} | {"kind": o["kind"]} for o in script_objs],
        "data_objects": [{"id": o["id"], "kind": o["kind"], "name": o["name"], "description": o["description"]} for o in data_objs],
        "referenced_ids_not_in_project": missing,
        "files_without_script_object": [p.lstrip("/") for p in orphans],
        "other_solution_dependencies": other, "shared_library_used": any("CommonFunctions" in d or "common" in d.lower() for d in deps),
        "git": git_facts(repo, folder),
        "deploy_list": {"files": sorted(p.lstrip("/") for p in fpaths),
                        "objects": sorted(sids | {o["id"] for o in data_objs})},
        "deploy_xml_includes_whole_cabinet": deploy_includes_cabinet(project),
        "thin_headers": [s["file"] for s in scripts if not s["has_purpose"]],
    }


def parse_deploy_block(text):
    m = re.search(r"```deploy-objects\n(.*?)```", text, re.S)
    if not m:
        return None
    out, cur = {"files": [], "objects": []}, None
    for ln in m.group(1).splitlines():
        s = ln.strip()
        if s in ("files:", "objects:"):
            cur = s[:-1]
        elif s.startswith("- ") and cur:
            out[cur].append(s[2:].strip())
    return out


def check_readme(path, repo=None):
    text = open(path, encoding="utf-8").read()
    errs, warns = [], []
    for sec in SECTIONS:
        if not re.search(r"^## %s\s*$" % re.escape(sec), text, re.M):
            errs.append("missing section: " + sec)
    for f in FIELDS:
        m = re.search(r"^\*\*%s:\*\*\s*(.*)$" % re.escape(f), text, re.M)
        if not m:
            errs.append("missing field: " + f)
        elif not m.group(1).strip() or re.search(r"\[.*\]", m.group(1)):
            errs.append("unfilled field: " + f)
    st = re.search(r"^\*\*Status:\*\*[ \t]*(.*)$", text, re.M)
    if st and st.group(1).strip() and not st.group(1).strip().startswith(("Confirmed by", "Inferred from code, unverified")):
        errs.append("Status must start with 'Confirmed by' or 'Inferred from code, unverified'")
    if re.search(r"\[[A-Z][^\]\n]{3,}\]", text.split("## Deploy objects")[0]):
        warns.append("possible unfilled placeholder in brackets")
    blk = parse_deploy_block(text)
    if blk is None:
        errs.append("missing deploy-objects block")
    else:
        if not blk["files"]:
            warns.append("deploy-objects lists no files")
        if repo:
            project = find_project(repo)
            for f in blk["files"]:
                if project and not os.path.isfile(os.path.join(project, "FileCabinet", f)):
                    errs.append("deploy-objects file not found: " + f)
            if project:
                objs = parse_objects(project)
                nested = objs.pop("__nested__", {})
                for o in blk["objects"]:
                    if o not in objs and o not in nested:
                        errs.append("deploy-objects object not found: " + o)
                base = os.path.basename(path)
                sol = os.path.basename(os.path.dirname(os.path.abspath(path))) if base == README else os.path.splitext(base)[0]
                if os.path.isdir(os.path.join(solutions_dir(project), sol)):
                    sc = scan_solution(repo, sol)
                    for f in sorted(set(sc["deploy_list"]["files"]) - set(blk["files"])):
                        errs.append("deploy-objects is missing file: " + f)
                    for o in sorted(set(sc["deploy_list"]["objects"]) - set(blk["objects"])):
                        errs.append("deploy-objects is missing object: " + o)
    for name, rx in RULES:
        if rx.search(text):
            errs.append("voice: " + name)
    if scan_secrets(text):
        errs.append("possible secret in text")
    if re.search(r"\b\d{6,8}(?:_SB\d)?\b", text) and re.search(r"account\s*(id|number)", text, re.I):
        warns.append("possible NetSuite account id; READMEs must not contain account ids")
    return {"readme": path, "errors": errs, "warnings": warns}


def main():
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "list":
        print(json.dumps(list_solutions(a[1]), indent=2))
    elif len(a) >= 3 and a[0] == "scan":
        print(json.dumps(scan_solution(a[1], a[2]), indent=2))
    elif len(a) >= 2 and a[0] == "check":
        repo = a[a.index("--repo") + 1] if "--repo" in a else None
        res = check_readme(a[1], repo)
        print(json.dumps(res, indent=2))
        sys.exit(1 if res["errors"] else 0)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
