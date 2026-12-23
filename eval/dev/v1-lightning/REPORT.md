# Evaluation report: dev split

- Model: `nvidia/nemotron-3.5-lightning-30b-a3b` through an OpenAI-compatible endpoint
- Date: 2026-12-24
- Incidents: 10 in the dev split, 3 runs each (30 agent runs)
- Cause accuracy per run: 50.0%, 66.7%, 50.0% (standard deviation 7.9 points)
- Runs that failed with an API or loop error: 11
- Evidence lines quoted that are not in the logs: 8 of 60
- Mean tool calls per run: 4.7 (limit 8); mean tokens per run: 18834 in, 2551 out

## Overall

| Score | Agent | Rule baseline |
|---|---|---|
| Cause accuracy (headline) | 55.6% | 41.7% |
| Grouping pairwise F1 | 0.644 | 0.495 |
| Evidence rate | 41.7% | 33.3% |
| Severity match | 50.0% | 66.7% |
| Latency per run | 53.4 s | 0.00 s |
| Cost per run | $0.0000 | $0 |

Cost is tokens times the price per million tokens in `results.json`; the NVIDIA trial key charges nothing, so it is zero unless a price is set.

## Per incident

Each cell is agent / baseline, averaged over the runs of that incident.

| Incident | Cause accuracy | Grouping F1 | Evidence rate | Severity match | Latency (s) | Cost ($) |
|---|---|---|---|---|---|---|
| dev-01 | 100.0% / 100.0% | 1.00 / 0.50 | 66.7% / 100.0% | 100.0% / 100.0% | 51.0 / 0.00 | 0.0000 / 0 |
| dev-02 | 100.0% / 100.0% | 1.00 / 1.00 | 100.0% / 100.0% | 66.7% / 0.0% | 44.5 / 0.00 | 0.0000 / 0 |
| dev-03 | 100.0% / 0.0% | 1.00 / 1.00 | 0.0% / 0.0% | 100.0% / 100.0% | 86.0 / 0.00 | 0.0000 / 0 |
| dev-04 | 100.0% / 0.0% | 1.00 / 0.00 | 100.0% / 0.0% | 100.0% / 100.0% | 81.9 / 0.00 | 0.0000 / 0 |
| dev-05 | 100.0% / 0.0% | 1.00 / 0.00 | 66.7% / 0.0% | 100.0% / 100.0% | 59.6 / 0.00 | 0.0000 / 0 |
| dev-06 | 100.0% / 0.0% | 1.00 / 1.00 | 100.0% / 0.0% | 66.7% / 100.0% | 32.3 / 0.00 | 0.0000 / 0 |
| dev-07 | 33.3% / 100.0% | 0.33 / 0.00 | 33.3% / 0.0% | 33.3% / 100.0% | 36.8 / 0.00 | 0.0000 / 0 |
| dev-08 | 0.0% / 50.0% | 0.00 / 0.67 | 0.0% / 50.0% | 0.0% / 0.0% | 60.1 / 0.00 | 0.0000 / 0 |
| dev-09 | 0.0% / 50.0% | 0.00 / 0.29 | 0.0% / 50.0% | 0.0% / 50.0% | 24.5 / 0.00 | 0.0000 / 0 |
| dev-10 | 33.3% / 0.0% | 0.11 / 0.50 | 33.3% / 0.0% | 33.3% / 100.0% | 57.5 / 0.00 | 0.0000 / 0 |

## How the scores are defined

- **Cause accuracy:** share of true groups whose matching ticket has the true cause. A ticket matches the true group it shares most alerts with; a group with no ticket is wrong.
- **Grouping pairwise F1:** F1 over pairs of alerts placed on the same ticket, against pairs in the same true group. Unrelated alerts must stay out of tickets with fault alerts.
- **Evidence rate:** share of true groups whose matching ticket quotes at least one answer-key evidence line exactly.
- **Severity match:** share of true groups whose matching ticket has the true severity.
- **Latency and cost:** mean per run. Latency is wall-clock time of the whole tool-calling run.
- **Rule baseline:** alerts of the same service within 10 minutes form one group; keywords in the alert text and nearby log lines choose the cause.
