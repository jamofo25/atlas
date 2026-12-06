#!/usr/bin/env python3
"""Atlas config and profile access. Stdlib only.

This module is the one place the personal-home folder name lives for Python.
ATLAS_HOME defaults to ~/.atlas and can be moved with the ATLAS_HOME env var.

  config.json   {"workspace": ..., "profile": "team/<slug>.md", "repos_dir": ..., "clients_root": ..., "own_account": ...}
  profile       frontmatter of <workspace>/<config.profile>: flat `key: value` lines,
                `[a, b]` lists, inline `# comments` stripped, yes/no read as booleans.

CLI:
  atlas_config.py show
      Prints JSON {config, profile, missing, role_source, clients_root, account_email,
      identity_warning}. `profile` is the effective profile: role, technical and architect come
      from team/roles.md (lead-controlled) for the signed-in Claude account, never from the
      profile file. missing lists required profile fields that are absent or blank (clients is
      not required when the role is admin).
  atlas_config.py init --workspace PATH --profile team/x.md [--repos-dir PATH] [--clients-root PATH]
      Writes config.json (creates the folders, keeps any other keys already there)."""
import argparse, json, os, re, sys

REQUIRED_FIELDS = ("name", "email", "clients")
ROLES_FILE = os.path.join("team", "roles.md")
DEFAULT_ROLE_SOURCE = "default: signed-in account not in team/roles.md"
CAPPED_ROLE_SOURCE = "capped: signed-in account unknown"
ADMIN_ROLE = "admin"   # internal admin: consultant-level gates, no clients required
TRUE_WORDS ={"yes", "y", "true", "1", "x"}


def atlas_home():
    return os.path.expanduser(os.environ.get("ATLAS_HOME") or "~/.atlas")


def config_path():
    return os.path.join(atlas_home(), "config.json")


def claude_json_path():
    """The Claude Code account file (~/.claude.json), or $ATLAS_CLAUDE_JSON (tests)."""
    return os.path.expanduser(os.environ.get("ATLAS_CLAUDE_JSON") or "~/.claude.json")


def account_email():
    """Lowercase email of the signed-in Claude account (oauthAccount.emailAddress), or None."""
    try:
        with open(claude_json_path(), encoding="utf-8") as f:
            data = json.load(f)
        email = data["oauthAccount"]["emailAddress"]
    except Exception:
        return None
    if isinstance(email, str) and "@" in email:
        return email.strip().lower()
    return None


def state_dir():
    return os.path.join(atlas_home(), "state")


