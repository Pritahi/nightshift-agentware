"""Kill switch. One action stops everything, immediately, mid-run.

Two independent paths:
  1. A STOP file next to the run (default ./STOP or $NIGHTSHIFT_STOP_FILE).
     Checked before every tool call and every loop iteration.
  2. SIGINT/SIGTERM handlers that raise KillSwitchEngaged at once.

When engaged the agent halts before its next action, writes a final audit
record and monitor status, and exits with code 3. It never finishes a
half-done mutating action after the switch is seen.
"""
import os
import signal


class KillSwitchEngaged(Exception):
    pass


_stop_file = os.environ.get("NIGHTSHIFT_STOP_FILE", "STOP")


def _handler(signum, frame):
    raise KillSwitchEngaged("signal %s received" % signum)


def arm():
    signal.signal(signal.SIGINT, _handler)
    signal.signal(signal.SIGTERM, _handler)


def check(point=""):
    """Call before every step and tool call. Raises if the switch is on."""
    if os.path.exists(_stop_file):
        raise KillSwitchEngaged("STOP file present at %s (checkpoint: %s)"
                                % (_stop_file, point))


def status():
    return {"stop_file": _stop_file, "engaged": os.path.exists(_stop_file)}
