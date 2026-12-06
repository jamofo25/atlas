#!/usr/bin/env python3
"""Flags client-facing text that repeats a client's internal.md verbatim. Warn only, never blocks.

check(text, client_slug, workspace) -> list of warning strings. A hit is either a sentence
of 6 or more words, or any run of 8 or more consecutive words, that also appears in
<workspace>/clients/<slug>/internal.md. Matching ignores case, punctuation and whitespace.

Also used by hook_lint_outputs: slug_from_path() derives the client from clients/<slug>/ in a
file path, and slugs_in_text() finds clients named in a draft body using clients/roster.md
(slug column plus the client name and aliases). If the roster cannot be read, every client
with an internal.md is checked.

CLI for testing: guard_internal.py --client SLUG FILE"""
import argparse, glob, os, re, sys

SENT_MIN = 6
WINDOW = 8
PATH_RE = re.compile(r"(?:^|/)clients/([^/]+)/")


def norm_words(text):
    return re.sub(r"[^a-z0-9']+", " ", text.lower().replace("’", "'")).split()


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def slug_from_path(path):
    m = PATH_RE.search((path or "").replace("\\", "/"))
    if not m or m.group(1).startswith("_"):
        return None
    return m.group(1)


def _excerpt(words, limit=14):
    s = " ".join(words[:limit])
    return s + (" ..." if len(words) > limit else "")


def check(text, client_slug, workspace):
    if not text or not client_slug or not workspace:
        return []
    internal = read(os.path.join(workspace, "clients", client_slug, "internal.md"))
    iw = norm_words(internal)
    if not iw:
        return []
    padded = " " + " ".join(iw) + " "
    grams = {tuple(iw[i:i + WINDOW]) for i in range(len(iw) - WINDOW + 1)}
    warnings, covered = [], []

    tw = norm_words(text)
    flags = [False] * len(tw)
    for i in range(len(tw) - WINDOW + 1):
        if tuple(tw[i:i + WINDOW]) in grams:
            for j in range(i, i + WINDOW):
                flags[j] = True
    i = 0
    while i < len(tw):
        if flags[i]:
            j = i
            while j < len(tw) and flags[j]:
                j += 1
            run = tw[i:j]
            covered.append(" " + " ".join(run) + " ")
            warnings.append(f"INTERNAL OVERLAP clients/{client_slug}/internal.md ({len(run)} words): '{_excerpt(run)}'")
            i = j
        else:
            i += 1

    for sent in re.split(r"[.!?\n]+", text):
        sw = norm_words(sent)
        if len(sw) < SENT_MIN:
            continue
        s = " " + " ".join(sw) + " "
        if s in padded and not any(s in c for c in covered):
            warnings.append(f"INTERNAL OVERLAP clients/{client_slug}/internal.md (sentence): '{_excerpt(sw)}'")
    return warnings


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def roster_terms(workspace):
    """Return {slug: [names and aliases]} read loosely from clients/roster.md, or None."""
    text = read(os.path.join(workspace, "clients", "roster.md"))
    if not text:
        return None
    out, header = {}, None
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = _cells(line)
        if all(re.fullmatch(r":?-{2,}:?", c) or not c for c in cells):
            continue
        if header is None:
            header = [c.lower() for c in cells]
            continue
        slug = None
        if any("slug" in h for h in header):
            idx = next(k for k, h in enumerate(header) if "slug" in h)
            slug = cells[idx] if idx < len(cells) else None
        if not slug:
            slug = next((c for c in cells if c and os.path.isdir(os.path.join(workspace, "clients", c))), None)
        if not slug:
            continue
        terms = []
        for k, c in enumerate(cells):
            if c == slug or k >= len(header) or any(w in header[k] for w in ("slug", "core", "status")):
                continue
            terms += [t.strip() for t in re.split(r"[,;/]", c) if len(t.strip()) >= 2]
        out[slug] = terms
    return out or None


def _term_in(term, body):
    # Short all-caps aliases (for example a three-letter client code) match case-sensitively; everything else ignores case.
    flags = 0 if (term.isupper() and len(term) <= 4) else re.I
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", body, flags) is not None


def all_slugs(workspace):
    return sorted(os.path.basename(os.path.dirname(p)) for p in
                  glob.glob(os.path.join(workspace, "clients", "*", "internal.md"))
                  if not os.path.basename(os.path.dirname(p)).startswith("_"))


def slugs_in_text(text, workspace):
    terms = roster_terms(workspace)
    if terms is None:
        return all_slugs(workspace)
    found = []
    for slug, names in terms.items():
        if any(_term_in(n, text) for n in names + [slug]):
            found.append(slug)
    return found


def check_draft(text, workspace):
    out = []
    for slug in slugs_in_text(text, workspace):
        out += check(text, slug, workspace)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--client", required=True)
    ap.add_argument("--workspace")
    ap.add_argument("file")
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import atlas_config
    ws = a.workspace or atlas_config.workspace()
    text = sys.stdin.read() if a.file == "-" else read(a.file)
    for w in check(text, a.client, ws):
        print(w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
