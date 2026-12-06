#!/usr/bin/env python3
"""Plumbing for the pr-review skill: GitHub PR queue, fetch, convention slice, submit. Stdlib only.

Shells out to the `gh` CLI (on PATH). Personal work files live under
<atlas home>/work/pr/<repo>-<n>/ (meta.json, diff.patch, chunk-N.patch, findings.json,
conventions-slice.md) and <atlas home>/work/spec/. Nothing is written anywhere else.
A PR is given as `<repo> <n>`, `<owner/repo> <n>`, or a PR URL. Bare repos use --owner
(default meridian-consulting). This script never merges, closes, or edits a PR.

  pr_review.py queue [--owner O] [--count] [--json]
      Open PRs waiting on your review, oldest first: repo#n, title, author, age, files, +/-,
      MRD ids, CI, stale (30+ days). --count prints one line ("Reviews: N waiting, ...").
  pr_review.py fetch <repo> <n>
      Saves meta.json and diff.patch (noise files skipped; incremental from reviewed_sha when
      findings.json has an older one). Splits into chunk-1..3.patch above 1500 changed lines;
      above 5000 keeps logic files only. Prints a JSON summary.
  pr_review.py slice <repo> <n> [--conventions PATH]
      Writes conventions-slice.md: sections 10.4, 11, 3, 6 always, others by what the diff touches.
  pr_review.py mrd <text>
      Prints normalized MRD ids (MRD-0444), one per line, deduped in order.
  pr_review.py spec-path <mrd> <doc_path>
      Prints the spec cache path and a second line, hit or miss.
  pr_review.py submit <repo> <n> --event {REQUEST_CHANGES,COMMENT,APPROVE} [--pick 1,3,5]
                      [--body-file F] [--edits-file E] [--dry-run]
      Posts one review with the picked findings as inline comments. --dry-run prints the payload.

Exit codes: 0 ok, 1 other gh failure, 2 bad input, 3 gh missing or not authenticated,
4 PR or file not found, 5 PR head moved since fetch."""
import argparse, json, math, os, re, shutil, subprocess, sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402

DEFAULT_OWNER = "meridian-consulting"
STALE_DAYS = 30
CHUNK_LINES = 1500
MAX_CHUNKS = 3
LOGIC_ONLY_LINES = 5000
EVENTS = ("REQUEST_CHANGES", "COMMENT", "APPROVE")
MRD_RE = re.compile(r"MRD[-_. ]?(\d{3,5})", re.I)
PLUGIN_ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"vendor", "node_modules", "dist", "build"}
SKIP_NAMES = {"package-lock.json", "yarn.lock"}
SKIP_SUFFIXES = (".min.js", ".map", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".svg", ".webp",
                 ".woff", ".woff2", ".ttf", ".otf", ".eot", ".zip", ".gz", ".tar", ".jar", ".pdf",
                 ".docx", ".xlsx", ".pptx")
# Only these gh subcommands are ever run. Nothing here can merge, close, or edit a PR.
ALLOWED_GH = {("search", "prs"), ("pr", "view"), ("pr", "diff"), ("api", None)}


