#!/usr/bin/env python3
"""PreToolUse hook for Bash. Asks before data leaves to a host outside an allowlist.

Nothing else in Atlas watches outbound network calls: the other guards stop writes into
protected paths, not reads or uploads going out. A command that sends data to a host is let
through here only when that host is on the allowlist (`standards/tools.md`'s own list of the
connectors and services Atlas is meant to talk to, recorded in config.json as "allowed_hosts" by
setup, or the ATLAS_ALLOWED_HOSTS env var, comma-separated, for tests and one-off overrides).
Everything else that looks like it is sending data out gets a permission prompt that names the
host, so a prompt-injected or mistaken command cannot leak files silently.

Commands judged: curl, wget (any invocation with a data-sending flag: -d/--data*, -F/--form,
-T/--upload-file, -I is a HEAD only and is not flagged); scp and rsync pushing a local path to a
remote host (user@host:path, or host:: for rsync daemon mode); ssh/sftp with a command/local
path argument (ssh running a remote command can itself exfiltrate data piped into it).
A plain GET with no payload (a download) is not flagged here; guard_workspace and guard_clients
already govern what a download may overwrite.

localhost, 127.0.0.1, ::1, and a bare hostname with no dot (often a local service name) are
treated as local and never flagged. Host matching is exact-or-subdomain (sub.example.com matches
an allowed example.com).

Output is the PreToolUse hookSpecificOutput JSON (permissionDecision ask); exit 0 always.
Malformed input, or no workspace configured, produces no output for non-matching commands but
still asks for an unmistakable exfiltration shape (scp/rsync push, curl/wget with a data flag)
since those are judged from the command alone."""
import json, os, re, sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402
from guard_clients import segments, peel  # noqa: E402

DATA_FLAGS = {
    "-d", "--data", "--data-ascii", "--data-binary", "--data-raw", "--data-urlencode",
    "-F", "--form", "--form-string", "-T", "--upload-file",
    "--post-data", "--post-file",  # wget
}
# Flags that take a following value which is never the URL (so it must not be mistaken for the
# host, as `-X POST` otherwise would be). Covers curl and wget; listing too many is harmless,
# missing one risks only a missed "ask", never a wrong host.
VALUE_FLAGS = DATA_FLAGS | {
    "-X", "--request", "-H", "--header", "-A", "--user-agent", "-e", "--referer",
    "-u", "--user", "-b", "--cookie", "-c", "--cookie-jar", "-o", "--output",
    "-D", "--dump-header", "--resolve", "-x", "--proxy", "-K", "--config",
    "--cacert", "--cert", "--key", "-w", "--write-out", "-m", "--max-time",
    "--connect-timeout", "--limit-rate", "-U", "--proxy-user", "--retry",
    "--interface", "--http-user", "--http-password", "--ftp-user", "--ftp-password",
    "-O", "--output-document", "-T", "--timeout", "--tries", "-P", "--directory-prefix",
    "--referer",
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0", ""}


def decision(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "ask",
                                             "permissionDecisionReason": reason}}))


def allowlist():
    env = os.environ.get("ATLAS_ALLOWED_HOSTS")
    if env is not None:
        return {h.strip().lower() for h in env.split(",") if h.strip()}
    cfg = atlas_config.load_config() or {}
    hosts = cfg.get("allowed_hosts")
    return {h.strip().lower() for h in hosts if isinstance(h, str) and h.strip()} if isinstance(hosts, list) else set()


def host_allowed(host, allowed):
    host = (host or "").lower()
    if not host or host in LOCAL_HOSTS or "." not in host:
        return True
    return any(host == h or host.endswith("." + h) for h in allowed)


def url_host(s):
    try:
        return urlparse(s if "//" in s else "//" + s).hostname
    except Exception:
        return None


def curl_wget_host(toks):
    """The host a curl/wget invocation talks to, and whether it carries a data-sending flag."""
    host, has_data = None, False
    i = 1
    while i < len(toks):
        t = toks[i]
        eq = t.split("=", 1) if t.startswith("--") and "=" in t else None
        flag = eq[0] if eq else t
        if flag in DATA_FLAGS:
            has_data = True
        if flag in VALUE_FLAGS and eq is None:
            i += 2  # skip this flag's separate-argument value, which is never the URL
            continue
        if not t.startswith("-") and host is None:
            host = url_host(t)
        i += 1
    return host, has_data


SCP_RSYNC_REMOTE = re.compile(r"^(?:[\w.-]+@)?([\w.-]+):(?!:)|^(?:rsync://)?([\w.-]+)::")
SCP_RSYNC_VALUE_FLAGS = {"-i", "-F", "-o", "-P", "-l", "-e", "--rsh", "--filter", "--include",
                         "--exclude", "--exclude-from", "--include-from", "--log-file", "--port"}


def scp_rsync_remote_host(toks):
    """The remote host, only when it is the destination (the push side). A remote named only as
    the source (pulling a file down) is a download, not data leaving us, so it is not flagged."""
    pos = []
    i = 1
    while i < len(toks):
        t = toks[i]
        if t in SCP_RSYNC_VALUE_FLAGS:
            i += 2
            continue
        if not t.startswith("-"):
            pos.append(t)
        i += 1
    if len(pos) < 2:
        return None
    m = SCP_RSYNC_REMOTE.match(pos[-1])
    return (m.group(1) or m.group(2)) if m else None


def judge(prog, toks):
    if prog in ("curl", "wget"):
        host, has_data = curl_wget_host(toks)
        if has_data and host:
            return host, f"This sends data to {host}."
        return None
    if prog in ("scp", "rsync"):
        host = scp_rsync_remote_host(toks)
        if host:
            return host, f"This sends files to {host}."
        return None
    if prog in ("ssh", "sftp"):
        # ssh/sftp with anything beyond host options can run a remote command or transfer,
        # which can itself move data out; ask whenever one is invoked with more than just a host.
        rest = [t for t in toks[1:] if not t.startswith("-")]
        if rest:
            host_tok = rest[0].split("@")[-1]
            if len(rest) > 1 or prog == "sftp":
                return host_tok, f"This opens {prog} to {host_tok}, which can run commands or move files."
        return None
    return None


def main():
    try:
        data = json.loads(sys.stdin.read())
        if not isinstance(data, dict) or data.get("tool_name") != "Bash":
            return 0
        command = (data.get("tool_input") or {}).get("command")
        if not isinstance(command, str) or not command.strip():
            return 0
    except Exception:
        return 0
    allowed = allowlist()
    for raw in segments(command):
        toks = peel(raw)
        if not toks:
            continue
        prog = os.path.basename(toks[0])
        hit = judge(prog, toks)
        if not hit:
            continue
        host, reason = hit
        if host_allowed(host, allowed):
            continue
        decision(f"{reason} {host} is not on the allowed-hosts list "
                 "(set during setup, or ATLAS_ALLOWED_HOSTS). Confirm this is where it should go.")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
