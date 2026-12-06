#!/usr/bin/env python3
"""Rebrand Atlas from the shipped neutral names to your own. Stdlib only.

Atlas ships branded as a fictional company so nothing real is baked in:
  company     Meridian Consulting          (--company)
  short name  Meridian                     (--short)
  prefix      mrd   (script ids, CSS, ticket ids: MRD-####, mrd_ue_*.js)   (--prefix)
  folder      SuiteScripts/Meridian        (follows --short)
  org slug    meridian-consulting          (--org, GitHub org / domain slug)

  rebrand.py --company "Zypheryon Ltd" --short Zypheryon --prefix zy --org zypheryon [--dry-run] [--root PATH]

It rewrites text files and the inside of .docx/.xlsx/.pptx files, and renames files and folders whose
names carry the old prefix. Logos are placeholders: replace templates/meridian-logo.png (renamed to
<short>-logo.png), templates/branding/pptx/<short>-logo.png and templates/branding/word/media/image1.png
with your own, keeping the same pixel size. Run the tests afterwards. Commit first: it edits in place."""
import argparse, io, os, re, sys, zipfile

OLD = {"company": "Meridian Consulting", "short": "Meridian", "prefix": "mrd", "org": "meridian-consulting"}
TEXT = (".md", ".json", ".js", ".py", ".pl", ".sh", ".css", ".html", ".tsv", ".txt", ".xml", ".rels", ".ps1", ".svg", ".yml")
SKIP = ("/vendor", "/.git", "/node_modules", "/__pycache__")
L = r"(?<![A-Za-z])"


def rules(new):
    o = OLD
    return [
        (re.escape(o["company"] + " LLC"), new["company"] + " LLC"),
        (re.escape(o["company"].upper()), new["company"].upper()),
        (re.escape(o["company"]), new["company"]),
        (re.escape(o["org"]), new["org"]),
        (L + re.escape(o["short"]) + r"(?![a-z])", new["short"]),
        (L + re.escape(o["short"].upper()) + r"(?![A-Za-z])", new["short"].upper()),
        (L + re.escape(o["short"].lower()) + r"(?![a-z])", new["short"].lower()),
        (L + re.escape(o["prefix"].upper()) + r"(?![A-Za-z])", new["prefix"].upper()),
        (L + re.escape(o["prefix"]) + r"(?![a-z])", new["prefix"].lower()),
    ]


def apply(text, rs):
    for a, b in rs:
        text = re.sub(a, b, text)
    return text


def skipped(path):
    return any(s in path for s in SKIP)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--company", required=True)
    ap.add_argument("--short", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--org")
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{1,9}", a.prefix):
        sys.exit("prefix must be 2-10 letters/digits, starting with a letter")
    new = {"company": a.company, "short": a.short, "prefix": a.prefix,
           "org": a.org or re.sub(r"[^a-z0-9]+", "-", a.company.lower()).strip("-")}
    rs = rules(new)
    files = changed = renamed = 0
    for root, ds, fs in os.walk(a.root):
        ds[:] = [d for d in ds if not skipped(os.path.join(root, d))]
        for f in fs:
            p = os.path.join(root, f)
            if skipped(p):
                continue
            files += 1
            low = f.lower()
            try:
                if low.endswith((".docx", ".xlsx", ".pptx", ".dotx")):
                    zin = zipfile.ZipFile(p)
                    out = io.BytesIO()
                    zout = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED)
                    for i in zin.infolist():
                        d = zin.read(i.filename)
                        if i.filename.endswith((".xml", ".rels", ".txt", ".json")):
                            d = apply(d.decode("utf8"), rs).encode("utf8")
                        zout.writestr(i, d)
                    zout.close()
                    if out.getvalue() != open(p, "rb").read():
                        changed += 1
                        if not a.dry_run:
                            open(p, "wb").write(out.getvalue())
                elif low.endswith(TEXT):
                    t = open(p, encoding="utf8").read()
                    n = apply(t, rs)
                    if n != t:
                        changed += 1
                        if not a.dry_run:
                            open(p, "w", encoding="utf8").write(n)
            except (UnicodeDecodeError, zipfile.BadZipFile):
                continue
    for root, ds, fs in os.walk(a.root, topdown=False):
        if skipped(root):
            continue
        for nm in fs + ds:
            n = apply(nm, rs)
            if n != nm:
                renamed += 1
                if not a.dry_run:
                    os.rename(os.path.join(root, nm), os.path.join(root, n))
    print(f"{'would change' if a.dry_run else 'changed'} {changed} of {files} files, renamed {renamed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
