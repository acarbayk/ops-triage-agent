"""Check the incident set against the evaluation-set spec. Exit 1 on any problem."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCIDENTS = ROOT / "incidents"

CAUSES = {
    "disk_full", "memory_exhaustion", "cpu_saturation",
    "database_connections_exhausted", "database_locks",
    "bad_deploy_or_config_change", "certificate_expiry", "dns_failure",
    "upstream_dependency_down", "network_loss_or_latency", "cache_down",
    "scheduled_job_overload",
}
SEVERITIES = {"P1", "P2", "P3", "P4"}
LOGS = ["logs/nginx-access.log", "logs/nginx-error.log", "logs/postgresql.log", "logs/systemd.log"]
SPLIT_SIZE = {"dev": 10, "test": 15}

NGINX_ACCESS = re.compile(r'^\S+ - - \[\d{2}/\w{3}/\d{4}:\d{2}:\d{2}:\d{2} \+0000\] "[A-Z]+ \S+ HTTP/1\.1" \d{3} \d+ ')
NGINX_ERROR = re.compile(r"^\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2} \[\w+\] \d+#\d+: ")
POSTGRES = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3} UTC \[\d+\] ")
SYSTEMD = re.compile(r"^\w{3} [ \d]\d \d{2}:\d{2}:\d{2} \S+ \S+: ")
FORMAT = {LOGS[0]: NGINX_ACCESS, LOGS[1]: NGINX_ERROR, LOGS[2]: POSTGRES, LOGS[3]: SYSTEMD}
FORBIDDEN = re.compile(r"veriteknik|evren", re.I)


def validate() -> list[str]:
    problems: list[str] = []
    two_fault = 0
    for split, size in SPLIT_SIZE.items():
        dirs = sorted(p for p in (INCIDENTS / split).iterdir() if p.is_dir())
        if len(dirs) != size:
            problems.append(f"{split}: expected {size} incidents, found {len(dirs)}")
        for d in dirs:
            problems += _incident(d, split)
            truth = json.loads((d / "truth.json").read_text(encoding="utf-8"))
            if len(truth["groups"]) == 2:
                two_fault += 1
    if not 3 <= two_fault <= 5:
        problems.append(f"two-fault incidents: expected 3 to 5, found {two_fault}")
    # incidents/work is optional: hand-written incidents, any number, any mix of one or two faults.
    work = INCIDENTS / "work"
    if work.is_dir():
        for d in sorted(p for p in work.iterdir() if p.is_dir()):
            problems += _incident(d, "work")
    return problems


def _incident(d: Path, split: str) -> list[str]:
    p: list[str] = []
    name = f"{split}/{d.name}"
    for rel in ["alerts.json", "metrics.json", "changes.json", "truth.json", *LOGS]:
        if not (d / rel).is_file():
            p.append(f"{name}: missing {rel}")
    if p:
        return p
    alerts = json.loads((d / "alerts.json").read_text(encoding="utf-8"))
    truth = json.loads((d / "truth.json").read_text(encoding="utf-8"))
    for key in ("version", "groupKey", "status", "receiver", "alerts", "commonLabels", "externalURL"):
        if key not in alerts:
            p.append(f"{name}: alerts.json lacks Alertmanager key {key}")
    fps = [a["fingerprint"] for a in alerts["alerts"]]
    if len(set(fps)) != len(fps):
        p.append(f"{name}: duplicate alert fingerprints")
    for a in alerts["alerts"]:
        if not {"status", "labels", "annotations", "startsAt", "endsAt", "fingerprint"} <= a.keys():
            p.append(f"{name}: alert missing webhook fields")
    grouped = [fp for g in truth["groups"] for fp in g["alerts"]]
    unrelated = truth["unrelated_alerts"]
    if split != "work" and not 1 <= len(unrelated) <= 4:
        p.append(f"{name}: expected 1 to 4 unrelated alerts, found {len(unrelated)}")
    if sorted(grouped + unrelated) != sorted(fps):
        p.append(f"{name}: truth does not account for every alert exactly once")
    if not 1 <= len(truth["groups"]) <= 2:
        p.append(f"{name}: expected 1 or 2 faults")
    log_text = {rel: (d / rel).read_text(encoding="utf-8") for rel in LOGS}
    for rel, text in log_text.items():
        lines = text.splitlines()
        for ln in lines:
            if not FORMAT[rel].match(ln):
                p.append(f"{name}: {rel} line not in its format: {ln[:70]}")
                break
    for g in truth["groups"]:
        if g["cause"] not in CAUSES:
            p.append(f"{name}: cause {g['cause']} not in the fixed list")
        if g["severity"] not in SEVERITIES:
            p.append(f"{name}: bad severity {g['severity']}")
        if len(g["evidence"]) < 2:
            p.append(f"{name}: group {g['cause']} has fewer than 2 evidence lines")
        for e in g["evidence"]:
            if e["line"] not in log_text.get(e["file"], "").splitlines():
                p.append(f"{name}: evidence line not found in {e['file']}: {e['line'][:60]}")
    for f in d.rglob("*"):
        if f.is_file() and FORBIDDEN.search(f.read_text(encoding="utf-8")):
            p.append(f"{name}: forbidden name in {f.name}")
    return p


if __name__ == "__main__":
    issues = validate()
    print("\n".join(issues) if issues else "incident set valid")
    sys.exit(1 if issues else 0)
