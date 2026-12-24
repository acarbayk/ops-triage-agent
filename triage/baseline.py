"""Rule baseline: same service within 10 minutes is one group, keywords map to causes."""

from __future__ import annotations

from datetime import timedelta

from triage.incident import Incident

WINDOW = timedelta(minutes=10)

# (cause, regex), in this order. Given to you: the keyword list is the rule book the functions below use.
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
    """Group alerts: alerts of one service whose start times chain within WINDOW (10 minutes) share a group.

    Takes the alert dicts of an incident and returns a list of groups, each a list of alert dicts.
    """
    return [[a] for a in alerts]


def _alert_text(a: dict) -> str:
    """The alert's name and summary joined by a space, in lower case."""
    return ""


def _log_lines_near(incident: Incident, start, end) -> list[tuple[str, str]]:
    """Log lines whose clock time (hour and minute) falls between start and end.

    Returns (log file, line) pairs, in the order of LOG_FILES.
    """
    return []


def classify(incident: Incident, group: list[dict]) -> tuple[str, list[dict]]:
    """Pick a cause for one group by keyword votes: alert text counts 3, each nearby log line counts 1.

    Returns (cause, evidence), where evidence is [] or one {"file": ..., "line": ...} for the first line
    that voted for the winning cause.
    """
    return DEFAULT_CAUSE, []


def run_baseline(incident: Incident) -> dict:
    """Triage an incident with the rules: one ticket dict per group, wrapped in a run record.

    The record has the keys incident, model ("rule-baseline"), tickets, trace, tool_calls, latency_s,
    tokens_in, tokens_out, cost_usd and error. Each ticket has the keys of triage.ticket.Ticket.
    """
    return {"incident": incident.id, "model": "rule-baseline", "tickets": [], "trace": [],
            "tool_calls": 0, "latency_s": 0.0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0, "error": None}
