"""Load one incident folder (the files an agent may see; never truth.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCIDENTS = ROOT / "incidents"
LOG_FILES = ["logs/nginx-access.log", "logs/nginx-error.log", "logs/postgresql.log", "logs/systemd.log"]


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


@dataclass
class Incident:
    id: str
    split: str
    path: Path
    alerts: list[dict]

    @property
    def fingerprints(self) -> list[str]:
        return [a["fingerprint"] for a in self.alerts]

    def log_lines(self, rel: str) -> list[str]:
        return (self.path / rel).read_text(encoding="utf-8").splitlines()

    def truth(self) -> dict:
        """The answer key. Only the scorer calls this."""
        return json.loads((self.path / "truth.json").read_text(encoding="utf-8"))


def load_incident(split: str, iid: str, root: Path = INCIDENTS) -> Incident:
    path = root / split / iid
    webhook = json.loads((path / "alerts.json").read_text(encoding="utf-8"))
    return Incident(id=iid, split=split, path=path, alerts=webhook["alerts"])


def list_incidents(split: str, root: Path = INCIDENTS) -> list[Incident]:
    return [load_incident(split, p.name, root) for p in sorted((root / split).iterdir()) if p.is_dir()]
