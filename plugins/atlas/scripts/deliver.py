#!/usr/bin/env python3
"""Find a client's shared drive folder and place finished deliverables in it. Stdlib only.

The Clients root is `clients_root` in the Atlas config (the synced General > Clients library).

  deliver.py find --client "<folder name or alias>" [--query "<words>"] [--json]
      Resolves the client folder under the Clients root (exact name, then case-insensitive,
      then the workspace clients/roster.md name or alias, then a word match) and lists the
      directories up to 4 levels below it whose path holds every query word. Read only.
      Candidates print relative to the Clients root, sorted, at most 25.
  deliver.py place --src FILE --dest-dir DIR [--name FILE] [--slug SLUG] [--create-dir]
      Copies FILE into DIR (absolute, or relative to the Clients root; must be inside it).
      Never overwrites silently and never invents a v2 name. If the target name already exists
      the copy is refused (exit 6) and a comparison of the current shared drive file against the
      new one prints on stdout (modified date, size, added and removed lines). After the user
      approves, rerun with --replace to overwrite. The name should follow standards/doc-naming.md
      ("Zypheryon - <Client> - <Project> <Type>.ext"); a name that does not prints WARN lines.
      A missing folder is refused unless --create-dir is passed. .docx, .md and .txt are linted
      first: a secret blocks the copy; voice and internal.md overlap print as WARN lines on
      stderr. Prints the final absolute path on stdout.

Exit codes: 0 ok, 1 usage or unreadable source, 2 secret found, 3 folder missing (or client
folder not found), 4 destination outside the Clients root, 5 no Clients root configured,
6 a file with that name already exists (nothing written; comparison on stdout)."""
import argparse, datetime, difflib, hashlib, json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402
import guard_internal  # noqa: E402
from lint_voice import scan_secrets  # noqa: E402
from hook_lint_outputs import docx_text, voice_issues  # noqa: E402

MAX_CANDIDATES = 25
MAX_DEPTH = 4
STOP_WORDS = {"inc", "llc", "ltd", "co", "corp", "the", "and", "of"}


def word_set(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP_WORDS}


def list_dirs(path):
    try:
        return sorted(d for d in os.listdir(path) if not d.startswith(".") and os.path.isdir(os.path.join(path, d)))
    except OSError:
        return []


def roster_names(client):
    """Names and aliases (name first) of the roster row that matches `client`, else []."""
    ws = atlas_config.workspace()
    if not ws or not os.path.isdir(ws):
        return []
    terms = guard_internal.roster_terms(ws) or {}
    q = client.strip().lower()
    for slug, names in terms.items():
        if q == slug.lower() or q in (n.lower() for n in names):
            return names
    return []


def best_word_match(query, folders):
    q = word_set(query)
    if not q:
        return None
    scored = []
    for f in folders:
        shared = q & word_set(f)
        if shared and len(shared) / len(q) >= 0.5:
            scored.append((len(shared) / len(q), len(shared) / len(q | word_set(f)), f))
    if not scored:
        return None
    scored.sort(reverse=True)
    if len(scored) > 1 and scored[0][:2] == scored[1][:2]:
        return None
    return scored[0][2]


def resolve_client(root, client):
    folders = list_dirs(root)
    if client in folders:
        return client
    lower = {f.lower(): f for f in folders}
    if client.lower() in lower:
        return lower[client.lower()]
    names = roster_names(client)
    for n in names:
        if n.lower() in lower:
            return lower[n.lower()]
    for n in [client] + names:
        hit = best_word_match(n, folders)
        if hit:
            return hit
    return None


def closest(root, client):
    folders = list_dirs(root)
    lower = {f.lower(): f for f in folders}
    hits = difflib.get_close_matches(client.lower(), list(lower), n=5, cutoff=0.0)
    return [lower[h] for h in hits]


def candidates(root, folder, query):
    words = [w.lower() for w in (query or "").split()]
    base = os.path.join(root, folder)
    out = []
    for dirpath, dirs, _files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        rel = os.path.relpath(dirpath, base)
        if rel == ".":
            continue
        depth = rel.count(os.sep) + 1
        if depth > MAX_DEPTH:
            dirs[:] = []
            continue
        if depth == MAX_DEPTH:
            dirs[:] = []
        if all(w in rel.lower() for w in words):
            out.append(os.path.relpath(dirpath, root))
    return sorted(out)[:MAX_CANDIDATES]


