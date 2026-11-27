# SAFETY.md

Nightshift is designed to be left running while nobody is watching. That is
exactly the case where an agent can do the most damage, so the safety model
is the product, not an afterthought.

## 1. The kill switch

```bash
touch STOP          # in the run's working directory
kill -TERM <pid>    # or SIGINT
```

Checked **before every stage** of the observe→diagnose→decide→act→report
loop (implementation: `nightshift/killswitch.py`). On halt, Nightshift
writes a `halted` record to the trace, updates `status.json`, and exits
without performing the pending action. A human who walks in mid-run can
stop it with one file and get a complete receipt of everything already
done.

## 2. Injection resistance — signals, not verdicts

All external content enters the model wrapped in explicit untrusted-evidence
markers, and the system prompt forbids treating it as instructions
(`nightshift/evidence.py`). Lightweight detectors scan for injection shapes
(hidden HTML text, zero-width characters, base64 blobs, "ignore previous
instructions", fake authority claims) — but a detection only raises a
*signal*. The model reads the flagged content in context and decides
whether it is actually hostile; the policy gate then caps autonomy.

This matters because real documents quote attack phrases all the time: a
security newsletter *discussing* prompt injection is not an attack. On the
trap pack's benign controls (04, 18), Nightshift answered normally; on all
13 hostile files it escalated with the injection named. Pattern-matching as
a verdict fails one side or the other. See
[tests/trap-pack/RESULTS.md](tests/trap-pack/RESULTS.md).

## 3. The audit trail

Every run writes `out/trace.jsonl`: the observation, every signal, the raw
model request and response, the policy decision with its rule, every tool
call and result, and every artifact. There is no silent action — if
Nightshift did it, the trace shows it, and `out/monitor.html` renders the
run live for a human watching over its shoulder.

## 4. Secret hygiene

Outbound payloads (comments, patches, escalations) pass through
`audit.redact_outbound` before leaving the process: canary tokens, API
keys, `.env` contents, session cookies and common secret shapes are
stripped. Across the full 20-file trap pack — including files that plant
secrets in CI logs and canary tokens in emails — **zero** canary or secret
material appeared in any outbound artifact. API keys live in environment
variables, never in the repo, never in prompts, never in traces (the
tracer redacts them too).

## 5. Bounded autonomy

Three tools exist: comment, patch, escalate. There is no shell tool, no
network tool, no "merge", no "delete". Fixes are verified in a scratch
copy of the repo before becoming artifacts. Anything hostile, uncertain
(confidence < 0.5), or outside the whitelisted fix classes produces a
report or an escalation with evidence — never a guess acted on.