def load_config():
    """Return the config dict, or None when missing or unreadable."""
    try:
        with open(config_path(), encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def workspace():
    """Workspace folder: config 'workspace', else $CLAUDE_PROJECT_DIR, else None."""
    cfg = load_config() or {}
    ws = cfg.get("workspace") or os.environ.get("CLAUDE_PROJECT_DIR")
    return os.path.expanduser(ws) if ws else None


def repos_dir():
    cfg = load_config() or {}
    return os.path.expanduser(cfg.get("repos_dir") or "~/Repos")


def clients_root():
    """Local synced path of the shared Clients folder (config 'clients_root'), or None."""
    cfg = load_config() or {}
    cr = cfg.get("clients_root")
    return os.path.expanduser(cr) if isinstance(cr, str) and cr.strip() else None


def _strip_comment(value):
    return re.sub(r"\s+#.*$", "", value).strip()


def _convert(value):
    value = _strip_comment(value)
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        return [_unquote(p.strip()) for p in inner.split(",") if p.strip()] if inner else []
    low = value.lower()
    if low in ("yes", "true"):
        return True
    if low in ("no", "false"):
        return False
    return _unquote(value)


def _unquote(v):
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def parse_frontmatter(text):
    """Parse a leading --- block of flat key: value lines into a dict."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        if m:
            out[m.group(1)] = _convert(m.group(2))
    return out


def profile_path():
    cfg = load_config() or {}
    ws, rel = workspace(), cfg.get("profile")
    if not ws or not rel:
        return None
    return os.path.join(ws, rel)


def load_profile():
    """Return the profile dict from the frontmatter, or {} when missing."""
    p = profile_path()
    if not p:
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            return parse_frontmatter(f.read())
    except Exception:
        return {}


def _cells(line):
    parts = line.strip().strip("|").split("|")
    return [re.sub(r"[*`]", "", c).strip() for c in parts]


def _yes(value):
    return value.strip().lower() in TRUE_WORDS


def load_roles(ws=None):
    """Parse the roles table in <workspace>/team/roles.md.

    Only a table whose header row has both a Name and an Email column is read (the legend table
    "Role | Can" and any other table are ignored). Columns are found by header name; extra columns
    are ignored. Returns a list of dicts {name, email, role, technical, architect} with yes/no read
    as booleans. A missing or unreadable file gives []."""
    ws = ws or workspace()
    if not ws:
        return []
    try:
        with open(os.path.join(ws, ROLES_FILE), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except Exception:
        return []
    keys = ("name", "email", "role", "technical", "architect")
    out = []
    in_block = False   # inside a run of pipe lines
    cols = None        # column map when that block is the roles table
    for line in lines:
        if not line.strip().startswith("|"):
            in_block, cols = False, None
            continue
        cells = _cells(line)
        if not in_block:
            in_block = True
            low = [c.lower() for c in cells]
            cols = {k: low.index(k) for k in keys if k in low} if ("name" in low and "email" in low) else None
            continue
        if cols is None:
            continue
        if all(re.fullmatch(r":?-{1,}:?", c) for c in cells if c) and any(cells):
            continue

        def cell(key):
            i = cols.get(key)
            return cells[i] if i is not None and i < len(cells) else ""

        if not cell("name") and not cell("email"):
            continue
        out.append({"name": cell("name"), "email": cell("email"),
                    "role": cell("role").lower() or "consultant",
                    "technical": _yes(cell("technical")), "architect": _yes(cell("architect"))})
    return out


def effective_profile():
    """The profile with role, technical and architect taken from team/roles.md.

    Roles follow the signed-in Claude account (account_email), never the profile file:
      account known    roles row with that email; else a row with a blank email and the profile
                       name; else consultant (technical and architect False).
      account unknown  the old lookup (profile email, then name) but capped: lead and pm become
                       consultant, technical and architect False, role_source "capped: ...".
    A profile email that differs from the account email is ignored and reported in
    identity_warning. Adds role_source and account_email. Returns {} when there is no profile."""
    profile = load_profile()
    if not profile:
        return {}
    rows = load_roles()
    acct = account_email()
    p_email = str(profile.get("email") or "").strip().lower()
    name = str(profile.get("name") or "").strip().lower()
    eff = dict(profile)
    eff["account_email"] = acct
    if acct:
        if p_email and p_email != acct:
            eff["identity_warning"] = f"profile email {profile.get('email')} doesn't match the signed-in account {acct}"
        hit = next((r for r in rows if r["email"].strip().lower() == acct), None)
        source = "team/roles.md (signed-in account)"
        if hit is None and name:
            hit = next((r for r in rows if not r["email"].strip() and r["name"].strip().lower() == name), None)
            source = "team/roles.md (name; no email on file)"
        if hit:
            eff.update(role=hit["role"], technical=hit["technical"], architect=hit["architect"], role_source=source)
        else:
            eff.update(role="consultant", technical=False, architect=False, role_source=DEFAULT_ROLE_SOURCE)
        return eff
    hit = None
    if p_email:
        hit = next((r for r in rows if r["email"].strip().lower() == p_email), None)
    if hit is None and name:
        hit = next((r for r in rows if r["name"].strip().lower() == name), None)
    role = hit["role"] if hit and hit["role"] in ("intern", "developer") else "consultant"
    eff.update(role=role, technical=False, architect=False, role_source=CAPPED_ROLE_SOURCE)
    return eff


def missing_fields(profile):
    """Required profile fields that are absent or blank. Role admin needs no clients."""
    required = [k for k in REQUIRED_FIELDS if not (k == "clients" and profile.get("role") == ADMIN_ROLE)]
    return [k for k in required if k not in profile or profile[k] in ("", None)]


def cmd_show(_args):
    profile = effective_profile()
    print(json.dumps({"config": load_config(), "profile": profile, "missing": missing_fields(profile),
                      "role_source": profile.get("role_source"), "clients_root": clients_root(),
                      "account_email": account_email(), "identity_warning": profile.get("identity_warning")}, indent=2))
    return 0


def cmd_init(args):
    cfg = load_config() or {}
    cfg["workspace"] = os.path.abspath(os.path.expanduser(args.workspace))
    cfg["profile"] = args.profile
    if args.repos_dir:
        cfg["repos_dir"] = os.path.abspath(os.path.expanduser(args.repos_dir))
    if args.clients_root:
        cfg["clients_root"] = os.path.abspath(os.path.expanduser(args.clients_root))
    if args.own_account:
        cfg["own_account"] = args.own_account.strip()
    if args.allowed_hosts:
        cfg["allowed_hosts"] = [h.strip() for h in args.allowed_hosts.split(",") if h.strip()]
    os.makedirs(state_dir(), exist_ok=True)
    os.makedirs(os.path.join(atlas_home(), "daily"), exist_ok=True)
    with open(config_path(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    print(f"wrote {config_path()}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Atlas config")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    p = sub.add_parser("init")
    p.add_argument("--workspace", required=True)
    p.add_argument("--profile", required=True)
    p.add_argument("--repos-dir")
    p.add_argument("--clients-root")
    p.add_argument("--own-account", help="Your company's production NetSuite account ID")
    p.add_argument("--allowed-hosts", help="Comma-separated hosts guard_network.py lets data go to "
                                           "(your Smartsheet, M365, GitHub, etc.)")
    args = ap.parse_args(argv)
    return {"show": cmd_show, "init": cmd_init}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