def need_root():
    root = atlas_config.clients_root()
    if not root:
        print("No Clients folder is configured. Run setup to point Atlas at the synced General > Clients folder.",
              file=sys.stderr)
        return None
    return root


def cmd_find(a):
    root = need_root()
    if not root:
        return 5
    folder = resolve_client(root, a.client) if os.path.isdir(root) else None
    if not folder:
        near = closest(root, a.client) if os.path.isdir(root) else []
        if a.json:
            print(json.dumps({"client_folder": None, "closest": near}, indent=2))
        else:
            print(f"Client folder not found for '{a.client}'. Closest folder names: " + (", ".join(near) or "none"))
        return 3
    cands = candidates(root, folder, a.query)
    if a.json:
        print(json.dumps({"client_folder": folder, "candidates": cands}, indent=2))
    else:
        print(f"Client folder: {folder}")
        for c in cands:
            print(c)
        if not cands:
            print("No matching subfolders.")
    return 0


def inside(path, root_real):
    return path == root_real or path.startswith(root_real.rstrip(os.sep) + os.sep)


DOC_TYPES = ("SDD", "SOW", "CO", "One Pager", "Estimate", "Deployment Package", "Package", "Deck", "Flow")
SMALL_WORDS = {"a", "an", "and", "as", "at", "for", "in", "of", "on", "or", "the", "to", "vs"}
MAX_DIFF_LINES = 60


def name_issues(name):
    """Problems with a deliverable name against standards/doc-naming.md; [] when it conforms."""
    stem, ext = os.path.splitext(name)
    issues = []
    if re.search(r"\d{4}-\d{2}-\d{2}|\d{2}\.\d{2}\.\d{4}", stem):
        issues.append("no dates in file names")
    if re.search(r" v\d+( Draft)?$", stem, re.I):
        issues.append("no version suffix; record the version in Document Control or project.md")
    parts = stem.split(" - ")
    if len(parts) != 3 or parts[0] != "Zypheryon" or not parts[1].strip() or not parts[2].strip():
        issues.append("expected 'Zypheryon - <Client> - <Project> <Type>'")
        return issues
    client, rest = parts[1], parts[2]
    if rest.endswith(" Draft"):
        rest = rest[: -len(" Draft")]
    typ = next((t for t in sorted(DOC_TYPES, key=len, reverse=True) if rest.endswith(" " + t)), None)
    if not typ:
        issues.append("name must end with a type: " + ", ".join(DOC_TYPES))
        project = rest
    else:
        project = rest[: -len(typ) - 1]
    if not project.strip():
        issues.append("project is missing before the type")
    for label, text in (("client", client), ("project", project)):
        for w in text.split():
            if "-" in w or "_" in w:
                issues.append(f"{label} '{w}' looks like a slug; use words with spaces")
            elif w[0].islower() and w not in SMALL_WORDS:
                issues.append(f"{label} word '{w}' should start with a capital letter")
    return issues


def stamp(path):
    return datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%m.%d.%Y %H:%M")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def comparison(existing, new):
    """Report for the user: the current file on the shared drive versus the file about to replace it."""
    out = [f"A file named {os.path.basename(existing)} already exists in this folder.",
           f"Current (shared drive): modified {stamp(existing)}, {os.path.getsize(existing):,} bytes",
           f"New (to replace it):  {os.path.getsize(new):,} bytes"]
    old_t, new_t = lint_text(existing), lint_text(new)
    if old_t is None or new_t is None:
        out.append("No text comparison for this file type; only the date and size above are available.")
        return out
    old_l = [l.rstrip() for l in old_t.splitlines() if l.strip()]
    new_l = [l.rstrip() for l in new_t.splitlines() if l.strip()]
    diff = [d for d in difflib.unified_diff(old_l, new_l, "current", "new", n=0, lineterm="")
            if not d.startswith(("---", "+++", "@@"))]
    removed = sum(1 for d in diff if d.startswith("-"))
    added = sum(1 for d in diff if d.startswith("+"))
    if not diff:
        out.append("The text is identical; only formatting or embedded images could differ.")
        return out
    out.append(f"Text changes: {removed} line(s) in the current file would be removed, {added} added. "
               "Removed lines (-) may be someone else's edits.")
    out.extend(diff[:MAX_DIFF_LINES])
    if len(diff) > MAX_DIFF_LINES:
        out.append(f"... {len(diff) - MAX_DIFF_LINES} more changed line(s) not shown")
    return out


