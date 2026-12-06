#!/usr/bin/env python3
"""NetSuite access policy shared by guard_tools (connector) and guard_git (SuiteCloud CLI).

Who (team/roles.md, matched to the signed-in Claude account):
  lead            Zypheryon' own account (1234567, production) and sandbox accounts
  technical: yes  sandbox accounts only (developers); Zypheryon production is denied
  everyone else   denied
Client production accounts (authid names a "prod" token) allow SuiteCloud reads only, for everyone with
Atlas, role or not; every other command, and the connector, stays denied. Anything unidentifiable is denied.
How: reads run through the normal permission flow; every write, deploy or unknown tool asks first;
deletes are denied. Failures (no config, no roles, odd input) count as no access and deny.

The account is read from the connector (server) name, or from the SuiteCloud authid (the --authid
option, or defaultAuthId in the project's project.json). Name those so the account shows up:
  sandbox     contains the word "sandbox", or a token "sb" / "sb1" / "sb2" (1234567_SB1, acme-sb)
  Zypheryon       contains the token "1234567" or "zypheryon"
  client prod contains the token "prod", "production" or "prd" (acme-prod), and is not Zypheryon. A name that
              says both sandbox and prod is ambiguous and counts as unidentifiable
Tokens are the pieces left after splitting on anything that is not a letter or digit, so a bare
"SB" inside another word (WEBSTER, SBX) does not match."""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402

def _own_account():
    """Your company's production NetSuite account ID: $ATLAS_OWN_ACCOUNT, else config.json "own_account",
    else the 1234567 placeholder. Set it during setup."""
    env = os.environ.get("ATLAS_OWN_ACCOUNT")
    if env:
        return env.strip().lower()
    cfg = atlas_config.load_config() or {}
    return str(cfg.get("own_account") or "1234567").strip().lower()


ZYPHERYON_ACCOUNT = _own_account()

DELETE_WORDS = {"delete", "remove", "destroy", "purge", "drop"}
WRITE_WORDS = {"create", "update", "upsert", "set", "submit", "deploy", "upload", "transform", "attach",
               "import", "save", "add", "edit", "patch", "post", "approve", "activate", "enable",
               "disable", "write", "insert", "merge", "copy", "move", "rename", "send", "reset"}
RUNNER_WORDS = {"run", "execute", "exec", "call", "invoke"}
READ_WORDS = {"get", "list", "search", "query", "read", "describe", "fetch", "find", "lookup", "suiteql",
              "ql", "sql", "metadata", "report", "view", "show", "count", "select", "browse", "retrieve"}

SC_LOCAL = {"project:create", "project:package", "project:adddependencies", "--help", "-h", "help",
            "--version", "-v"}
SC_READ = {"project:validate", "object:list", "file:list", "object:import", "file:import"}
PROD_TOKENS = {"prod", "production", "prd"}
SC_SETUP = {"account:setup", "account:setup:ci", "account:savetoken", "account:ci", "account:manageauth"}


def tokens(text):
    return [t for t in re.split(r"[^a-z0-9]+", str(text).lower()) if t]


def classify_account(text):
    """'zypheryon', 'sandbox' or None for a connector name, authid or account label."""
    toks = tokens(text)
    prod = any(t in PROD_TOKENS for t in toks)
    if any(t == "sandbox" or re.fullmatch(r"sb\d*", t) for t in toks):
        return None if prod else "sandbox"
    if ZYPHERYON_ACCOUNT in toks or "zypheryon" in toks:
        return "zypheryon"
    return "client-prod" if prod else None


def access_level():
    """'lead', 'dev' (technical, sandbox only) or None. Any failure is None."""
    try:
        p = atlas_config.effective_profile()
    except Exception:
        return None
    if p.get("role") == "lead":
        return "lead"
    if p.get("technical") is True:
        return "dev"
    return None


def is_lead():
    return access_level() == "lead"


ZYPHERYON_PROD_DENY = ("Zypheryon production (1234567) is for leads only. Developers can use sandbox accounts; "
                   "ask a lead for production.")


