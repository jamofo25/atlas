#!/usr/bin/env python3
"""Import an atlas-config.json bundle exported by Atlas Admin into the local config.

Usage:
    python3 import_config.py --file atlas-config.json [--workspace ~/Atlas\ Workspace]
    python3 import_config.py --url https://example.github.io/atlas/atlas-config.json [--workspace ~/Atlas\ Workspace]

What it does:
  1. Reads and validates the config bundle (SHA-256 integrity if present)
  2. Writes team roster entries into workspace/team/ profiles
  3. Applies guardrail settings to the local atlas config
  4. Reports what was applied

It never overwrites an existing profile's personal fields (phone, timezone, repos).
It never writes secrets or credentials.
"""
import argparse, hashlib, json, os, re, sys, urllib.request

PLUGIN_ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def load_bundle(args):
    if args.file:
        with open(os.path.expanduser(args.file)) as f:
            raw = f.read()
    elif args.url:
        req = urllib.request.Request(args.url, headers={"User-Agent": "atlas-import/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode()
    else:
        sys.exit("provide --file or --url")
    bundle = json.loads(raw)
    if "integrity" in bundle:
        body = json.dumps({k: v for k, v in bundle.items() if k != "integrity"}, sort_keys=True)
        actual = hashlib.sha256(body.encode()).hexdigest()
        if actual != bundle["integrity"]:
            sys.exit(f"integrity check failed: expected {bundle['integrity']}, got {actual}")
    return bundle


def apply_team(bundle, workspace):
    team_dir = os.path.join(workspace, "team")
    os.makedirs(team_dir, exist_ok=True)
    applied = []
    for member in bundle.get("team", []):
        s = slug(member.get("name", "unknown"))
        path = os.path.join(team_dir, f"{s}.md")
        if os.path.exists(path):
            applied.append(f"  skip {s}.md (exists)")
            continue
        role = member.get("role", "consultant")
        clients = ", ".join(member.get("clients", "").split(",")) if member.get("clients") else ""
        lines = [
            "---",
            f"name: {member.get('name', '')}",
            f"email: {member.get('email', '')}",
            f"role: {role}",
            f"clients: [{clients}]",
            f"timezone: America/Chicago",
            "---",
            "",
            f"# {member.get('name', '')}",
            "",
            f"Role: {role}",
            "",
        ]
        with open(path, "w") as f:
            f.write("\n".join(lines))
        applied.append(f"  created {s}.md")
    return applied


def apply_guardrails(bundle, config_path):
    config = {}
    if os.path.exists(config_path):
        with open(config_path) as f:
            config = json.load(f)
    guardrails = bundle.get("guardrails", {})
    if guardrails:
        config["guardrails"] = guardrails
    brand = bundle.get("brand", {})
    if brand:
        config["brand"] = brand
    integrations = bundle.get("integrations", {})
    if integrations:
        config["integrations"] = integrations
    config["bundle_version"] = bundle.get("version", 1)
    config["imported_at"] = bundle.get("exportedAt", "")
    os.makedirs(os.path.dirname(config_path), exist_ok=True)
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)
    return config_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", help="Path to atlas-config.json")
    ap.add_argument("--url", help="URL to fetch atlas-config.json from (e.g. GitHub Pages)")
    ap.add_argument("--workspace", default=os.path.expanduser("~/Atlas Workspace"), help="Workspace folder path")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)

    bundle = load_bundle(args)
    report = {"status": "ok", "team": [], "config": ""}

    team_lines = apply_team(bundle, args.workspace)
    report["team"] = team_lines

    config_path = os.path.expanduser("~/.atlas/config.json")
    apply_guardrails(bundle, config_path)
    report["config"] = config_path

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Imported config bundle (version {bundle.get('version', '?')})")
        print(f"Brand: {bundle.get('brand', {}).get('company', '?')}")
        print(f"Team ({len(bundle.get('team', []))} members):")
        for line in team_lines:
            print(line)
        print(f"Config written to {config_path}")
        guardrails = bundle.get("guardrails", {})
        active = []
        if guardrails.get("guardTools"):
            active.append("tool guard")
        if guardrails.get("guardNetwork", {}).get("enabled"):
            active.append("network guard")
        if guardrails.get("guardGit", {}).get("enabled"):
            active.append("git guard")
        if active:
            print(f"Active guardrails: {', '.join(active)}")


if __name__ == "__main__":
    main()
