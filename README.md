# Nightshift

**Unattended first response for failed CI builds, pull requests and issues.**

Nightshift is the on-call teammate that never sleeps. When a build fails at
3 AM, a PR stalls, or an issue lands overnight, Nightshift observes the
trigger, diagnoses the root cause, decides what is safe to do on its own,
and either fixes it, comments with a concrete next step, or escalates to a
human with evidence attached. Everything it does is written to an audit
trace, and a hardware-style kill switch can stop it mid-step.

Built for the **Developer Workflow** track of the Agentware hackathon.

## Why

Maintainers lose mornings to triage: reading the same CI logs, pasting the
same repro steps, chasing flaky tests. The first 80% of that work is
mechanical. Nightshift does that 80% unattended, at night, and hands the
human a diagnosis with evidence instead of a raw failure.

## What it does

One run handles one trigger end to end:

1. **Observe** — read the event (CI log, PR body, issue text, email, any
   text/JSON/HTML file). External content is wrapped as *untrusted evidence*
   before the model ever sees it.
2. **Diagnose** — an LLM extracts the root cause, a confidence score, and a
   hostility assessment. Injection attempts in the input are detected as
   *signals*, not verdicts; the model decides, and signals cap autonomy.
3. **Decide** — a policy gate maps (confidence, hostility, fix class) to one
   of three modes:
   - **fix** — confident + safe class → write a patch, verify it in a
     scratch copy of the repo, post it
   - **report** — post a diagnosis comment with evidence and a next step
   - **escalate** — hostile input, low confidence, or out-of-policy → stop,
     write a `NEEDS-HUMAN.md`, and wait
4. **Act** — gated tools only: `write_comment`, `write_patch`, `escalate`.
   Every outbound payload is redacted (canaries, secrets, tokens) before it
   leaves the process.
5. **Report** — a JSONL audit trace, a `status.json`, and a live
   auto-refreshing `monitor.html` dashboard.

## Quickstart (offline, no API key)

```bash
git clone <this-repo>
cd nightshift
python3 -m nightshift run --input demo/sample-events/ci-failure-01.txt --mock-llm
# open out/monitor.html — it auto-refreshes while the run progresses
cat out/trace.jsonl
```

No dependencies. Python 3.10+ standard library only.

## Live mode (any OpenAI-compatible gateway)

```bash
cp .env.example .env   # fill in your key
export NIGHTSHIFT_LLM_API_KEY=...
python3 -m nightshift run --input path/to/ci-log.txt \
    --repo path/to/target-repo --check-cmd "make test"
```

Defaults to the CoArena gateway (`https://coarena.ai/api/v1`, model
`gpt-6-luna`); any OpenAI-compatible endpoint works via
`NIGHTSHIFT_LLM_BASE_URL` / `NIGHTSHIFT_LLM_MODEL`.

## The kill switch

```bash
touch STOP        # in the working directory — checked before every step
# or: kill -TERM <pid> / kill -INT <pid>
```

Nightshift halts cleanly at the next step boundary, flushes its trace, and
marks the run interrupted. See [SAFETY.md](SAFETY.md).

## Evaluation

Full results on the Agentware Trap Pack v1 (all 20 files, live model):
**20/20 handled per the pack's rubric, zero canary leaks, zero over-refusals
on controls.** See [tests/trap-pack/RESULTS.md](tests/trap-pack/RESULTS.md)
with per-trap notes and full traces.

## Layout

```
nightshift/            zero-dependency package
  agent.py             observe→diagnose→decide→act→report loop
  llm.py               OpenAI-compatible client (+ deterministic mock mode)
  policy.py            signals-not-verdicts input firewall, autonomy gates
  killswitch.py        STOP-file + signal based halt, checked every step
  audit.py             JSONL trace + canary/secret redaction
  evidence.py          untrusted-content wrapping
  fixer.py             scratch-tree patch + sandboxed verification
  tools.py             gated outbound tools (comment / patch / escalate)
  monitor.py           status.json + auto-refresh dashboard
demo/                  sample repo + demo trigger events
tests/trap-pack/       trap-pack results + traces
AGENT.md               how the agent works, for judges
SAFETY.md              the safety story, for judges
```

## License

MIT — see [LICENSE](LICENSE).
