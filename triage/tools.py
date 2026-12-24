"""The four tools the agent calls, over one incident's files."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from triage.incident import LOG_FILES, Incident

RUNBOOKS = Path(__file__).resolve().parent / "runbooks"
MAX_LINES = 25
MAX_POINTS = 30


class Toolbox:
    def __init__(self, incident: Incident, runbooks: Path = RUNBOOKS):
        self.incident = incident
        self.runbooks = runbooks

    def call(self, name: str, args: dict) -> dict:
        fn = {
            "search_logs": self.search_logs, "get_metric": self.get_metric,
            "recent_changes": self.recent_changes, "read_runbook": self.read_runbook,
        }.get(name)
        if fn is None:
            return {"error": f"unknown tool {name}"}
        try:
            return fn(**args)
        except TypeError as e:
            return {"error": f"bad arguments: {e}"}

    def search_logs(self, query: str, file: str | None = None) -> dict:
        """Search the incident's log files for lines that match the query.

        Returns {"matches": [{"file": ..., "line": ...}], "total_matches": number, "files": LOG_FILES},
        or {"error": ..., "files": LOG_FILES} when the file filter matches no log file.
        """
        files = [f for f in LOG_FILES if file is None or file in f]
        if not files:
            return {"error": f"unknown file {file}", "files": LOG_FILES}
        try:
            pattern = re.compile(query, re.IGNORECASE)
        except re.error:  # not a valid regex, so search for it as plain text
            pattern = re.compile(re.escape(query), re.IGNORECASE)
        hits = [{"file": f, "line": line}
                for f in files for line in self.incident.log_lines(f) if pattern.search(line)]
        return {"matches": hits[:MAX_LINES], "total_matches": len(hits), "files": LOG_FILES}

    def _series(self) -> list[dict]:
        return json.loads((self.incident.path / "metrics.json").read_text(encoding="utf-8"))["series"]

    def get_metric(self, name: str | None = None, instance: str | None = None) -> dict:
        """Without a name, list the metrics available. With one, return the matching series.

        Returns {"available": [...]}, {"series": [...]}, or {"error": ..., "available": [...]}.
        """
        series = self._series()
        if not name:
            labelled = {s["metric"] + json.dumps(s["labels"], sort_keys=True) for s in series}
            return {"available": sorted(labelled)}
        picked = [s for s in series
                  if name.lower() in s["metric"].lower()
                  and (instance is None or instance.lower() in json.dumps(s["labels"]).lower())]
        if not picked:
            return {"error": f"no metric matching {name}", "available": sorted({s["metric"] for s in series})}
        return {"series": [self._summary(s) for s in picked]}

    @staticmethod
    def _summary(series: dict) -> dict:
        """One series with at most MAX_POINTS readable points, and the min and max of all of them."""
        values = series["values"]
        step = max(1, math.ceil(len(values) / MAX_POINTS))
        points = [[datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), v]
                  for t, v in values[::step]]
        numbers = [v for _, v in values]
        return {"metric": series["metric"], "labels": series["labels"], "points": points,
                "min": min(numbers), "max": max(numbers)}

    def recent_changes(self, service: str | None = None) -> dict:
        """List the recent deploys and configuration changes, optionally for one service.

        Returns {"changes": [...]}.
        """
        changes = json.loads((self.incident.path / "changes.json").read_text(encoding="utf-8"))
        if service:
            changes = [c for c in changes if service.lower() in c["service"].lower()]
        return {"changes": changes}

    def read_runbook(self, topic: str | None = None) -> dict:
        """Without a topic, list the runbook topics. With one, return that runbook's text.

        Returns {"topics": [...]}, {"topic": ..., "text": ...}, or {"error": ..., "topics": [...]}.
        """
        topics = sorted(p.stem for p in self.runbooks.glob("*.md"))
        if not topic:
            return {"topics": topics}
        wanted = topic.lower().strip().replace(" ", "-")
        if wanted not in topics:
            close = [t for t in topics if wanted in t or t in wanted]
            return {"error": f"no runbook {topic}", "topics": close or topics}
        return {"topic": wanted, "text": (self.runbooks / f"{wanted}.md").read_text(encoding="utf-8")}


CAUSE_ENUM = [
    "disk_full", "memory_exhaustion", "cpu_saturation", "database_connections_exhausted",
    "database_locks", "bad_deploy_or_config_change", "certificate_expiry", "dns_failure",
    "upstream_dependency_down", "network_loss_or_latency", "cache_down", "scheduled_job_overload",
]

TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "search_logs",
        "description": "Search this incident's logs (nginx access and error, PostgreSQL, systemd) with a case-insensitive regex. Returns matching lines exactly as written; quote them as evidence.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Regex or text to find, e.g. 'No space left|FATAL'."},
            "file": {"type": "string", "description": "Optional filter: nginx-access, nginx-error, postgresql or systemd."}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "get_metric",
        "description": "Read a metric time series (2 minute steps). Call without a name to list the available metrics.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "Metric name or part of it."},
            "instance": {"type": "string", "description": "Optional host filter."}}}}},
    {"type": "function", "function": {
        "name": "recent_changes",
        "description": "List recent deploys and configuration changes, optionally for one service.",
        "parameters": {"type": "object", "properties": {"service": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "read_runbook",
        "description": "Read a runbook by topic. Call without a topic to list topics.",
        "parameters": {"type": "object", "properties": {"topic": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "submit_ticket",
        "description": "Submit one ticket for one group of related alerts. Call once per group. A rejected ticket returns the validation errors; fix it and submit again.",
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string", "description": "One line, at most 80 characters."},
            "severity": {"type": "string", "enum": ["P1", "P2", "P3", "P4"]},
            "services": {"type": "array", "items": {"type": "string"}},
            "start_time": {"type": "string", "description": "ISO 8601 UTC time the fault began."},
            "alerts": {"type": "array", "items": {"type": "string"}, "description": "Fingerprints of the grouped alerts."},
            "cause": {"type": "string", "enum": CAUSE_ENUM},
            "cause_summary": {"type": "string", "description": "One sentence on the likely cause."},
            "confidence": {"type": "number", "description": "0 to 1."},
            "evidence": {"type": "array", "items": {"type": "object", "properties": {
                "file": {"type": "string"}, "line": {"type": "string"}}, "required": ["file", "line"]},
                "description": "Log lines copied exactly from search_logs results."},
            "next_steps": {"type": "array", "items": {"type": "string"}, "description": "1 to 5 actions, most urgent first."}},
            "required": ["title", "severity", "services", "start_time", "alerts", "cause",
                         "cause_summary", "confidence", "evidence", "next_steps"]}}},
]
