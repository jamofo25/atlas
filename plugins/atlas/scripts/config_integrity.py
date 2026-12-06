#!/usr/bin/env python3
"""Config integrity checker. Compares local plugin state against the admin bundle.

Called by doctor.py and by guard hooks at session start. Returns a dict:
  {"ok": bool, "hard": [...], "soft": [...]}

Hard divergences (hooks tampered, template locks removed) block generation skills.
Soft divergences (conventions changed, stale bundle) produce warnings only.

The bundle is atlas-bundle/atlas-config.json inside the workspace, or a standalone
atlas-config.json in the workspace root or state-shared folder."""
import hashlib, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_config  # noqa: E402

PLUGIN_ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS_FILE = os.path.join(PLUGIN_ROOT, "hooks", "hooks.json")
GUARD_SCRIPTS = [
    "guard_tools.py", "guard_git.py", "guard_network.py",
    "guard_auth.py", "guard_clients.py", "guard_workspace.py",
    "audit_log.py",
]
NON_OPTIONAL = {"guard_auth.py", "audit_log.py"}


def file_hash(path):
    """SHA-256 of a file, or None if missing."""
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def find_bundle_config(workspace):
    """Locate atlas-config.json in order of preference."""
    candidates = [
        os.path.join(workspace, "atlas-bundle", "atlas-config.json"),
        os.path.join(workspace, "atlas-config.json"),
    ]
    state_shared = os.path.join(workspace, "state-shared")
    if os.path.isdir(state_shared):
        candidates.append(os.path.join(state_shared, "atlas-config.json"))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def load_bundle(workspace):
    """Load and return the admin bundle config, or None."""
    path = find_bundle_config(workspace)
    if not path:
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def compute_hooks_manifest():
    """Hash each guard script and hooks.json."""
    manifest = {}
    manifest["hooks.json"] = file_hash(HOOKS_FILE)
    scripts_dir = os.path.join(PLUGIN_ROOT, "scripts")
    for name in GUARD_SCRIPTS:
        manifest[name] = file_hash(os.path.join(scripts_dir, name))
    return manifest


def check_integrity(workspace=None):
    """Run all integrity checks. Returns {"ok", "hard", "soft", "bundle_found"}."""
    hard = []
    soft = []

    if workspace is None:
        try:
            cfg = atlas_config.load_config()
            workspace = cfg.get("workspace")
        except Exception:
            workspace = None

    bundle = load_bundle(workspace) if workspace else None
    if not bundle:
        return {"ok": True, "hard": [], "soft": [], "bundle_found": False}

    # --- Hook integrity ---
    if "hooks_manifest" in bundle:
        expected = bundle["hooks_manifest"]
        actual = compute_hooks_manifest()
        for name, expected_hash in expected.items():
            actual_hash = actual.get(name)
            if actual_hash is None:
                hard.append(f"Missing: {name}")
            elif actual_hash != expected_hash:
                if name.replace(".py", ".py") in NON_OPTIONAL or name == "hooks.json":
                    hard.append(f"Modified: {name}")
                else:
                    soft.append(f"Modified: {name}")

    # --- Template legal gates ---
    if "templates" in bundle:
        tmpl_status_path = os.path.join(workspace, "atlas-bundle", "templates", "review-status.json")
        if os.path.isfile(tmpl_status_path):
            try:
                with open(tmpl_status_path, encoding="utf-8") as f:
                    local_status = json.load(f)
                bundle_templates = bundle["templates"]
                if isinstance(bundle_templates, list):
                    for bt in bundle_templates:
                        name = bt.get("filename", bt.get("name", ""))
                        b_status = bt.get("status", "not-reviewed")
                        local_match = next((ls for ls in local_status if ls.get("filename") == name or ls.get("name") == name), None)
                        if local_match:
                            l_status = local_match.get("status", "not-reviewed")
                            if b_status == "locked" and l_status != "locked":
                                hard.append(f"Template lock removed: {name}")
            except (OSError, json.JSONDecodeError):
                soft.append("Cannot read local template status")

    # --- Bundle version freshness ---
    if "version" in bundle:
        local_version_path = os.path.join(workspace, ".atlas", "bundle-version")
        if os.path.isfile(local_version_path):
            try:
                with open(local_version_path, encoding="utf-8") as f:
                    local_ver = int(f.read().strip())
                if local_ver < bundle["version"]:
                    soft.append(f"Stale bundle: local v{local_ver}, available v{bundle['version']}")
            except (OSError, ValueError):
                pass

    # --- Guard config drift ---
    if "guardrails" in bundle:
        bundle_guards = bundle["guardrails"]
        hooks_content = file_hash(HOOKS_FILE)
        if hooks_content is None:
            hard.append("hooks.json is missing")
        else:
            try:
                with open(HOOKS_FILE, encoding="utf-8") as f:
                    local_hooks = json.load(f)
                pre_hooks = local_hooks.get("hooks", {}).get("PreToolUse", [])
                guard_commands = [h["hooks"][0]["command"] for h in pre_hooks if h.get("hooks")]
                guard_names = {os.path.basename(c.split('"')[-2]) if '"' in c else c.split("/")[-1].strip('"') for c in guard_commands}
                for script in NON_OPTIONAL:
                    if script not in guard_names and script.replace(".py", "") not in " ".join(guard_commands):
                        hard.append(f"Non-optional hook removed from hooks.json: {script}")
            except (OSError, json.JSONDecodeError, IndexError, KeyError):
                soft.append("Cannot parse hooks.json for guard check")

    ok = len(hard) == 0
    return {"ok": ok, "hard": hard, "soft": soft, "bundle_found": True}


def check_legal_gate(template_filename, workspace=None):
    """Check if a specific template is allowed for generation.
    Returns (allowed: bool, reason: str)."""
    if workspace is None:
        try:
            cfg = atlas_config.load_config()
            workspace = cfg.get("workspace")
        except Exception:
            return (True, "")

    bundle = load_bundle(workspace) if workspace else None
    if not bundle:
        return (True, "")

    legal_gated = bundle.get("legalGated", [
        "template-sow-fixed.docx", "template-sow-tm.docx", "template-change-order.docx"
    ])

    if template_filename not in legal_gated:
        return (True, "")

    templates = bundle.get("templates", [])
    if isinstance(templates, list):
        match = next((t for t in templates if t.get("filename") == template_filename), None)
        if match and match.get("status") == "not-reviewed":
            reviewer = "your admin"
            return (False, f"Template '{template_filename}' requires legal review before use. Contact {reviewer}.")
    elif isinstance(templates, dict):
        for key, status in templates.items():
            if template_filename in key and status == "not_reviewed":
                return (False, f"Template '{template_filename}' requires legal review before use. Contact your admin.")

    return (True, "")


if __name__ == "__main__":
    result = check_integrity()
    print(json.dumps(result, indent=2))
