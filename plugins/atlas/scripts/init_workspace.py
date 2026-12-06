#!/usr/bin/env python3
"""Seed a workspace folder from the plugin's workspace-template/.

Usage: init_workspace.py --workspace PATH
Copies every file from <plugin>/workspace-template/ into PATH only where it is missing.
Never overwrites. Prints the files copied and the files skipped."""
import argparse, os, shutil, sys

PLUGIN_ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def seed(workspace, template=None):
    template = template or os.path.join(PLUGIN_ROOT, "workspace-template")
    copied, skipped = [], []
    for dirpath, dirs, files in os.walk(template):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        rel_dir = os.path.relpath(dirpath, template)
        target_dir = workspace if rel_dir == "." else os.path.join(workspace, rel_dir)
        os.makedirs(target_dir, exist_ok=True)
        for f in sorted(files):
            if f == ".DS_Store" or f.startswith("~$"):  # Finder metadata, Office lock files
                continue
            rel = os.path.normpath(os.path.join(rel_dir, f))
            dst = os.path.join(workspace, rel)
            if os.path.exists(dst):
                skipped.append(rel)
            else:
                shutil.copy2(os.path.join(dirpath, f), dst)
                copied.append(rel)
    return copied, skipped


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.workspace))
    copied, skipped = seed(ws)
    print("Copied (%d):" % len(copied))
    for c in copied:
        print("  " + c)
    print("Skipped, already present (%d):" % len(skipped))
    for s in skipped:
        print("  " + s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
