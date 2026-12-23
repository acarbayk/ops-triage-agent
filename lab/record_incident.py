"""Record one lab incident: read alerts, logs and metrics after a fault is injected.

The injected fault is the answer key: truth.json names the cause from lab/answers.json.
Usage (from the lab directory, stack running, fault injected and given time to fire):
    python record_incident.py <cause> <output-dir>
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

LAB = Path(__file__).resolve().parent
QUERIES = {
    "pg_connections_ratio": "sum(pg_stat_activity_count) / 40",
    "pg_locks_waiting": 'sum(pg_locks_count{mode="sharelock"})',
    "up": "up",
}
# log file -> (compose service, substring a line must contain; empty keeps every line)
LOG_SOURCES = {
    "logs/nginx-access.log": ("nginx", " rt="),
    "logs/nginx-error.log": ("nginx", "[error]"),
    "logs/postgresql.log": ("postgres", ""),
    "logs/systemd.log": ("shop-api", ""),
}


def get(url: str):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.load(r)


def compose_logs(service: str) -> list[str]:
    out = subprocess.run(["docker", "compose", "logs", "--no-color", "--no-log-prefix", service],
                         cwd=LAB, capture_output=True, text=True, check=True)
    return out.stdout.splitlines()


def main(cause: str, out: Path) -> None:
    answers = json.loads((LAB / "answers.json").read_text())[cause]
    now = time.time()
    fired = get("http://localhost:9093/api/v2/alerts")
    alerts = [{"status": "firing", "labels": a["labels"], "annotations": a["annotations"],
               "startsAt": a["startsAt"], "endsAt": a["endsAt"], "generatorURL": a["generatorURL"],
               "fingerprint": a["fingerprint"]} for a in fired]
    webhook = {"version": "4", "groupKey": "{}:{}", "truncatedAlerts": 0, "status": "firing",
               "receiver": "ops-triage", "groupLabels": {}, "commonLabels": {}, "commonAnnotations": {},
               "externalURL": "http://alertmanager.example.test:9093", "alerts": alerts}

    (out / "logs").mkdir(parents=True, exist_ok=True)
    kept: dict[str, list[str]] = {}
    for rel, (service, needle) in LOG_SOURCES.items():
        lines = [l for l in compose_logs(service) if needle in l]
        kept[rel] = lines
        (out / rel).write_text("".join(l + "\n" for l in lines), encoding="utf-8")

    series = []
    for name, query in QUERIES.items():
        q = urllib.parse.urlencode({"query": query, "start": now - 1800, "end": now, "step": 60})
        for r in get(f"http://localhost:9090/api/v1/query_range?{q}")["data"]["result"]:
            series.append({"metric": name, "labels": r["metric"], "values": r["values"]})
    evidence = [{"file": rel, "line": l} for rel, lines in kept.items() for l in lines
                if any(p in l for p in answers["evidence_patterns"])][:4]

    (out / "alerts.json").write_text(json.dumps(webhook, indent=2) + "\n")
    (out / "metrics.json").write_text(json.dumps({"step_seconds": 60, "series": series}, indent=2) + "\n")
    (out / "changes.json").write_text("[]\n")
    truth = {"id": out.name, "groups": [{"alerts": [a["fingerprint"] for a in alerts], "cause": cause,
                                         "severity": answers["severity"], "evidence": evidence}],
             "unrelated_alerts": []}
    (out / "truth.json").write_text(json.dumps(truth, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
