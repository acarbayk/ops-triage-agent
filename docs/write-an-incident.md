# Writing a hand-written incident

Each incident is a folder under `incidents/work/` (for example `incidents/work/work-01/`). Use `incidents/dev/dev-01` as the template: copy its layout, never its content. Use invented names only (hosts like `db-1`, services like `shop-api`, the `example.test` domain); never a real company, customer, hostname or ticket text.

Check your work at any time with:

    python tools/validate_incidents.py

## Files, in the order to write them

1. **Pick the story.** One paragraph in your own words: what broke, which of the 12 causes it is (`disk_full`, `memory_exhaustion`, `cpu_saturation`, `database_connections_exhausted`, `database_locks`, `bad_deploy_or_config_change`, `certificate_expiry`, `dns_failure`, `upstream_dependency_down`, `network_loss_or_latency`, `cache_down`, `scheduled_job_overload`), what the severity is (P1 to P4), and which alerts fired.
2. **`alerts.json`**: the Alertmanager webhook shape. Copy the top-level keys of the template; write your own alerts (`alertname`, `instance`, `service`, `severity`, a `summary`, `startsAt`). Every alert needs a unique 16-character hex `fingerprint` you invent. Include one or two alerts that are not part of the fault.
3. **`logs/postgresql.log`, `logs/systemd.log`, `logs/nginx-access.log`, `logs/nginx-error.log`**: all four must exist, each line in its format (copy the template's lines as a pattern). A few dozen lines is enough: calm lines before the incident, the fault lines you will cite, the aftermath. Times are UTC and agree with the alerts.
4. **`changes.json`**: a short list of recent deploys and config changes, each with `time`, `type`, `service`, `description`, `author`. Most are harmless; only add a culprit if the cause is a bad deploy.
5. **`metrics.json`**: do not type it. Write a small `spec.json` outside the repository (start time, minutes, and 2 to 5 values per series), then run:

        python tools/make_metrics.py spec.json incidents/work/work-01/metrics.json

   Include the metric that proves the fault and one or two quiet ones.
6. **`truth.json`**: the answer key. Each group lists the fingerprints of its alerts, the `cause`, the `severity`, and at least 2 `evidence` lines, each with its `file` and the `line` copied exactly from that log. List the leftover fingerprints in `unrelated_alerts`.

## Check your evidence lines

Open your incident with the project's own tool and confirm each evidence line is found and points at the fault, not at noise:

    python -c "from triage.incident import load_incident; from triage.tools import Toolbox; import json; print(json.dumps(Toolbox(load_incident('work','work-01')).search_logs('No space left'), indent=1))"

Change `work-01` and the query to match your incident.

## A good incident

- A person reading only the logs and metrics could reach your answer; nothing in `truth.json` is a guess.
- The alerts are realistic noise too: one symptom alert (high error rate) alongside the root alert.
- Evidence lines name the cause (an error message), not just a symptom.
- The severity matches the real-world impact you would assign.
