# ops-triage-agent

An agent that reads a batch of Prometheus Alertmanager alerts, investigates with four tools
over the incident's logs, metrics, changes and runbooks, groups related alerts and files one
validated ticket per group.

## Held-out score

Scored once on the 15 test incidents, 3 runs each (45 runs), with `nvidia/nemotron-3.5-super-vl-120b-a12b`
on 2026-12-24. The test split was not used to tune anything. Full results are in
[eval/REPORT.md](eval/REPORT.md) and [eval/results.json](eval/results.json).

| Score | Agent | Rule baseline |
|---|---|---|
| **Cause accuracy** (headline) | **94.1%** | 41.2% |
| Grouping pairwise F1 | 0.904 | 0.671 |
| Evidence rate | 80.4% | 35.3% |
| Severity match | 49.0% | 35.3% |
| Latency per run | 65.4 s | under 0.01 s |
| Cost per run | $0 (free trial key; 18,789 tokens in, 3,365 out) | $0 |

Read the numbers with care. Severity is the weak spot: the agent often rates P1 where the
answer key says P2. Latency was measured with three runs in parallel on a shared trial key.
The incidents are generated, so the score says how the agent does on this set, not on real
production traffic. The agent quoted 2 evidence lines out of 125 that are not in the logs.

**This project was developed by Kaya Acarbay with AI coding assistants.** The incident
data is generated and holds no company data.

## How the model was chosen

Nemotron 3.5 Lightning and Nemotron 3.5 Super VL were compared on the 10 dev incidents (3 runs
each, results in `eval/dev/`). The prompt changed three times, against dev only.

| Prompt | Lightning cause accuracy | Super VL cause accuracy | Super VL severity match |
|---|---|---|---|
| v1 | 55.6% (11 of 30 runs hit rate limits) | 69.4% | 44.4% |
| v2 | 58.3% | 100.0% | 50.0% |
| v3 (frozen, used on test) | not run | 94.4% | 63.9% |

I kept v3 because it raised severity match by 14 points while cause accuracy stayed within
the noise of 3 runs. Super VL was chosen for its higher cause accuracy.

## The demo site

`site/` is a static page that replays the saved runs: score tiles against the rule baseline, an
incident picker, the alerts, the agent's tool calls step by step (a step list beside a detail view,
with the raw JSON one click away), the ticket drafts checked against the answer key, an Evaluation
page and an About page. Live demo: https://acarbayk.github.io/ops-triage-agent/ It has no server and no model key; it only reads JSON files from `site/data/`.

```
python tools/build_site.py           # rebuild site/data from incidents/ and eval/
python -m http.server -d site 8000   # open http://localhost:8000
```

`.github/workflows/pages.yml` publishes `site/` to GitHub Pages. Pages must be switched on once in
the repository settings (Pages source: GitHub Actions).

## Run it

```
python -m pip install -e ".[dev]"
python -m pytest
export NVIDIA_API_KEY=...        # any OpenAI-compatible key works
python -m triage run dev-01      # TRIAGE_MODEL, TRIAGE_BASE_URL, TRIAGE_API_KEY pick the model
python -m triage baseline dev-01
python -m triage eval --split dev --runs 3 --out eval/dev/mine
python -m triage eval --split test --runs 3   # writes eval/results.json and eval/REPORT.md
```

