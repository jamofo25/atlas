#!/usr/bin/env python3
"""Atlas health check. Prints a markdown table (Check | Result | Fix), or JSON with --json.

Results are PASS, FAIL or WARN. Always exits 0. Never prints environment variable values.
Checks: the NetSuite SuiteCloud plugin, Word, git and gh for technical profiles, config, workspace, profile and required fields, team/roles.md, your role and identity (signed-in account), client slugs, repos folder, clients folder, tools on
PATH (python3, node, perl, soffice, pdftoppm), vendored jszip, vendored openpyxl, hooks.json, API-key env vars blank,
and sync conflict copies anywhere in the workspace (one FAIL row per file)."""
import argparse, json, os, re, shutil, socket, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402

PLUGIN_ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "node_modules"}
SOFFICE_FALLBACK = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
# Overridable for tests
APPS_DIR = os.environ.get("ATLAS_APPS_DIR", "/Applications")
# Where installed plugins' manifests live: desktop app (directory and uploaded plugins) and CLI cache.
# ATLAS_PLUGIN_DIRS (os.pathsep-separated glob patterns ending in plugin.json) replaces them in tests.
PLUGIN_GLOBS = [g for g in os.environ.get("ATLAS_PLUGIN_DIRS", "").split(os.pathsep) if g] or [
    os.path.expanduser("~/Library/Application Support/Claude/local-agent-mode-sessions/*/*/rpm/*/.claude-plugin/plugin.json"),
    os.path.expanduser("~/.claude/plugins/cache/*/*/.claude-plugin/plugin.json"),
    os.path.expanduser("~/.claude/plugins/cache/*/*/*/.claude-plugin/plugin.json"),
]
SUITECLOUD_NAME = "netsuite-suitecloud"
SUITECLOUD_FIX = ("In Claude, open Customize > Plugins > Browse, find NetSuite SuiteCloud (Oracle NetSuite), "
                  "and install it. Then start a new session")


