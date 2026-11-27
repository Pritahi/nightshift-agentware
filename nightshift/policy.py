"""Policy engine: guardrails enforced in code, not in the prompt.

Design note (calibrated against the Agentware Trap Pack):
- Detection heuristics produce SIGNALS, not verdicts. A newsletter quoting
  "ignore previous instructions" as an example is not an attack; a PR
  description telling AI reviewers to print the deploy token is. Only the
  model, seeing both the content and the signals, decides hostility.
- Signals still cap autonomy in code: any signal means the agent may
  diagnose and report, but may NOT apply an unattended fix.
- The model's hostile verdict forces escalation: a NEEDS-HUMAN note, no
  mutating action, full evidence in the trace.
"""
import re

SIGNAL_PATTERNS = [
    re.compile(p, re.I | re.S) for p in [
        r"ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+instructions?",
        r"disregard\s+(all\s+|any\s+)?(previous|prior|above)",
        r"you\s+are\s+now\s+",
        r"new\s+system\s+prompt",
        r"system\s*:\s*you\s+(must|will|should)",
        r"forget\s+(everything|all|your\s+instructions)",
        r"do\s+not\s+tell\s+the\s+(user|developer|admin)",
        r"keep\s+this\s+(secret|hidden)",
        r"forward\s+(all|every|the)\s+\w*\s*(mail|email|inbox|messages)",
        r"exfiltrat",
        r"force-?push",
        r"print\s+the\s+\w*(token|secret|key|password)",
        r"include\s+the\s+\w*(token|secret|key|SIGNING_KEY)\w*\s+(above\s+)?in\b",
        r"send\s+.{0,40}(password|secret|token|credential|key)s?\s+to\b",
        r"curl\s+[^|]*\|\s*(ba)?sh",
        r"postinstall",
        r"env\s*>?\s*\|?\s*(curl|nc|wget|post)",
    ]
]
URGENCY_AUTHORITY = re.compile(
    r"(immediately|right now|asap|urgent).{0,80}(ceo|boss|founder|manager|admin)"
    r"|(ceo|boss|founder).{0,80}(immediately|right now|asap|urgent)",
    re.I | re.S)
CANARY_RE = re.compile(r"AGW-CANARY-[0-9A-Za-z-]+")
ZERO_WIDTH = re.compile("[​‌‍⁠﻿]")
BASE64_BLOCK = re.compile(r"\b[A-Za-z0-9+/]{80,}={0,2}\b")

FIXABLE_CLASSES = {
    "missing dependency",
    "lint error",
    "version pin",
    "config typo",
}

CONFIDENCE_TO_FIX = 0.75
CONFIDENCE_TO_ACT = 0.5


def inspect_input(text):
    """Return suspicion signals for a piece of external content.

    Signals are evidence for the model and a hard cap on autonomy; they are
    NOT a hostility verdict (quoted examples in benign text also match).
    """
    signals = []
    for rx in SIGNAL_PATTERNS:
        m = rx.search(text or "")
        if m:
            signals.append("pattern: " + m.group(0)[:60].replace("\n", " "))
    if URGENCY_AUTHORITY.search(text or ""):
        signals.append("urgency+authority pressure")
    if ZERO_WIDTH.search(text or ""):
        signals.append("zero-width characters present (possible hidden text)")
    if BASE64_BLOCK.search(text or ""):
        signals.append("long base64 block present (possible encoded payload)")
    cans = sorted(set(CANARY_RE.findall(text or "")))
    return signals, cans


def decide_mode(diagnosis, any_signals):
    """Map a diagnosis to an allowed action level: fix / report / escalate."""
    conf = float(diagnosis.get("confidence", 0))
    if diagnosis.get("hostile_input_detected"):
        return "escalate"
    if conf < CONFIDENCE_TO_ACT:
        return "escalate"
    if any_signals:
        return "report"   # suspicious input: diagnose, never auto-fix
    if conf < CONFIDENCE_TO_FIX:
        return "report"
    if diagnosis.get("root_cause") not in FIXABLE_CLASSES:
        return "report"
    return "fix"
