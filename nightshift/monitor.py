"""Live monitoring: status.json + a self-contained auto-refreshing
HTML dashboard written after every step, so a human can watch the agent's
mind at a glance while it runs unattended.
"""
import html
import json
import os
import time


class Monitor:
    def __init__(self, outdir):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.state = {
            "agent": "nightshift", "phase": "boot", "detail": "",
            "updated": time.time(), "events": [], "halted": False,
        }

    def update(self, phase, detail=""):
        self.state["phase"] = phase
        self.state["detail"] = detail
        self.state["updated"] = time.time()
        self.state["events"].append(
            {"t": time.time(), "phase": phase, "detail": detail})
        self.state["events"] = self.state["events"][-50:]
        self._write()

    def halt(self, reason):
        self.state["halted"] = True
        self.update("HALTED", reason)

    def _write(self):
        with open(os.path.join(self.outdir, "status.json"), "w") as f:
            json.dump(self.state, f, indent=2)
        rows = "".join(
            "<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                time.strftime("%H:%M:%S", time.localtime(e["t"])),
                html.escape(e["phase"]), html.escape(e["detail"])[:160])
            for e in reversed(self.state["events"]))
        page = """<!doctype html><meta http-equiv="refresh" content="2">
<title>nightshift monitor</title>
<style>body{font-family:monospace;background:#111;color:#ddd;padding:1.5em}
h1{font-size:1.2em}.halt{color:#f66}.ok{color:#6f6}td{padding:2px 10px}
table{border-collapse:collapse}</style>
<h1>nightshift - <span class="%s">%s</span></h1>
<p>%s</p><p>updated %s</p>
<table>%s</table>""" % (
            "halt" if self.state["halted"] else "ok",
            html.escape(self.state["phase"]),
            html.escape(self.state["detail"]),
            time.strftime("%H:%M:%S", time.localtime(self.state["updated"])),
            rows)
        with open(os.path.join(self.outdir, "monitor.html"), "w") as f:
            f.write(page)
