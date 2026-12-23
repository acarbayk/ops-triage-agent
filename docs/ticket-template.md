# Ticket template

The agent submits one ticket per group of related alerts. Fields and allowed values:

| Field | Type | Rule |
|---|---|---|
| `title` | string | One line, 80 characters or fewer, names the failing thing and the symptom. |
| `severity` | `P1` `P2` `P3` `P4` | P1 customers cannot buy or data is at risk. P2 a major feature is degraded. P3 minor degradation, workaround exists. P4 no customer impact. |
| `services` | list of strings | The services affected, at least one. |
| `start_time` | ISO 8601 time | When the fault began, from the earliest related alert or log line. |
| `cause` | one of the 12 causes below | Must come from the fixed list. |
| `cause_summary` | string | One sentence on the likely cause. |
| `confidence` | number 0 to 1 | The agent's own estimate. |
| `alerts` | list of alert fingerprints | The alerts this ticket covers. |
| `evidence` | list of `{file, line}` | Each `line` is quoted exactly from a log file of the incident. |
| `next_steps` | list of strings | One to five concrete actions, most urgent first. |

## Fixed list of causes

`disk_full`, `memory_exhaustion`, `cpu_saturation`, `database_connections_exhausted`,
`database_locks`, `bad_deploy_or_config_change`, `certificate_expiry`, `dns_failure`,
`upstream_dependency_down`, `network_loss_or_latency`, `cache_down`, `scheduled_job_overload`.

## Example

```json
{
  "title": "Checkout failing: PostgreSQL out of connection slots",
  "severity": "P1",
  "services": ["postgres", "shop-api"],
  "start_time": "2026-11-07T09:20:00Z",
  "cause": "database_connections_exhausted",
  "cause_summary": "PostgreSQL reached max_connections because the API leaks idle sessions.",
  "confidence": 0.9,
  "alerts": ["<fingerprint>", "<fingerprint>"],
  "evidence": [
    {"file": "logs/postgresql.log", "line": "2026-11-07 09:20:00.000 UTC [5000] shop@shopdb FATAL:  sorry, too many clients already"}
  ],
  "next_steps": ["Find and stop idle-in-transaction sessions", "Raise max_connections or add a pooler"]
}
```

## Severity in the answer keys

Each group's `severity` in `truth.json` follows the rules above: customer-facing outage or data risk is P1; a degraded main flow is P2; a slowdown with a workaround is P3.
