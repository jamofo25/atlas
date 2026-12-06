#!/usr/bin/env python3
"""Deterministic half of the pre-PR gate (skill: pre-pr).

  pre_pr.py scan   <repo> [--base BRANCH]   what this branch adds: self-check and preflight findings
  pre_pr.py record <repo> [--base BRANCH] [--reviewer-open N]
                                             store the gate result for this exact set of changes
  pre_pr.py verify <repo> [--base BRANCH]   exit 0 only if the recorded gate passed for the current changes

--as-is (scan and record): the user states the files are an unchanged import of code already live in
production. Findings are still listed, but nothing blocks and the PR body must say standards were not applied.

Read-only against the repo: git is used only for rev-parse, merge-base, diff, show, ls-files and archive.
Findings are NEW ones only: a rule counts when the changed file has more hits than the same file at the
base commit, so legacy code that fails old rules never blocks a small change. Exit 1 when scan finds an E.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from atlas_config import atlas_home  # noqa: E402
from zypheryon_readme_scan import check_readme  # noqa: E402

SELFCHECK = os.path.join(HERE, "zypheryon-selfcheck.pl")
PREFLIGHT = os.path.join(HERE, "zypheryon-preflight.pl")
CONVENTIONS = os.path.join(os.path.dirname(HERE), "conventions", "zypheryon-suitescript-conventions.md")
PROTECTED = re.compile(r"^(main|master|develop|release.*)$")
CHECKED_EXT = (".js", ".html")


def git(repo, *args, check=True):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise SystemExit(f"ERROR: git {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout


def default_branch(repo):
    out = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False).strip()
    if out:
        return out.split("/", 1)[1] if "/" in out else out
    for c in ("main", "master"):
        if subprocess.run(["git", "-C", repo, "show-ref", "--verify", "--quiet", f"refs/remotes/origin/{c}"]).returncode == 0:
            return c
        if subprocess.run(["git", "-C", repo, "show-ref", "--verify", "--quiet", f"refs/heads/{c}"]).returncode == 0:
            return c
    return "main"


def base_commit(repo, base):
    base = base or default_branch(repo)
    for ref in (f"origin/{base}", base):
        p = subprocess.run(["git", "-C", repo, "merge-base", "HEAD", ref], capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout.strip(), base
    raise SystemExit(f"ERROR: cannot find base branch '{base}' in {repo}")


def changed_files(repo, base_sha):
    """(path, status) for files this branch adds or modifies, committed or not, including untracked."""
    out = {}
    for line in git(repo, "diff", "--name-status", "--no-renames", base_sha).splitlines():
        st, _, path = line.partition("\t")
        if st[:1] in ("A", "M"):
            out[path] = st[:1]
    for path in git(repo, "ls-files", "--others", "--exclude-standard").splitlines():
        out[path] = "A"
    return {p: s for p, s in out.items() if os.path.isfile(os.path.join(repo, p))}


def fingerprint(repo, files):
    h = hashlib.sha256()
    for p in sorted(files):
        h.update(p.encode() + b"\0")
        with open(os.path.join(repo, p), "rb") as f:
            h.update(f.read())
        h.update(b"\0")
    return h.hexdigest()


def run_selfcheck(path):
    p = subprocess.run(["perl", SELFCHECK, path], capture_output=True, text=True)
    found = {}
    for line in p.stdout.splitlines():
        cols = line.split("\t")
        if len(cols) >= 5:
            found[cols[1]] = {"sev": cols[2], "count": int(cols[3] or 1), "msg": cols[4]}
    return found


def selfcheck_delta(repo, base_sha, files):
    findings = []
    tmp = tempfile.mkdtemp(prefix="prepr-")
    try:
        for path, status in sorted(files.items()):
            if not path.endswith(CHECKED_EXT):
                continue
            cur = run_selfcheck(os.path.join(repo, path))
            old = {}
            if status == "M":
                show = subprocess.run(["git", "-C", repo, "show", f"{base_sha}:{path}"], capture_output=True)
                if show.returncode == 0:
                    d = tempfile.mkdtemp(dir=tmp)
                    dest = os.path.join(d, os.path.basename(path))
                    with open(dest, "wb") as f:
                        f.write(show.stdout)
                    old = run_selfcheck(dest)
            for rule, r in cur.items():
                gained = r["count"] - old.get(rule, {}).get("count", 0)
                if gained > 0:
                    findings.append({"file": path, "rule": rule, "sev": r["sev"], "count": gained, "msg": r["msg"],
                                     "source": "selfcheck"})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return findings


def sdf_projects(repo, files):
    roots = set()
    for p in files:
        m = re.match(r"^(.*?)/?src/(?:FileCabinet|Objects)/", p)
        if m is not None and ("src/FileCabinet/" in p or "src/Objects/" in p):
            roots.add(m.group(1))
    return sorted(roots)


def run_preflight(path):
    p = subprocess.run(["perl", PREFLIGHT, path], capture_output=True, text=True)
    rows = set()
    for line in p.stdout.splitlines():
        cols = line.split("\t")
        if len(cols) >= 4:
            rows.add((cols[0], cols[1], cols[2], cols[3]))
    return rows


def preflight_delta(repo, base_sha, files):
    findings = []
    for root in sdf_projects(repo, files):
        proj = os.path.join(repo, root) if root else repo
        if not os.path.isdir(os.path.join(proj, "src")):
            continue
        cur = run_preflight(proj)
        old = set()
        tmp = tempfile.mkdtemp(prefix="prepr-base-")
        try:
            prefix = (root + "/" if root else "") + "src"
            arch = subprocess.run(["git", "-C", repo, "archive", base_sha, prefix], capture_output=True)
            if arch.returncode == 0 and arch.stdout:
                subprocess.run(["tar", "-x", "-C", tmp], input=arch.stdout, check=False)
                base_proj = os.path.join(tmp, root) if root else tmp
                if os.path.isdir(os.path.join(base_proj, "src")):
                    old = run_preflight(base_proj)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        for f, code, sev, msg in sorted(cur - old):
            findings.append({"file": (root + "/" if root else "") + "src/" + f if not f.startswith("src/") else f,
                             "rule": code, "sev": sev, "count": 1, "msg": msg, "source": "preflight"})
    return findings


SOLUTION_FILE = re.compile(r"^(.*?)/?src/FileCabinet/SuiteScripts/Zypheryon/([^/]+)/(.+)$")
OBJECT_FILE = re.compile(r"^(.*?)/?src/Objects/[^/]+\.xml$")
SCRIPTFILE = re.compile(r"<scriptfile>\[/SuiteScripts/Zypheryon/([^/\]]+)/")


def touched_solutions(repo, files):
    """(project root, solution) pairs whose code or script objects changed in this branch."""
    out = set()
    for p in files:
        m = SOLUTION_FILE.match(p)
        if m and m.group(3).lower() != "readme.md":
            out.add((m.group(1), m.group(2)))
            continue
        m = OBJECT_FILE.match(p)
        full = os.path.join(repo, p)
        if m and os.path.isfile(full):
            sf = SCRIPTFILE.search(open(full, encoding="utf-8", errors="replace").read())
            if sf:
                out.add((m.group(1), sf.group(1)))
    return sorted(out)


def readme_findings(repo, files, readme_ok=()):
    """A solution folder touched by the branch needs a README that passes the check and changed in this branch."""
    findings = []
    ok = set(readme_ok)
    for root, sol in touched_solutions(repo, files):
        rel = "/".join(x for x in (root, "src/FileCabinet/SuiteScripts/Zypheryon", sol, "README.md") if x)
        folder = os.path.join(repo, os.path.dirname(rel))
        if not os.path.isdir(folder):
            continue
        add = lambda rule, sev, msg: findings.append({"file": rel, "rule": rule, "sev": sev, "count": 1, "msg": msg, "source": "readme"})
        if not os.path.isfile(os.path.join(repo, rel)):
            add("README-MISSING", "E", "Solution '%s' has no README. Run /atlas:readme (or the Launchpad README step) before the PR." % sol)
            continue
        res = check_readme(os.path.join(repo, rel), repo)
        for e in res["errors"]:
            add("README-CHECK", "E", e)
        for w in res["warnings"]:
            add("README-CHECK", "W", w)
        if rel not in files:
            if sol in ok:
                add("README-STALE", "I", "README not changed; developer stated the behavior did not change (recorded for the PR).")
            else:
                add("README-STALE", "E", "Solution '%s' changed but its README did not. Update it with /atlas:readme, or confirm the behavior did not change." % sol)
    return findings


def rules_revision():
    try:
        with open(CONVENTIONS, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"Rules revision:\s*([0-9-]+)", line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return "unknown"


def scan(repo, base, as_is=False, readme_ok=()):
    repo = os.path.abspath(repo)
    if not os.path.isdir(os.path.join(repo, ".git")):
        raise SystemExit(f"ERROR: not a git clone: {repo}")
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    if PROTECTED.match(branch):
        raise SystemExit(f"ERROR: on protected branch '{branch}'. Create a feature branch first.")
    sha, base_name = base_commit(repo, base)
    files = changed_files(repo, sha)
    findings = selfcheck_delta(repo, sha, files) + preflight_delta(repo, sha, files) + readme_findings(repo, files, readme_ok)
    counts = {s: sum(f["count"] for f in findings if f["sev"] == s) for s in ("E", "W", "I")}
    if as_is:
        counts["I"] += counts["E"] + counts["W"]
        counts["E"] = counts["W"] = 0
    return {
        "as_is": as_is, "readme_ok": sorted(set(readme_ok)),
        "repo": repo, "branch": branch, "base": base_name, "rules_revision": rules_revision(),
        "files": sorted(files), "fingerprint": fingerprint(repo, files),
        "counts": counts, "findings": findings,
    }


def state_path(repo, branch):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{os.path.basename(repo)}--{branch}")
    return os.path.join(atlas_home(), "state", "pre-pr", safe + ".json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "record", "verify"])
    ap.add_argument("repo")
    ap.add_argument("--base")
    ap.add_argument("--as-is", action="store_true", help="unchanged import of code already live in production")
    ap.add_argument("--readme-ok", default="", help="comma list of solutions whose README stays unchanged because behavior did not change")
    ap.add_argument("--reviewer-open", type=int, default=0, help="Blocker/Fix findings the review left unresolved")
    a = ap.parse_args()
    ok_list = [x.strip() for x in a.readme_ok.split(",") if x.strip()]
    res = scan(a.repo, a.base, a.as_is, ok_list)
    path = state_path(res["repo"], res["branch"])
    if a.cmd == "scan":
        print(json.dumps(res, indent=2))
        sys.exit(1 if res["counts"]["E"] else 0)
    if a.cmd == "record":
        passed = res["counts"]["E"] == 0 and a.reviewer_open == 0
        state = {"passed": passed, "fingerprint": res["fingerprint"], "rules_revision": res["rules_revision"],
                 "counts": res["counts"], "as_is": res["as_is"], "readme_ok": res["readme_ok"], "reviewer_open": a.reviewer_open, "branch": res["branch"],
                 "recorded": time.strftime("%Y-%m-%dT%H:%M:%S")}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        print(json.dumps(state, indent=2))
        sys.exit(0 if passed else 1)
    # verify
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        print("NOT VERIFIED: the pre-PR gate has not been run for this branch. Run /atlas:pre-pr.")
        sys.exit(1)
    if not state.get("passed"):
        print("NOT VERIFIED: the last gate run did not pass. Fix the findings and run /atlas:pre-pr again.")
        sys.exit(1)
    if state.get("as_is") or state.get("readme_ok"):
        res = scan(a.repo, a.base, bool(state.get("as_is")), state.get("readme_ok", []))
    if state.get("fingerprint") != res["fingerprint"]:
        print("NOT VERIFIED: the code changed after the gate ran. Run /atlas:pre-pr again.")
        sys.exit(1)
    if res["counts"]["E"]:
        print("NOT VERIFIED: the self-check or preflight now reports errors.")
        sys.exit(1)
    mode = " as_is=true (standards not applied; say so in the PR)" if state.get("as_is") else ""
    print(f"VERIFIED rules_revision={state['rules_revision']} E={res['counts']['E']} W={res['counts']['W']}{mode}")
    sys.exit(0)


if __name__ == "__main__":
    main()