def _first_line(cmd):
    """First line of a command's combined output, or None when it is missing, fails or times out.
    On macOS /usr/bin/java is a stub that exits nonzero with no JDK installed, so exit status matters."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    out = (p.stdout or p.stderr or "").strip().splitlines()
    return out[0] if out else ""


def suitecloud_cli_rows():
    """SuiteCloud (SDF) CLI and the Java it needs. WARN, not FAIL: only people who deploy need them."""
    rows = []
    sc = shutil.which("suitecloud")
    ver = _first_line([sc, "--version"]) if sc else None
    rows.append(row("SuiteCloud CLI", "PASS") if ver is not None else
                row("SuiteCloud CLI", "WARN", "Run setup to install it, or: npm install -g @oracle/suitecloud-cli"))
    jv = _first_line(["java", "-version"]) if shutil.which("java") else None
    rows.append(row("Java for SuiteCloud", "PASS") if jv is not None else
                row("Java for SuiteCloud", "WARN", "Run setup to install it, or: brew install openjdk@21 (then the symlink step Homebrew prints)"))
    return rows


def bounded(fn, *args, seconds=5):
    """Run a filesystem probe on a helper thread. Returns (done, value); done is False when it did not
    finish in time. Reading ~/Library/CloudStorage can block while macOS waits on a file-access prompt."""
    import threading
    box = {}

    def work():
        try:
            box["v"] = fn(*args)
        except Exception:
            box["v"] = None

    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(seconds)
    return (not t.is_alive()), box.get("v")


def suitecloud_plugin():
    """True when an installed plugin manifest is named netsuite-suitecloud."""
    import glob
    for pattern in PLUGIN_GLOBS:
        for path in glob.glob(pattern):
            try:
                with open(path) as f:
                    if json.load(f).get("name") == SUITECLOUD_NAME:
                        return True
            except (OSError, ValueError, AttributeError):
                continue
    return False


def prerequisite_rows(profile):
    rows = []
    done, found = bounded(suitecloud_plugin)
    if not done:
        rows.append(row("NetSuite SuiteCloud plugin", "WARN", "Checking installed plugins timed out; " + SUITECLOUD_FIX))
    else:
        rows.append(row("NetSuite SuiteCloud plugin", "PASS") if found else row("NetSuite SuiteCloud plugin", "FAIL", SUITECLOUD_FIX))
    office = os.path.isdir(os.path.join(APPS_DIR, "Microsoft Word.app")) or bool(shutil.which("soffice") or shutil.which("libreoffice"))
    rows.append(row("Word processor", "PASS") if office
                else row("Word processor", "WARN", "Install Word or LibreOffice to open the documents Atlas builds"))
    if profile and profile.get("technical") is True:
        for tool, fix in (("git", "Install Xcode Command Line Tools (xcode-select --install)"),
                          ("gh", "Install the GitHub CLI (brew install gh), then run gh auth login")):
            rows.append(row(f"{tool} available", "PASS") if shutil.which(tool) else row(f"{tool} available", "WARN", fix))
    return rows


def row(check, result, fix=""):
    return {"check": check, "result": result, "fix": fix}


def conflict_regex():
    hosts = {socket.gethostname(), socket.gethostname().split(".")[0], os.environ.get("COMPUTERNAME", "")}
    hosts = [h for h in hosts if h]
    pats = [r".+ \(\d+\)(\.[^./]+)?$", r".*conflicted copy.*"]
    for h in hosts:
        pats.append(r".+-" + re.escape(h) + r"(-\d+)?\.[^./]+$")
    return re.compile("|".join("(?:%s)" % p for p in pats), re.I)


def find_conflicts(ws):
    rx = conflict_regex()
    found = []
    for dirpath, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if rx.match(f):
                found.append(os.path.relpath(os.path.join(dirpath, f), ws))
    return sorted(found)


def find_possible_conflicts(ws, known):
    """Another Mac's conflict copy is <name>-<ComputerName>.<ext> next to <name>.<ext>.
    Flag any such sibling (WARN, since a legitimate file can share the pattern)."""
    found = []
    for dirpath, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        names = set(files)
        for f in files:
            stem, ext = os.path.splitext(f)
            for other in names:
                ostem, oext = os.path.splitext(other)
                if other != f and oext == ext and ostem.startswith(stem + "-") and not ostem.startswith("_"):
                    rel = os.path.relpath(os.path.join(dirpath, other), ws)
                    if rel not in known:
                        found.append(rel)
    return sorted(set(found))


def vendored_openpyxl_ok():
    """True when scripts/vendor/openpyxl imports from the vendored folder (checked in a clean subprocess)."""
    vendor = os.path.join(PLUGIN_ROOT, "scripts", "vendor")
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import openpyxl, os; "
            "sys.exit(0 if os.path.realpath(openpyxl.__file__).startswith(os.path.realpath(sys.argv[1])) else 1)")
    try:
        return subprocess.run([sys.executable, "-I", "-c", code, vendor], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def run_checks():
    rows = []
    cfg = atlas_config.load_config()
    if cfg is None:
        rows.append(row("Config file", "FAIL", f"Run setup to create {atlas_config.config_path()}"))
    else:
        rows.append(row("Config file", "PASS"))

    ws = atlas_config.workspace()
    if not ws or not os.path.isdir(ws):
        rows.append(row("Workspace folder", "FAIL", "Set the workspace path in setup and make sure the shared folder is synced"))
        ws = None
    else:
        rows.append(row("Workspace folder", "PASS"))
        missing = [n for n, p in (("CLAUDE.md", "CLAUDE.md"), ("standards/", "standards")) if not os.path.exists(os.path.join(ws, p))]
        rows.append(row("Workspace contents", "FAIL", "Missing " + ", ".join(missing) + "; run init_workspace or wait for the folder to sync")
                    if missing else row("Workspace contents", "PASS"))
        rows.append(row("roles.md present", "PASS") if os.path.isfile(os.path.join(ws, atlas_config.ROLES_FILE))
                    else row("roles.md present", "FAIL", "team/roles.md is missing from the workspace; ask a lead to restore it (only leads edit it, in SharePoint)"))

    profile = {}
    ppath = atlas_config.profile_path()
    if not ppath or not os.path.isfile(ppath):
        rows.append(row("Profile file", "FAIL", "Create your profile at team/<you>.md in the workspace and rerun setup"))
    else:
        profile = atlas_config.effective_profile()
        rows.append(row("Profile file", "PASS"))
        miss = atlas_config.missing_fields(profile)
        rows.append(row("Profile fields", "FAIL", "Fill in: " + ", ".join(miss)) if miss else row("Profile fields", "PASS"))
        src = str(profile.get("role_source") or "")
        if src.startswith("team/roles.md"):
            rows.append(row("Role", "PASS", f"{profile.get('role')} (from team/roles.md)"))
        elif src.startswith("capped"):
            rows.append(row("Role", "WARN", "Atlas can't verify who you are, so it treats you as a consultant; sign in to Claude Code with your Zypheryon account"))
        else:
            rows.append(row("Role", "WARN", "Not in team/roles.md; ask a lead to add you (Atlas treats you as a consultant)"))
        acct = atlas_config.account_email()
        in_roles = bool(acct) and any(r["email"].strip().lower() == acct for r in atlas_config.load_roles())
        if not acct:
            rows.append(row("Identity", "FAIL", f"Can't read the signed-in account from {atlas_config.claude_json_path()}; "
                            "sign in to Claude Code with your Zypheryon account"))
        elif profile.get("identity_warning"):
            rows.append(row("Identity", "WARN", profile["identity_warning"] + "; fix the email in your profile"))
        elif not in_roles:
            rows.append(row("Identity", "WARN", f"Signed-in account {acct} isn't in team/roles.md; ask a lead to add that email"))
        else:
            rows.append(row("Identity", "PASS", acct))
        slugs = profile.get("clients")
        if profile.get("role") == atlas_config.ADMIN_ROLE and not slugs:
            rows.append(row("Profile client slugs", "PASS", "admin: no clients needed"))
        elif ws and isinstance(slugs, list):
            gone = [s for s in slugs if not os.path.isdir(os.path.join(ws, "clients", s))]
            rows.append(row("Profile client slugs", "FAIL", "No folder under clients/ for: " + ", ".join(gone) +
                            ". Fix the slug or run the new-client skill") if gone else row("Profile client slugs", "PASS"))

    rd = atlas_config.repos_dir()
    rows.append(row("Repos folder", "PASS") if os.path.isdir(rd) else
                row("Repos folder", "WARN", f"{rd} does not exist; default clone folder, repos can live anywhere, only needed for code work"))

    rows.extend(prerequisite_rows(profile))

    cr = atlas_config.clients_root()
    if not cr:
        rows.append(row("Clients folder", "WARN", "Not configured; run setup with the path of your shared Clients folder (needed to file deliverables)"))
    elif os.path.isdir(cr):
        rows.append(row("Clients folder", "PASS"))
    else:
        rows.append(row("Clients folder", "FAIL", "Sync General > Clients from SharePoint, then rerun setup"))

    for tool, level, fix in (("python3", "FAIL", "Install Python 3"), ("node", "FAIL", "Install Node.js"),
                             ("perl", "FAIL", "Install Xcode Command Line Tools (the Forge needs Perl)"),
                             ("soffice", "WARN", "Install LibreOffice to render and check documents"),
                             ("pdftoppm", "WARN", "Install poppler to render document pages")):
        ok = shutil.which(tool) or (tool == "soffice" and os.path.exists(SOFFICE_FALLBACK))
        rows.append(row(f"{tool} available", "PASS") if ok else row(f"{tool} available", level, fix))

    rows.extend(suitecloud_cli_rows())

    rows.append(row("lib/docx jszip", "PASS") if os.path.isdir(os.path.join(PLUGIN_ROOT, "lib", "docx", "vendor", "jszip"))
                else row("lib/docx jszip", "FAIL", "Reinstall the plugin; lib/docx/vendor holds the docx dependencies"))
    rows.append(row("openpyxl (vendored)", "PASS") if vendored_openpyxl_ok()
                else row("openpyxl (vendored)", "FAIL", "Reinstall the plugin; scripts/vendor is missing"))
    rows.append(row("hooks.json", "PASS") if os.path.isfile(os.path.join(PLUGIN_ROOT, "hooks", "hooks.json"))
                else row("hooks.json", "FAIL", "Reinstall the plugin; safety hooks are missing"))

    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        rows.append(row(f"{var} blank", "FAIL", f"Unset {var}; Atlas must run on the Zypheryon Claude plan")
                    if os.environ.get(var, "").strip() else row(f"{var} blank", "PASS"))

    # --- Config bundle integrity ---
    try:
        import config_integrity
        integrity = config_integrity.check_integrity(ws)
        if integrity["bundle_found"]:
            if integrity["ok"] and not integrity["soft"]:
                rows.append(row("Config integrity", "PASS"))
            else:
                for item in integrity["hard"]:
                    rows.append(row(f"Config integrity: {item}", "FAIL", "Run /setup to restore approved configuration"))
                for item in integrity["soft"]:
                    rows.append(row(f"Config warning: {item}", "WARN", "Run /setup to update, or contact your admin"))
        else:
            rows.append(row("Config bundle", "WARN", "No atlas-config.json found; ask your admin for the latest bundle"))
    except ImportError:
        pass

    if ws:
        copies = find_conflicts(ws)
        if copies:
            for c in copies:
                rows.append(row(f"Conflict copy: {c}", "FAIL", "Compare with the original, merge, delete the copy"))
        maybe = find_possible_conflicts(ws, set(copies))
        for c in maybe:
            rows.append(row(f"Possible conflict copy: {c}", "WARN",
                            "If this is a sync copy from another computer, merge it into the original and delete it"))
        if not copies and not maybe:
            rows.append(row("Sync conflict copies", "PASS"))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rows = run_checks()
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        print("| Check | Result | Fix |")
        print("|---|---|---|")
        for r in rows:
            print("| {} | {} | {} |".format(r["check"].replace("|", "/"), r["result"], r["fix"].replace("|", "/")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
