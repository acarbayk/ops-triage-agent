"""Rule baseline: same service within 10 minutes is one group, keywords map to causes."""

from __future__ import annotations

import re
from datetime import timedelta

from triage.incident import LOG_FILES, Incident, parse_time

WINDOW = timedelta(minutes=10)

# (cause, regex). Matched against alert text first, then log lines near the group.
KEYWORDS = [
    ("disk_full", r"no space left|disk ?space|filesystem|volume.*(fill|full)|enospc"),
    ("memory_exhaustion", r"out of memory|oom|memory|swap"),
    ("database_connections_exhausted", r"too many clients|connection slots|max_connections|connections"),
    ("database_locks", r"deadlock|lock timeout|waiting for \w*lock|locks"),
    ("certificate_expiry", r"certificate|ssl_do_handshake|expired"),
    ("dns_failure", r"could not be resolved|name resolution|servfail|dns"),
    ("cache_down", r"redis|cache"),
    ("network_loss_or_latency", r"packet ?loss|retransmit|icmp|network|latency spike"),
    ("scheduled_job_overload", r"cron|timer|nightly|scheduled|batch job"),
    ("cpu_saturation", r"cpu|load average"),
    ("bad_deploy_or_config_change", r"deploy|rollout|config|release"),
    ("upstream_dependency_down", r"connection refused|upstream|gateway|payment|timed out"),
]
DEFAULT_CAUSE = "upstream_dependency_down"
SEVERITY = {"critical": "P1", "warning": "P2", "info": "P4"}


def group_alerts(alerts: list[dict]) -> list[list[dict]]:
    """Alerts of one service whose start times chain within 10 minutes share a group."""
    groups: list[list[dict]] = []
    by_service: dict[str, list[dict]] = {}
    for a in sorted(alerts, key=lambda a: a["startsAt"]):
        by_service.setdefault(a["labels"].get("service", ""), []).append(a)
    for service_alerts in by_service.values():
        current = [service_alerts[0]]
        for a in service_alerts[1:]:
            if parse_time(a["startsAt"]) - parse_time(current[-1]["startsAt"]) <= WINDOW:
                current.append(a)
            else:
                groups.append(current)
                current = [a]
        groups.append(current)
    return groups


def _alert_text(a: dict) -> str:
    return f'{a["labels"].get("alertname", "")} {a.get("annotations", {}).get("summary", "")}'.lower()


def _log_lines_near(incident: Incident, start, end) -> list[tuple[str, str]]:
    """Log lines whose clock time falls in the window. Matches the minute only: each incident spans less than a day."""
    minutes = set()
    t = start
    while t <= end:
        minutes.add(t.strftime("%H:%M"))
        t += timedelta(minutes=1)
    out = []
    for rel in LOG_FILES:
        for ln in incident.log_lines(rel):
            m = re.search(r"(\d{2}:\d{2}):\d{2}", ln)
            if m and m.group(1) in minutes:
                out.append((rel, ln))
    return out


def classify(incident: Incident, group: list[dict]) -> tuple[str, list[dict]]:
    """Cause by keyword votes: alert text counts 3, each nearby log line counts 1."""
    start = min(parse_time(a["startsAt"]) for a in group)
    votes = {cause: 0 for cause, _ in KEYWORDS}
    first_line: dict[str, tuple[str, str]] = {}
    for cause, rx in KEYWORDS:
        pat = re.compile(rx, re.I)
        votes[cause] += 3 * sum(1 for a in group if pat.search(_alert_text(a)))
        for rel, ln in _log_lines_near(incident, start, start + WINDOW):
            if pat.search(ln):
                votes[cause] += 1
                first_line.setdefault(cause, (rel, ln))
    best = max(votes.values())
    cause = next((c for c, _ in KEYWORDS if votes[c] == best), DEFAULT_CAUSE) if best else DEFAULT_CAUSE
    evidence = [{"file": f, "line": ln} for f, ln in [first_line[cause]]] if cause in first_line else []
    return cause, evidence


def run_baseline(incident: Incident) -> dict:
    tickets = []
    for group in group_alerts(incident.alerts):
        cause, evidence = classify(incident, group)
        severity = min((SEVERITY.get(a["labels"].get("severity"), "P3") for a in group))
        start = min(parse_time(a["startsAt"]) for a in group)
        services = sorted({a["labels"].get("service", "unknown") for a in group})
        tickets.append({
            "title": f'{cause.replace("_", " ")} on {", ".join(services)}'[:80],
            "severity": severity, "services": services,
            "start_time": start.isoformat().replace("+00:00", "Z"),
            "alerts": [a["fingerprint"] for a in group], "cause": cause,
            "cause_summary": f"Keyword match for {cause}.", "confidence": 0.5,
            "evidence": evidence, "next_steps": ["Check the runbook for this cause."],
        })
    return {"incident": incident.id, "model": "rule-baseline", "tickets": tickets, "trace": [],
            "tool_calls": 0, "latency_s": 0.0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0, "error": None}