def lint_text(src):
    ext = os.path.splitext(src)[1].lower()
    try:
        if ext == ".docx":
            return docx_text(src)
        if ext in (".md", ".txt"):
            with open(src, encoding="utf-8", errors="replace") as f:
                return f.read()
    except Exception as e:
        print(f"WARN could not read {os.path.basename(src)} for linting: {e}", file=sys.stderr)
    return None


def cmd_place(a):
    root = need_root()
    if not root:
        return 5
    if not os.path.isfile(a.src):
        print(f"Source file not found: {a.src}", file=sys.stderr)
        return 1
    name = a.name or os.path.basename(a.src)
    if not name or name != os.path.basename(name) or name in (".", ".."):
        print("--name must be a plain file name, not a path.", file=sys.stderr)
        return 4
    root_real = os.path.realpath(os.path.expanduser(root))
    dest = os.path.expanduser(a.dest_dir)
    dest_real = os.path.realpath(dest if os.path.isabs(dest) else os.path.join(root_real, dest))
    if not inside(dest_real, root_real):
        print("That folder is outside the Clients folder, so nothing was copied.", file=sys.stderr)
        return 4
    exists = os.path.isdir(dest_real)
    if os.path.exists(dest_real) and not exists:
        print(f"That path is a file, not a folder: {dest_real}", file=sys.stderr)
        return 3
    if not exists and not a.create_dir:
        print(f"Folder does not exist: {dest_real}. Ask the user before creating it, then rerun with --create-dir.",
              file=sys.stderr)
        return 3

    text = lint_text(a.src)
    if text is None and os.path.splitext(a.src)[1].lower() in (".docx", ".md", ".txt"):
        print(f"BLOCKED: could not read {os.path.basename(a.src)} to scan it for secrets; rebuild it, "
              "nothing was copied.", file=sys.stderr)
        return 2
    if text is not None:
        secrets = scan_secrets(text)
        if secrets:
            lines = ", ".join(f"line {n}" for n, _, _ in secrets[:10])
            print(f"BLOCKED: suspected secret in {os.path.basename(a.src)} ({lines}). Remove it and rebuild; "
                  "nothing was copied.", file=sys.stderr)
            return 2
        for issue in voice_issues(text)[:20]:
            print(f"WARN voice {issue}", file=sys.stderr)
        ws = atlas_config.workspace()
        if a.slug and ws and os.path.isdir(ws):
            for w in guard_internal.check(text, a.slug, ws):
                print(f"WARN {w}", file=sys.stderr)

    for issue in name_issues(name):
        print(f"WARN name {issue} (standards/doc-naming.md)", file=sys.stderr)
    final = os.path.join(dest_real, name)
    if os.path.exists(final):
        if os.path.isfile(final) and sha(final) == sha(a.src):
            print("The file on the shared drive is already identical; nothing written.", file=sys.stderr)
            print(final)
            return 0
        if not a.replace:
            print("\n".join(comparison(final, a.src)))
            print("Nothing was written. Show this to the user; rerun with --replace only after they approve.",
                  file=sys.stderr)
            return 6
        print(f"WARN replacing the existing file (was modified {stamp(final)})", file=sys.stderr)
    elif not exists:
        os.makedirs(dest_real)
    shutil.copy2(a.src, final)
    print(final)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False, description="Atlas shared drive deliverables")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find", allow_abbrev=False)
    f.add_argument("--client", required=True)
    f.add_argument("--query", default="")
    f.add_argument("--json", action="store_true")
    p = sub.add_parser("place", allow_abbrev=False)
    p.add_argument("--src", required=True)
    p.add_argument("--dest-dir", required=True)
    p.add_argument("--name")
    p.add_argument("--slug")
    p.add_argument("--create-dir", action="store_true")
    p.add_argument("--replace", action="store_true")
    a = ap.parse_args(argv)
    return {"find": cmd_find, "place": cmd_place}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
