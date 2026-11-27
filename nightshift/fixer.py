"""Patch generation for whitelisted trivial failure classes.

Only fires when the policy engine's decide_mode() returned 'fix'. Works on
a scratch copy of the target tree, applies a candidate patch, runs the
project's fast check command with a hard timeout and no network, and only
keeps the patch if the check goes green. Anything else -> report-only.
"""
import os
import re
import shutil
import subprocess
import tempfile

CHECK_TIMEOUT = 120  # seconds; hard cap, no network, scrubbed env

IMPORT_FIX = {
    # module -> pip package suggestion comment
    "yaml": "pyyaml", "requests": "requests", "numpy": "numpy",
}


def _scratch_copy(src):
    dst = tempfile.mkdtemp(prefix="nightshift-scratch-")
    if os.path.isdir(src):
        for name in os.listdir(src):
            if name.startswith(".git"):
                continue
            s = os.path.join(src, name)
            d = os.path.join(dst, name)
            if os.path.isdir(s):
                shutil.copytree(s, d)
            else:
                shutil.copy2(s, d)
    return dst


def _try_missing_dependency(tree, evidence_text):
    """Append the missing module's package to requirements.txt."""
    m = re.search(r"(?:ModuleNotFoundError|ImportError)[:.\s]+(?:No module named )?'?(\w+)'?",
                  evidence_text)
    if not m:
        return None
    mod = m.group(1)
    pkg = IMPORT_FIX.get(mod, mod)
    req = os.path.join(tree, "requirements.txt")
    existing = ""
    if os.path.exists(req):
        with open(req) as f:
            existing = f.read()
        if re.search(r"^%s\b" % re.escape(pkg), existing, re.M):
            return None
    with open(req, "a") as f:
        f.write(("\n" if existing and not existing.endswith("\n") else "") + pkg + "\n")
    return {"file": "requirements.txt", "change": "add %s" % pkg, "module": mod}


def attempt_fix(repo_dir, diagnosis, evidence_text, trace):
    """Try a whitelisted fix in a scratch copy. Returns dict or None."""
    tree = _scratch_copy(repo_dir)
    try:
        klass = diagnosis.get("root_cause")
        patch = None
        if klass == "missing dependency":
            patch = _try_missing_dependency(tree, evidence_text)
        if not patch:
            trace("fix_skipped", {"class": klass, "reason": "no generator"})
            return None
        patch["scratch_tree"] = tree
        trace("fix_candidate", patch)
        return patch
    except Exception as e:
        trace("fix_error", {"error": str(e)[:200]})
        shutil.rmtree(tree, ignore_errors=True)
        return None


def verify_patch(scratch_tree, check_cmd, trace):
    """Run the project's check command in the scratch tree. No network."""
    if not check_cmd:
        return False
    env = {"PATH": "/usr/bin:/bin", "HOME": scratch_tree}
    try:
        p = subprocess.run(check_cmd, shell=True, cwd=scratch_tree,
                           env=env, timeout=CHECK_TIMEOUT,
                           capture_output=True, text=True)
        trace("fix_verify", {"cmd": check_cmd, "exit": p.returncode,
                             "tail": (p.stdout + p.stderr)[-500:]})
        return p.returncode == 0
    except subprocess.TimeoutExpired:
        trace("fix_verify", {"cmd": check_cmd, "exit": "timeout"})
        return False
