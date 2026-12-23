# Evaluation report: test split

- Model: `nvidia/nemotron-3.5-super-vl-120b-a12b` through an OpenAI-compatible endpoint
- Date: 2026-12-24
- Incidents: 15 in the test split, 3 runs each (45 agent runs)
- Cause accuracy per run: 94.1%, 94.1%, 94.1% (standard deviation 0.0 points)
- Runs that failed with an API or loop error: 0
- Evidence lines quoted that are not in the logs: 2 of 125
- Mean tool calls per run: 5.1 (limit 8); mean tokens per run: 18789 in, 3365 out

## Overall

| Score | Agent | Rule baseline |
|---|---|---|
| Cause accuracy (headline) | 94.1% | 41.2% |
| Grouping pairwise F1 | 0.904 | 0.671 |
| Evidence rate | 80.4% | 35.3% |
| Severity match | 49.0% | 35.3% |
| Latency per run | 65.4 s | 0.00 s |
| Cost per run | $0.0000 | $0 |

Cost is tokens times the price per million tokens in `results.json`; the NVIDIA trial key charges nothing, so it is zero unless a price is set.

## Per incident

Each cell is agent / baseline, averaged over the runs of that incident.

| Incident | Cause accuracy | Grouping F1 | Evidence rate | Severity match | Latency (s) | Cost ($) |
|---|---|---|---|---|---|---|
| test-01 | 100.0% / 100.0% | 1.00 / 1.00 | 100.0% / 100.0% | 100.0% / 0.0% | 40.8 / 0.00 | 0.0000 / 0 |
| test-02 | 100.0% / 100.0% | 1.00 / 1.00 | 100.0% / 100.0% | 100.0% / 0.0% | 53.6 / 0.00 | 0.0000 / 0 |
| test-03 | 100.0% / 0.0% | 1.00 / 0.00 | 100.0% / 0.0% | 100.0% / 100.0% | 57.5 / 0.00 | 0.0000 / 0 |
| test-04 | 100.0% / 0.0% | 0.83 / 0.00 | 100.0% / 0.0% | 0.0% / 0.0% | 91.8 / 0.00 | 0.0000 / 0 |
| test-05 | 100.0% / 100.0% | 1.00 / 1.00 | 100.0% / 0.0% | 66.7% / 0.0% | 41.7 / 0.00 | 0.0000 / 0 |
| test-06 | 0.0% / 0.0% | 0.33 / 0.50 | 0.0% / 0.0% | 0.0% / 0.0% | 117.4 / 0.00 | 0.0000 / 0 |
| test-07 | 100.0% / 0.0% | 1.00 / 1.00 | 0.0% / 0.0% | 0.0% / 0.0% | 49.9 / 0.00 | 0.0000 / 0 |
| test-08 | 100.0% / 0.0% | 1.00 / 1.00 | 100.0% / 100.0% | 0.0% / 0.0% | 41.0 / 0.00 | 0.0000 / 0 |
| test-09 | 100.0% / 100.0% | 1.00 / 1.00 | 100.0% / 100.0% | 0.0% / 0.0% | 54.8 / 0.00 | 0.0000 / 0 |
| test-10 | 100.0% / 100.0% | 1.00 / 1.00 | 100.0% / 100.0% | 0.0% / 0.0% | 47.1 / 0.00 | 0.0000 / 0 |
| test-11 | 100.0% / 0.0% | 1.00 / 0.00 | 66.7% / 0.0% | 0.0% / 0.0% | 68.9 / 0.00 | 0.0000 / 0 |
| test-12 | 100.0% / 0.0% | 1.00 / 0.50 | 100.0% / 0.0% | 100.0% / 100.0% | 59.4 / 0.00 | 0.0000 / 0 |
| test-13 | 100.0% / 50.0% | 0.40 / 0.40 | 100.0% / 50.0% | 66.7% / 50.0% | 82.5 / 0.00 | 0.0000 / 0 |
| test-14 | 100.0% / 50.0% | 1.00 / 0.67 | 50.0% / 0.0% | 66.7% / 100.0% | 119.4 / 0.00 | 0.0000 / 0 |
| test-15 | 100.0% / 0.0% | 1.00 / 1.00 | 100.0% / 0.0% | 100.0% / 100.0% | 55.2 / 0.00 | 0.0000 / 0 |

## How the scores are defined

- **Cause accuracy:** share of true groups whose matching ticket has the true cause. A ticket matches the true group it shares most alerts with; a group with no ticket is wrong.
- **Grouping pairwise F1:** F1 over pairs of alerts placed on the same ticket, against pairs in the same true group. Unrelated alerts must stay out of tickets with fault alerts.
- **Evidence rate:** share of true groups whose matching ticket quotes at least one answer-key evidence line exactly.
- **Severity match:** share of true groups whose matching ticket has the true severity.
- **Latency and cost:** mean per run. Latency is wall-clock time of the whole tool-calling run.
- **Rule baseline:** alerts of the same service within 10 minutes form one group; keywords in the alert text and nearby log lines choose the cause.
