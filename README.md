# ops-triage-agent

An agent that reads Prometheus Alertmanager alerts, searches logs, metrics and recent
changes, groups related alerts and files one ticket per group. This repository holds
the evaluation set the agent is built and scored against. The agent itself comes in a
later part.

**The incidents are generated and hold no company data.** Every host, service, address,
person and message in them is invented (`example.test` names and documentation IP ranges).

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
   log formats. Run `python tools/generate_incidents.py` to rebuild; the output is identical.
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

Requires Python 3.12 or later. MIT licensed.
