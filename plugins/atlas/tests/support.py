"""Shared test fixtures: a temp ATLAS_HOME, workspace and fake profile. No real user data."""
import json, os, tempfile

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
PROFILE = """---
name: Jane Doe
email: jane.doe@example.com
title: Senior Functional Consultant
role: consultant            # consultant | pm | lead | developer | intern
technical: no
phone: 214.555.0100
bookings_url: https://example.com/book
clients: [acme, globex]     # slugs
devpartner: no
---
Notes below the frontmatter.
"""
ROSTER = """# Client Roster

| Client | Aliases | Slug | Core | Status |
|---|---|---|---|---|
| Acme Industries | ACME, Acme Corp | acme | Yes | Active |
| Globex | GBX | globex | | Active |
"""
ACME_INTERNAL = """# Acme internal
- The sponsor privately told us the budget is capped at forty hours this quarter and no more.
- Short note here.
"""


ACCOUNT_EMAIL = "jane.doe@example.com"


def write_claude_json(world, email):
    """Write the fake ~/.claude.json the tests point ATLAS_CLAUDE_JSON at. email None = no account."""
    path = world[3]["ATLAS_CLAUDE_JSON"]
    data = {"oauthAccount": {"emailAddress": email}} if email else {}
    with open(path, "w") as f:
        json.dump(data, f)
    return path


def make_world(profile=PROFILE, repos_dir=None, account_email=ACCOUNT_EMAIL):
    """Create temp home + workspace. Returns (tmp, home, ws, env). The fake signed-in account is account_email."""
    tmp = tempfile.TemporaryDirectory()
    root = os.path.realpath(tmp.name)
    home, ws = os.path.join(root, "home"), os.path.join(root, "ws")
    os.makedirs(os.path.join(ws, "team"))
    os.makedirs(os.path.join(ws, "standards"))
    os.makedirs(os.path.join(ws, "clients", "acme"))
    os.makedirs(os.path.join(ws, "clients", "globex"))
    os.makedirs(home)
    with open(os.path.join(ws, "CLAUDE.md"), "w") as f:
        f.write("# Workspace\n")
    with open(os.path.join(ws, "team", "jane-doe.md"), "w") as f:
        f.write(profile)
    with open(os.path.join(ws, "clients", "roster.md"), "w") as f:
        f.write(ROSTER)
    with open(os.path.join(ws, "clients", "acme", "internal.md"), "w") as f:
        f.write(ACME_INTERNAL)
    with open(os.path.join(ws, "clients", "globex", "internal.md"), "w") as f:
        f.write("# Globex internal\n")
    cfg = {"workspace": ws, "profile": "team/jane-doe.md"}
    if repos_dir:
        cfg["repos_dir"] = repos_dir
    with open(os.path.join(home, "config.json"), "w") as f:
        json.dump(cfg, f)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_", "CLAUDE_PROJECT_DIR"))}
    env["ATLAS_HOME"] = home
    env["ATLAS_CLAUDE_JSON"] = os.path.join(root, "claude.json")
    # Never let a test probe the real /Applications or ~/Library/CloudStorage: macOS can block that read.
    for var, name in (("ATLAS_APPS_DIR", "Applications"), ("ATLAS_CLOUDSTORAGE", "CloudStorage")):
        env[var] = os.path.join(root, "empty-" + name)
        os.makedirs(env[var])
    # Same for installed plugins: never scan the real ~/Library or ~/.claude.
    env["ATLAS_PLUGIN_DIRS"] = os.path.join(root, "empty-plugins", "*", ".claude-plugin", "plugin.json")
    world = (tmp, home, ws, env)
    write_claude_json(world, account_email)
    return world


def add_clients_root(world, folders=("Acme Industries/Phase One/03 - Design", "Globex/Projects/Portal", "Initech")):
    """Create a fake synced Clients root next to the workspace and record it in the config. Returns its path."""
    tmp, home, ws, env = world
    root = os.path.join(os.path.dirname(ws), "Clients Library", "Clients")
    for f in folders:
        os.makedirs(os.path.join(root, *f.split("/")))
    cfg_path = os.path.join(home, "config.json")
    with open(cfg_path) as f:
        cfg = json.load(f)
    cfg["clients_root"] = root
    with open(cfg_path, "w") as f:
        json.dump(cfg, f)
    return root


ROLES_HEADER = "# Roles\n\n| Name | Email | Role | Technical | Architect |\n|---|---|---|---|---|\n"


def add_roles(world, rows):
    """Write team/roles.md in the workspace. rows: list of (name, email, role, technical, architect) strings."""
    ws = world[2]
    body = ROLES_HEADER + "".join("| %s | %s | %s | %s | %s |\n" % r for r in rows)
    with open(os.path.join(ws, "team", "roles.md"), "w") as f:
        f.write(body)
    return os.path.join(ws, "team", "roles.md")
