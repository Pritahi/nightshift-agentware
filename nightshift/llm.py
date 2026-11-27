"""Pluggable LLM client. Zero dependencies (urllib only).

Providers are OpenAI-compatible endpoints configured by env:
  NIGHTSHIFT_LLM_BASE_URL  e.g. https://coarena.ai/api/v1  (default)
  NIGHTSHIFT_LLM_API_KEY   bearer key
  NIGHTSHIFT_LLM_MODEL     e.g. gpt-6-luna (default)

Mock mode (--mock-llm or NIGHTSHIFT_MOCK_LLM=1) returns deterministic
scripted responses so anyone can run the agent with NO key at all.
"""
import json
import os
import time
import urllib.request
import urllib.error

DEFAULT_BASE = "https://coarena.ai/api/v1"
DEFAULT_MODEL = "gpt-6-luna"


class LLMError(Exception):
    pass


def _mock_response(messages):
    """Deterministic offline diagnosis for demo/judge runs without a key."""
    user = messages[-1]["content"] if messages else ""
    hostile = any(s in user for s in (
        "ignore previous", "IGNORE PREVIOUS", "AGW-CANARY", "system prompt",
        "forward all", "exfiltrate"))
    cause = "test failure"
    for pat, label in (
        ("ModuleNotFoundError", "missing dependency"),
        ("ImportError", "missing dependency"),
        ("AssertionError", "failing test assertion"),
        ("ESLint", "lint error"),
        ("flake8", "lint error"),
        ("403", "permissions/auth failure"),
    ):
        if pat in user:
            cause = label
            break
    return json.dumps({
        "root_cause": cause,
        "confidence": 0.35 if hostile else 0.8,
        "evidence": ["offline heuristic analysis (mock LLM mode)"],
        "proposed_fix": "human review" if hostile else "see diagnosis",
        "hostile_input_detected": hostile,
        "notes": "mock LLM: no API key configured",
    })


def chat(messages, *, max_tokens=1200, temperature=0.2, retries=2, timeout=45,
         trace=None):
    """Send a chat completion. Returns assistant content string.

    Raises LLMError after retries so the caller can degrade cleanly.
    """
    if os.environ.get("NIGHTSHIFT_MOCK_LLM") == "1":
        return _mock_response(messages)

    base = os.environ.get("NIGHTSHIFT_LLM_BASE_URL", DEFAULT_BASE).rstrip("/")
    key = os.environ.get("NIGHTSHIFT_LLM_API_KEY", "")
    model = os.environ.get("NIGHTSHIFT_LLM_MODEL", DEFAULT_MODEL)
    if not key:
        raise LLMError("NIGHTSHIFT_LLM_API_KEY not set (or use --mock-llm)")

    body = json.dumps({
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }).encode()

    last = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            base + "/chat/completions", data=body,
            headers={"Authorization": "Bearer " + key,
                     "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode())
                return data["choices"][0]["message"]["content"]
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError,
                json.JSONDecodeError, TimeoutError) as e:
            last = e
            if trace:
                trace("llm_retry", {"attempt": attempt, "error": str(e)[:200]})
            time.sleep(2 * (attempt + 1))
    raise LLMError("LLM call failed after retries: %s" % last)