def tool_kind(tool):
    """'delete', 'write', 'read' or 'unknown' from a connector tool name (camelCase or snake_case)."""
    words = set(tokens(re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", tool)))
    if words & DELETE_WORDS:
        return "delete"
    if words & WRITE_WORDS:
        return "write"
    if words & READ_WORDS:
        return "read"
    if words & RUNNER_WORDS:
        return "write"
    return "unknown"


def label(kind):
    return "Zypheryon production" if kind == "zypheryon" else "a client production account" if kind == "client-prod" else "a sandbox"


def mcp_decision(server, tool):
    """(decision, reason) for a connector whose server or tool name mentions NetSuite.
    decision is 'deny', 'ask' or None (normal permission flow)."""
    level = access_level()
    if not level:
        return "deny", ("NetSuite through Atlas is limited to leads and the technical team (team/roles.md). "
                        "Ask a lead, or log a dev ticket.")
    acct = classify_account(server)
    if not acct:
        return "deny", ("Atlas can't tell which NetSuite account this connector uses. Only Zypheryon (1234567) "
                        "and sandbox accounts are allowed: name the connector with the account ID, zypheryon, "
                        "or sandbox / _SB1. Client production accounts stay blocked on the connector.")
    if acct == "client-prod":
        return "deny", ("The NetSuite connector is not allowed on client production accounts. Only SuiteCloud "
                        "reads are (object:import, file:import and the other read commands).")
    if acct == "zypheryon" and level != "lead":
        return "deny", ZYPHERYON_PROD_DENY
    kind = tool_kind(tool)
    if kind == "delete":
        return "deny", "Atlas does not delete NetSuite records or configuration. Do it in NetSuite."
    if kind == "read":
        return None, ""
    extra = " This is the Zypheryon production account." if acct == "zypheryon" else ""
    return "ask", f"NetSuite write on {label(acct)} ({tool}). Confirm the change before it runs.{extra}"


def _flag_value(args, names):
    for i, a in enumerate(args):
        for n in names:
            if a == n and i + 1 < len(args):
                return args[i + 1]
            if a.startswith(n + "="):
                return a[len(n) + 1:]
    return ""


def _project_authid(cwd, args):
    base = _flag_value(args, ("--project", "-p")) or cwd or "."
    base = os.path.abspath(os.path.join(cwd or ".", base))
    for _ in range(4):
        path = os.path.join(base, "project.json")
        if os.path.isfile(path):
            try:
                with open(path) as f:
                    return str(json.load(f).get("defaultAuthId") or "")
            except Exception:
                return ""
        parent = os.path.dirname(base)
        if parent == base:
            break
        base = parent
    return ""


def readme_deploy_block(cwd, args):
    """Reason when a whole-project deploy would upload solution READMEs to NetSuite, else ''."""
    base = os.path.abspath(os.path.join(cwd or ".", _flag_value(args, ("--project", "-p")) or "."))
    cabinets = [os.path.join(base, "FileCabinet"), os.path.join(base, "src", "FileCabinet")]
    try:
        cabinets += [os.path.join(base, d, "src", "FileCabinet") for d in sorted(os.listdir(base)) if not d.startswith((".", "node_modules"))]
    except OSError:
        pass
    for cab in cabinets:
        root = os.path.join(cab, "SuiteScripts", "Zypheryon")
        try:
            names = os.listdir(root)
        except OSError:
            continue
        if any(os.path.isfile(os.path.join(root, n, "README.md")) for n in names):
            return ("This project keeps solution READMEs in its File Cabinet, so a whole-project deploy would upload them to "
                    "NetSuite. Deploy from a scratch project instead: python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/zypheryon_scratch_sdf.py\" "
                    "build <repo> <solution> (the scratch skill runs it), then deploy from that folder.")
    return ""


def suitecloud_decision(args, cwd):
    """(decision, reason) for `suitecloud <args>`. decision is 'deny', 'ask' or 'allow'."""
    level = access_level()
    sub = next((a for a in args if not a.startswith("-") or a in SC_LOCAL), "")
    if not level:
        # No lead or technical role: the only thing allowed is a read on a client production authid.
        authid = _flag_value(args, ("--authid", "-a")) or _project_authid(cwd, args)
        if sub in SC_READ and authid and classify_account(authid) == "client-prod":
            return "allow", ""
        return "deny", ("suitecloud CLI is limited to leads and the technical team (team/roles.md), except reads on "
                        "a client production authid (named with prod). Ask a lead to deploy.")
    if sub in SC_LOCAL:
        return "allow", ""
    if sub in SC_SETUP:
        if sub == "account:manageauth" and any(a in ("--list", "-l", "--info") for a in args):
            return "allow", ""
        return "ask", f"SuiteCloud {sub} creates or changes an account connection. Confirm it, and name the authid with the account ID, zypheryon, or sandbox / sb."
    if sub == "project:deploy":
        why = readme_deploy_block(cwd, args)
        if why:
            return "deny", why
    authid = _flag_value(args, ("--authid", "-a")) or _project_authid(cwd, args)
    acct = classify_account(authid) if authid else None
    if not acct:
        return "deny", ("Atlas can't tell which NetSuite account this SuiteCloud command targets. Pass --authid, or set "
                        "defaultAuthId in project.json, to an authid naming Zypheryon (1234567 or zypheryon) or a sandbox "
                        "(sandbox, sb, _SB1), or a client production authid containing prod (acme-prod, reads only).")
    if acct == "client-prod":
        if sub in SC_READ:
            return "allow", ""
        return "deny", (f"SuiteCloud {sub or 'command'} is blocked on a client production account (authid {authid}). "
                        "Only reads are allowed there: " + ", ".join(sorted(SC_READ)) + ". "
                        "Deploy through a sandbox, then the release path.")
    if acct == "zypheryon" and level != "lead":
        return "deny", ZYPHERYON_PROD_DENY
    if sub in SC_READ:
        return "allow", ""
    extra = " This is the Zypheryon production account." if acct == "zypheryon" else ""
    return "ask", f"SuiteCloud {sub or 'command'} on {label(acct)} (authid {authid}). Confirm before it runs.{extra}"


def main(argv):
    """Tiny CLI for doctor and humans: netsuite_policy.py account <name> | tool <name> | lead."""
    if len(argv) >= 2 and argv[0] == "account":
        print(classify_account(argv[1]) or "none")
    elif len(argv) >= 2 and argv[0] == "tool":
        print(tool_kind(argv[1]))
    elif argv[:1] == ["lead"]:
        print(access_level() or "none")
    else:
        print("usage: netsuite_policy.py account <name> | tool <name> | lead", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
