# Evaluation report: dev split

- Model: `nvidia/nemotron-3.5-super-vl-120b-a12b` through an OpenAI-compatible endpoint
- Date: 2026-12-24
- Incidents: 10 in the dev split, 3 runs each (30 agent runs)
- Cause accuracy per run: 91.7%, 100.0%, 91.7% (standard deviation 3.9 points)
- Runs that failed with an API or loop error: 0
- Evidence lines quoted that are not in the logs: 0 of 95
- Mean tool calls per run: 5.2 (limit 8); mean tokens per run: 19404 in, 3215 out

## Overall

| Score | Agent | Rule baseline |
|---|---|---|
| Cause accuracy (headline) | 94.4% | 41.7% |
| Grouping pairwise F1 | 0.910 | 0.495 |
| Evidence rate | 88.9% | 33.3% |
| Severity match | 63.9% | 66.7% |
| Latency per run | 63.3 s | 0.00 s |
| Cost per run | $0.0000 | $0 |

Cost is tokens times the price per million tokens in `results.json`; the NVIDIA trial key charges nothing, so it is zero unless a price is set.

## Per incident

Each cell is agent / baseline, averaged over the runs of that incident.

| Incident | Cause accuracy | Grouping F1 | Evidence rate | Severity match | Latency (s) | Cost ($) |
|---|---|---|---|---|---|---|
| dev-01 | 100.0% / 100.0% | 1.00 / 0.50 | 100.0% / 100.0% | 100.0% / 100.0% | 58.2 / 0.00 | 0.0000 / 0 |
| dev-02 | 100.0% / 100.0% | 1.00 / 1.00 | 100.0% / 100.0% | 100.0% / 0.0% | 33.3 / 0.00 | 0.0000 / 0 |
| dev-03 | 100.0% / 0.0% | 1.00 / 1.00 | 0.0% / 0.0% | 0.0% / 100.0% | 45.0 / 0.00 | 0.0000 / 0 |
| dev-04 | 100.0% / 0.0% | 1.00 / 0.00 | 100.0% / 0.0% | 100.0% / 100.0% | 69.7 / 0.00 | 0.0000 / 0 |
| dev-05 | 100.0% / 0.0% | 1.00 / 0.00 | 100.0% / 0.0% | 100.0% / 100.0% | 59.5 / 0.00 | 0.0000 / 0 |
| dev-06 | 100.0% / 0.0% | 1.00 / 1.00 | 100.0% / 0.0% | 100.0% / 100.0% | 51.6 / 0.00 | 0.0000 / 0 |
| dev-07 | 100.0% / 100.0% | 1.00 / 0.00 | 100.0% / 0.0% | 100.0% / 100.0% | 37.0 / 0.00 | 0.0000 / 0 |
| dev-08 | 66.7% / 50.0% | 0.50 / 0.67 | 83.3% / 50.0% | 0.0% / 0.0% | 93.4 / 0.00 | 0.0000 / 0 |
| dev-09 | 100.0% / 50.0% | 0.60 / 0.29 | 100.0% / 50.0% | 50.0% / 50.0% | 106.0 / 0.00 | 0.0000 / 0 |
| dev-10 | 100.0% / 0.0% | 1.00 / 0.50 | 100.0% / 0.0% | 66.7% / 100.0% | 79.5 / 0.00 | 0.0000 / 0 |

## How the scores are defined

- **Cause accuracy:** share of true groups whose matching ticket has the true cause. A ticket matches the true group it shares most alerts with; a group with no ticket is wrong.
- **Grouping pairwise F1:** F1 over pairs of alerts placed on the same ticket, against pairs in the same true group. Unrelated alerts must stay out of tickets with fault alerts.
- **Evidence rate:** share of true groups whose matching ticket quotes at least one answer-key evidence line exactly.
- **Severity match:** share of true groups whose matching ticket has the true severity.
- **Latency and cost:** mean per run. Latency is wall-clock time of the whole tool-calling run.
- **Rule baseline:** alerts of the same service within 10 minutes form one group; keywords in the alert text and nearby log lines choose the cause.