class Exit(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


def gh(*args):
    """Run gh and return stdout. Raises Exit(3) for missing or unauthenticated, Exit(4) for not found."""
    key = (args[0], args[1] if args[0] != "api" else None)
    if key not in ALLOWED_GH:
        raise Exit(2, f"Refusing gh {args[0]}: not an allowed command.")
    exe = shutil.which("gh")
    if not exe:
        raise Exit(3, "The gh CLI is not installed or not on PATH. Install it and run `gh auth login`.")
    p = subprocess.run([exe, *args], capture_output=True, text=True)
    if p.returncode == 0:
        return p.stdout
    err = (p.stderr or "").strip()
    low = err.lower()
    if any(s in low for s in ("gh auth login", "not logged in", "authentication", "gh_token", "bad credentials")):
        raise Exit(3, "gh is not authenticated. Run `gh auth login`. " + err)
    if any(s in low for s in ("could not resolve", "not found", "404")):
        raise Exit(4, "Not found on GitHub: " + err)
    raise Exit(1, "gh failed: " + err)


def gh_json(*args):
    out = gh(*args)
    try:
        return json.loads(out)
    except ValueError:
        raise Exit(1, "gh returned output that is not JSON.")


def mrd_ids(*texts):
    seen = []
    for t in texts:
        for m in MRD_RE.finditer(t or ""):
            e = "MRD-" + str(int(m.group(1))).zfill(4)
            if e not in seen:
                seen.append(e)
    return seen


def parse_target(target, owner):
    """Return (owner, repo, n) from ['<repo>', 'n'] or ['<PR url>']."""
    if len(target) == 1:
        m = re.match(r"^https?://github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)(?:[/?#].*)?$", target[0])
        if not m:
            raise Exit(2, "Give a repo and PR number, or a PR URL like https://github.com/O/R/pull/N.")
        return m.group(1), m.group(2), int(m.group(3))
    if len(target) != 2 or not target[1].isdigit():
        raise Exit(2, "Give a repo and PR number, or a PR URL.")
    repo = target[0]
    if "/" in repo:
        owner, repo = repo.split("/", 1)
    if not re.match(r"^[\w.-]+$", repo) or not re.match(r"^[\w.-]+$", owner) or repo in (".", "..") or owner in (".", ".."):
        raise Exit(2, f"Bad repo name: {target[0]}")
    return owner, repo, int(target[1])


def work_dir(repo, n):
    return os.path.join(atlas_config.atlas_home(), "work", "pr", f"{repo}-{n}")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except ValueError:
        raise Exit(2, f"{path} is not valid JSON.")


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


# ---------------------------------------------------------------- queue

def ci_state(rollup):
    states = []
    for c in rollup or []:
        concl = (c.get("conclusion") or "").upper()
        state = (c.get("state") or "").upper()
        status = (c.get("status") or "").upper()
        if concl in ("FAILURE", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE") or state in ("FAILURE", "ERROR"):
            states.append("FAILURE")
        elif concl:
            states.append("SUCCESS")
        elif state == "SUCCESS":
            states.append("SUCCESS")
        elif status or state:
            states.append("PENDING")
    if not states:
        return "none"
    for s in ("FAILURE", "PENDING"):
        if s in states:
            return s
    return "SUCCESS"


def cmd_queue(a):
    prs = gh_json("search", "prs", "--review-requested=@me", "--state=open", "--owner", a.owner,
                  "--json", "repository,number,title,author,createdAt,url", "--limit", "50")
    now = datetime.now(timezone.utc)
    rows = []
    for pr in prs:
        repo = pr.get("repository") or {}
        full = repo.get("nameWithOwner") or f"{a.owner}/{repo.get('name', '')}"
        short = full.split("/", 1)[1]
        n = pr["number"]
        info = {}
        try:
            info = gh_json("pr", "view", str(n), "--repo", full, "--json",
                           "additions,deletions,changedFiles,headRefName,statusCheckRollup")
        except Exit as e:
            if e.code == 3:
                raise
        created = pr.get("createdAt") or ""
        age = max(0, (now - parse_time(created)).days) if created else 0
        rows.append({
            "pr": f"{short}#{n}", "repo": full, "number": n, "title": pr.get("title", ""),
            "author": (pr.get("author") or {}).get("login", ""), "created_at": created, "age_days": age,
            "files": info.get("changedFiles"), "additions": info.get("additions"), "deletions": info.get("deletions"),
            "mrd": mrd_ids(pr.get("title"), info.get("headRefName")), "ci": ci_state(info.get("statusCheckRollup")),
            "stale": age >= STALE_DAYS, "url": pr.get("url", ""),
        })
    rows.sort(key=lambda r: (r["created_at"], r["pr"]))
    if a.count:
        if not rows:
            print("Reviews: none waiting")
        else:
            print(f"Reviews: {len(rows)} waiting, oldest {rows[0]['pr']} ({rows[0]['age_days']} days)")
    elif a.json:
        print(json.dumps(rows, indent=2))
    elif not rows:
        print("No reviews waiting.")
    else:
        print("| PR | Title | Author | Age (d) | Files | +/- | MRD | CI | Stale |")
        print("|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            pm = "" if r["additions"] is None else f"+{r['additions']}/-{r['deletions']}"
            print("| {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                r["pr"], r["title"].replace("|", "/"), r["author"], r["age_days"],
                "" if r["files"] is None else r["files"], pm, ", ".join(r["mrd"]), r["ci"],
                "yes" if r["stale"] else ""))
    return 0


# ---------------------------------------------------------------- fetch

def split_diff(text):
    """Return a list of (path, block_text) for each `diff --git` block."""
    blocks, cur = [], None
    for line in text.splitlines(keepends=True):
        if line.startswith("diff --git "):
            if cur:
                blocks.append(cur)
            m = re.match(r"diff --git a/.+ b/(.+?)\r?\n?$", line)
            cur = [m.group(1) if m else line[11:].strip(), line]
        elif cur is not None:
            cur[1] += line
    if cur:
        blocks.append(cur)
    return [(p, b) for p, b in blocks]


def skip_reason(path, block):
    parts = path.split("/")
    if any(p in SKIP_DIRS for p in parts[:-1]):
        return "dir"
    low = path.lower()
    if parts[-1] in SKIP_NAMES or low.endswith(SKIP_SUFFIXES):
        return "pattern"
    if re.search(r"^Binary files .* differ", block, re.M) or "GIT binary patch" in block:
        return "binary"
    return None


def changed_lines(block):
    n, in_hunk = 0, False
    for line in block.splitlines():
        if line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line[:1] in ("+", "-"):
            n += 1
    return n


def is_logic(path):
    low = path.lower()
    if low.endswith((".js", ".ts", ".ss", ".sql")):
        return True
    return low.endswith((".xml", ".json")) and "src/objects/" in low


def chunk_files(files, k):
    """Greedy balance whole files into k bins by line count. files: [(path, block, lines)] in diff order."""
    k = max(1, min(k, len(files)))
    bins = [[] for _ in range(k)]
    loads = [0] * k
    order = sorted(range(len(files)), key=lambda i: (-files[i][2], i))
    for i in order:
        j = loads.index(min(loads))
        bins[j].append(i)
        loads[j] += files[i][2]
    return [[files[i] for i in sorted(b)] for b in bins if b]


def cmd_fetch(a):
    owner, repo, n = parse_target(a.target, a.owner)
    full = f"{owner}/{repo}"
    meta = gh_json("pr", "view", str(n), "--repo", full, "--json",
                   "number,title,body,author,headRefName,headRefOid,baseRefName,createdAt,url,additions,deletions,files")
    wd = work_dir(repo, n)
    os.makedirs(wd, exist_ok=True)
    write_text(os.path.join(wd, "meta.json"), json.dumps(meta, indent=2))
    head = meta["headRefOid"]
    prior = (read_json(os.path.join(wd, "findings.json")) or {}).get("reviewed_sha")
    incremental = None
    diff = None
    if prior and prior != head:
        try:
            diff = gh("api", f"repos/{full}/compare/{prior}...{head}", "-H", "Accept: application/vnd.github.v3.diff")
            incremental = prior
        except Exit as e:
            if e.code == 3:
                raise
            print(f"WARN incremental compare failed ({e.msg}); fetching the full diff.", file=sys.stderr)
    if diff is None:
        diff = gh("pr", "diff", str(n), "--repo", full)

    kept, skipped = [], []
    for path, block in split_diff(diff):
        if skip_reason(path, block):
            skipped.append(path)
        else:
            kept.append((path, block, changed_lines(block)))
    not_reviewed = []
    if sum(k[2] for k in kept) > LOGIC_ONLY_LINES:
        not_reviewed = [k[0] for k in kept if not is_logic(k[0])]
        kept = [k for k in kept if is_logic(k[0])]
    total = sum(k[2] for k in kept)

    write_text(os.path.join(wd, "diff.patch"), "".join(k[1] for k in kept))
    for name in os.listdir(wd):
        if re.match(r"^chunk-\d+\.patch$", name):
            os.remove(os.path.join(wd, name))
    chunks = []
    if total > CHUNK_LINES and kept:
        for i, group in enumerate(chunk_files(kept, min(MAX_CHUNKS, math.ceil(total / CHUNK_LINES))), 1):
            p = os.path.join(wd, f"chunk-{i}.patch")
            write_text(p, "".join(g[1] for g in group))
            chunks.append(p)
    print(json.dumps({
        "pr": f"{full}#{n}", "head_sha": head, "incremental_from": incremental,
        "files_kept": [k[0] for k in kept], "files_skipped": skipped, "changed_lines": total,
        "chunks": chunks, "not_reviewed": not_reviewed,
        "mrd": mrd_ids(meta.get("title"), meta.get("headRefName"), meta.get("body")), "work_dir": wd,
    }, indent=2))
    return 0


# ---------------------------------------------------------------- slice

ALWAYS = [(10, 4), (11, 0), (3, 0), (6, 0)]
TRIGGERS = [
    ((4, 0), ("N/search", "N/query", "search.create", "search.load", "query.run", "runSuiteQL")),
    ((5, 0), ("record.load", "record.create", "record.submitFields", ".save(")),
    ((8, 0), ("N/https", "restlet", "RESTlet", "N/http")),
    ((9, 0), ("ClientScript", "N/currentRecord", "pageInit", "fieldChanged")),
]


def conventions_sections(text):
    """Map (major, minor) -> section text. `## N. T` is (N, 0) through the next `## `; `### N.M` is (N, M)."""
    lines = text.splitlines(keepends=True)
    heads = []
    for i, line in enumerate(lines):
        m = re.match(r"^## (\d+)\.\s", line)
        s = re.match(r"^### (\d+)\.(\d+)\s", line)
        if m:
            heads.append((i, (int(m.group(1)), 0), True))
        elif s:
            heads.append((i, (int(s.group(1)), int(s.group(2))), False))
        elif re.match(r"^##+ ", line):
            heads.append((i, None, True))
    out = {}
    for idx, (i, key, is_major) in enumerate(heads):
        if key is None:
            continue
        end = len(lines)
        for j, k2, major2 in heads[idx + 1:]:
            if major2 if is_major else True:
                end = j
                break
        out[key] = "".join(lines[i:end]).rstrip() + "\n"
    return out


def label(key):
    return str(key[0]) if key[1] == 0 else f"{key[0]}.{key[1]}"


def cmd_slice(a):
    owner, repo, n = parse_target(a.target, a.owner)
    conv = a.conventions or os.path.join(PLUGIN_ROOT, "conventions", "meridian-suitescript-conventions.md")
    if not os.path.isfile(conv):
        raise Exit(4, f"Conventions file not found: {conv}")
    wd = work_dir(repo, n)
    patch = os.path.join(wd, "diff.patch")
    if not os.path.isfile(patch):
        raise Exit(4, f"No diff.patch in {wd}. Run fetch first.")
    with open(patch, encoding="utf-8", errors="replace") as f:
        diff = f.read()
    with open(conv, encoding="utf-8") as f:
        sections = conventions_sections(f.read())
    want = set(ALWAYS)
    for key, words in TRIGGERS:
        if any(w in diff for w in words):
            want.add(key)
    if "new file mode" in diff:
        want.add((2, 0))
    keys = [k for k in sorted(want) if k in sections]
    body = "# Conventions slice\n\n" + "\n".join(sections[k] for k in keys)
    out = os.path.join(wd, "conventions-slice.md")
    write_text(out, body)
    print(out)
    print(f"bytes: {os.path.getsize(out)}")
    print("sections: " + ", ".join(label(k) for k in keys))
    return 0


# ---------------------------------------------------------------- mrd, spec-path

def cmd_mrd(a):
    for e in mrd_ids(" ".join(a.text)):
        print(e)
    return 0


def cmd_spec_path(a):
    ids = mrd_ids(a.mrd)
    if not ids:
        raise Exit(2, f"Not an MRD id: {a.mrd}")
    if not os.path.isfile(a.doc_path):
        raise Exit(4, f"Document not found: {a.doc_path}")
    path = os.path.join(atlas_config.atlas_home(), "work", "spec", f"{ids[0]}-{int(os.path.getmtime(a.doc_path))}.md")
    print(path)
    print("hit" if os.path.exists(path) else "miss")
    return 0


# ---------------------------------------------------------------- submit

def finding_text(f, comment):
    if f.get("lens"):
        return f"**{f['lens']}: {f.get('severity', '')}**: {comment}"
    return f"**{f.get('severity', '')}** ({f.get('source', '')}): {comment}"


def cmd_submit(a):
    event = a.event.upper()
    if event not in EVENTS:
        raise Exit(2, f"--event must be one of {', '.join(EVENTS)}.")
    owner, repo, n = parse_target(a.target, a.owner)
    full = f"{owner}/{repo}"
    wd = work_dir(repo, n)
    fpath = os.path.join(wd, "findings.json")
    findings_doc = read_json(fpath)
    meta = read_json(os.path.join(wd, "meta.json"))
    if findings_doc is None or meta is None:
        raise Exit(4, f"findings.json or meta.json missing in {wd}. Run fetch first.")
    by_id = {f["id"]: f for f in findings_doc.get("findings", [])}
    try:
        picks = [int(x) for x in a.pick.split(",") if x.strip()]
    except ValueError:
        raise Exit(2, "--pick must be comma-separated finding ids.")
    unknown = [p for p in picks if p not in by_id]
    if unknown:
        raise Exit(2, "Unknown finding ids: " + ", ".join(map(str, unknown)))
    edits = {}
    if a.edits_file:
        edits = {str(k): v for k, v in (read_json(a.edits_file) or {}).items()}
    body = ""
    if a.body_file:
        try:
            with open(a.body_file, encoding="utf-8") as f:
                body = f.read().strip()
        except OSError:
            raise Exit(4, f"Body file not found: {a.body_file}")
    comments, loose = [], []
    for p in dict.fromkeys(picks):
        f = by_id[p]
        text = edits.get(str(p), f.get("comment", ""))
        if f.get("path") and f.get("line"):
            b = finding_text(f, text)
            if f.get("suggestion"):
                b += "\n\n```suggestion\n" + f["suggestion"].rstrip("\n") + "\n```"
            comments.append({"path": f["path"], "line": int(f["line"]), "side": "RIGHT", "body": b})
        else:
            loose.append("- " + finding_text(f, text))
    if loose:
        body = (body + "\n\n" if body else "") + "\n".join(loose)
    if event != "APPROVE" and not body and not comments:
        raise Exit(2, f"{event} needs a body or at least one picked finding.")
    head = meta["headRefOid"]
    payload = {"commit_id": head, "event": event, "body": body, "comments": comments}
    if a.dry_run:
        print(json.dumps(payload, indent=2))
        return 0
    cur = gh_json("pr", "view", str(n), "--repo", full, "--json", "headRefOid")
    if cur.get("headRefOid") != head:
        raise Exit(5, "The PR head moved since fetch. Re-run fetch, then review the new commits.")
    tmp = os.path.join(wd, f"review-payload-{os.getpid()}.json")
    write_text(tmp, json.dumps(payload))
    try:
        resp = gh_json("api", f"repos/{full}/pulls/{n}/reviews", "--method", "POST", "--input", tmp)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    findings_doc["reviewed_sha"] = head
    write_text(fpath, json.dumps(findings_doc, indent=2))
    print(resp.get("html_url", ""))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False, description="Atlas PR review plumbing")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, target=True):
        p = sub.add_parser(name, allow_abbrev=False)
        p.add_argument("--owner", default=DEFAULT_OWNER)
        if target:
            p.add_argument("target", nargs="+", help="<repo> <n> or a PR URL")
        return p

    q = add("queue", target=False)
    q.add_argument("--count", action="store_true")
    q.add_argument("--json", action="store_true")
    add("fetch")
    s = add("slice")
    s.add_argument("--conventions")
    e = sub.add_parser("mrd", allow_abbrev=False)
    e.add_argument("text", nargs="+")
    sp = sub.add_parser("spec-path", allow_abbrev=False)
    sp.add_argument("mrd")
    sp.add_argument("doc_path")
    su = add("submit")
    su.add_argument("--event", required=True)
    su.add_argument("--pick", default="")
    su.add_argument("--body-file")
    su.add_argument("--edits-file")
    su.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    fn = {"queue": cmd_queue, "fetch": cmd_fetch, "slice": cmd_slice, "mrd": cmd_mrd,
          "spec-path": cmd_spec_path, "submit": cmd_submit}[a.cmd]
    try:
        return fn(a)
    except Exit as ex:
        print(ex.msg, file=sys.stderr)
        return ex.code


if __name__ == "__main__":
    sys.exit(main())