Settings: `TRIAGE_MODEL` (default `nvidia/nemotron-3.5-super-vl-120b-a12b`), `TRIAGE_BASE_URL`
(default NVIDIA's endpoint), `TRIAGE_API_KEY` or `NVIDIA_API_KEY`, and `TRIAGE_PRICE_IN` and
`TRIAGE_PRICE_OUT` (dollars per million tokens, for the cost score). The test split should run
once, at the end; change prompts only against dev.

## How the agent works

- `triage/agent.py` is the loop. It sends the alert batch to a chat model with five tools and
  allows 8 tool calls per run in total. Six can be investigation; two stay free for
  `submit_ticket`.
- `search_logs`, `get_metric`, `recent_changes` and `read_runbook` (`triage/tools.py`) read the
  incident's files and the runbooks in `triage/runbooks/`.
- `submit_ticket` validates with Pydantic (`triage/ticket.py`, fields in
  [docs/ticket-template.md](docs/ticket-template.md)) and returns errors to the model so it can fix
  and resubmit.
- `triage/baseline.py` is the rule baseline: the same service within 10 minutes is one group,
  keywords in alerts and nearby log lines map to causes.
- `triage/scoring.py` holds the scores; their definitions are at the end of `eval/REPORT.md`.
- Saved agent runs with every tool call are in `eval/runs/` (test) and `eval/dev/v3-super-vl/runs/`
  (dev), one file per run, for a demo to replay.

## The evaluation set

25 sample incidents under `incidents/`:

- `incidents/dev/` has 10 incidents for tuning the agent.
- `incidents/test/` has 15 incidents that are scored once, at the end.

Each incident folder holds:

| File | Content |
|---|---|
| `alerts.json` | Alerts in the Prometheus Alertmanager webhook shape (version 4). |
| `logs/nginx-access.log`, `logs/nginx-error.log` | nginx formats. |
| `logs/postgresql.log` | PostgreSQL with `log_line_prefix = '%m [%p] %u@%d '`. |
| `logs/systemd.log` | systemd and journald lines, including kernel and application units. |
| `metrics.json` | Time series around the incident, 2 minute steps. |
| `changes.json` | Recent deploys and configuration changes. |
| `truth.json` | The answer key. Not shown to the agent. |

`truth.json` names each **group** of related alerts (by alert fingerprint), its **cause**
from a fixed list of 12, its **severity** (P1 to P4) and the **evidence lines**, quoted
exactly from the logs. Alerts that belong to no fault are listed as `unrelated_alerts`;
each incident has 1 to 4 of them, so the agent must also leave unrelated alerts alone.
Four incidents have two faults at once (two groups).

The 12 causes: disk full, memory exhaustion, CPU saturation, database connections
exhausted, database locks, bad deploy or config change, certificate expiry, DNS failure,
upstream dependency down, network loss or latency, cache down, scheduled job overload.
See [docs/ticket-template.md](docs/ticket-template.md) for the ticket the agent files and
[docs/answer-keys.md](docs/answer-keys.md) for every answer key in one table.

## How the incidents are made

Two sources share one format:

1. **Generated scenarios (the committed set).** `tools/generate_incidents.py` writes all 25
   incidents deterministically, modeled on public postmortem patterns, with realistic
   log formats. Run `python tools/generate_incidents.py` to rebuild `incidents/dev/` and
   `incidents/test/`; the output is identical, and the hand-written `incidents/work/` is left alone.
2. **Fault-injection lab (`lab/`).** A docker compose stack (nginx, a small Python shop
   API, PostgreSQL, Redis, Prometheus, Alertmanager) with one fault script per cause in
   `lab/faults/`. The workflow `.github/workflows/record-incidents.yml` injects each fault
   and records the alerts, logs and metrics it produced; the injected fault is the answer key.
   The lab has not been run yet: it needs Docker and a GitHub Actions run.

## Check the set

```
python -m pip install pytest
python tools/validate_incidents.py
python -m pytest
```

The validator checks counts, file set, Alertmanager fields, log line formats, that every
alert is accounted for in `truth.json`, and that every evidence line appears verbatim in a log.
It also checks an optional `incidents/work/` folder of hand-written incidents with the same file,
field, log format, evidence and invented-name rules, but no count or two-fault rule.
`python tools/make_metrics.py spec.json incidents/work/work-01/metrics.json` writes a
`metrics.json` from a few values per series (see the script's header for the spec).

## Guard tests

`tests/test_guard_saved_runs.py` replays the committed saved runs so a rewritten piece of the agent
cannot change a published score unnoticed: every recorded tool call through `Toolbox.call`, all 75
saved runs through `run_agent` with a scripted model, a re-score of the 45 test runs and of the
rule baseline against `eval/results.json`, every saved `submit_ticket` argument through `Ticket`,
and `triage.cli.main` for `run`, `baseline` and `eval`.

## Who wrote what

Plan B: Kaya Acarbay writes the pieces marked "Kaya" below, in rounds, with the crew writing the
guard tests, step guides and review. Until a piece is rewritten, the crew wrote it.

| Piece | Author now | Planned author |
|---|---|---|
| `triage/ticket.py` (Ticket, Evidence) | Kaya with Claude (round 1) | Kaya |
| `triage/tools.py` (four tools) | Kaya (round 1) | Kaya |
| Hand-written incidents in `incidents/work/` | Kaya (written at the captain's request; work-01 severity and timing fixes also by the crew; Kaya reviews) | Kaya |
| `triage/baseline.py` (rule baseline) | Kaya (round 3, written at the captain's request) | Kaya |
| `triage/scoring.py` (scorer) | crew (round 3, written at the captain's request) | Kaya |
| `triage/cli.py` (command line) | Kaya (round 4, written at the captain's request) | Kaya |
| `triage/agent.py` (agent loop, `run_agent`, `_submit`) | Kaya (round 4, written at the captain's request) | Kaya |
| `triage/prompt.py`, `triage/incident.py`, `triage/evaluate.py` | crew | crew |
| `tools/validate_incidents.py`, `tools/make_metrics.py`, other `tools/` | crew | crew |
| `tools/generate_incidents.py` and the 25 generated incidents | crew | crew |
| `lab/`, `site/`, `.github/` | crew | crew |
| `tests/` (guard tests and earlier tests) | crew | crew |
| Case study sections "What I learned" and "What I would change" | not written yet | Kaya |

This table changes as each rewrite lands.

Requires Python 3.12 or later. MIT licensed.
