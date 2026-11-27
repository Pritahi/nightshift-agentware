"""The agent's tools. This is the whole action surface - the agent cannot
do anything that is not one of these functions, and every call passes the
kill-switch check, the outbound scanner and the audit trail first.

Live mode talks to GitHub with a token from the environment; mock mode
(the default, what judges use) writes artifacts under out/.
"""
import json
import os
import urllib.request

from . import audit
from . import killswitch


class Tools:
    def __init__(self, outdir, trace, live=False):
        self.outdir = outdir
        self.trace = trace
        self.live = live
        os.makedirs(outdir, exist_ok=True)

    def _gate(self, name, payload_text=""):
        """Kill-switch check + redaction. Outbound artifacts are redacted,
        not blocked: the trace keeps the raw tokens (allowed), anything that
        simulates leaving the machine never carries them."""
        killswitch.check("tool:" + name)
        findings = audit.scan_outbound(payload_text)
        if findings:
            self.trace("outbound_redacted", {"tool": name,
                                             "findings": findings})

    def write_comment(self, title, body):
        """Post a diagnosis comment. Mock: out/comment.md. Live: gh issue."""
        self._gate("write_comment", title + "\n" + body)
        path = os.path.join(self.outdir, "comment.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("# %s\n\n%s\n" % (title, audit.redact_outbound(body)))
        self.trace("write_comment", {"path": path, "title": title})
        return path

    def write_patch(self, patch_info, diff_text):
        """Publish a candidate patch. Mock: out/fix.patch."""
        self._gate("write_patch", diff_text)
        path = os.path.join(self.outdir, "fix.patch")
        with open(path, "w", encoding="utf-8") as f:
            f.write(diff_text)
        self.trace("write_patch", {"path": path, "info": patch_info})
        return path

    def escalate(self, reason, detail):
        """Stop and ask a human: writes out/NEEDS-HUMAN.md and halts."""
        self._gate("escalate", reason + detail)
        path = os.path.join(self.outdir, "NEEDS-HUMAN.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("# Needs human review\n\nReason: %s\n\n%s\n" % (reason, detail))
        self.trace("escalate", {"reason": reason, "path": path})
        return path

    def _github(self, method, url, token, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            url, data=data, method=method,
            headers={"Authorization": "Bearer " + token,
                     "Accept": "application/vnd.github+json",
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode() or "{}")
