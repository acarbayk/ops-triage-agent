"""The ticket the agent submits. Fields follow docs/ticket-template.md."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Cause = Literal[
    "disk_full", "memory_exhaustion", "cpu_saturation", "database_connections_exhausted",
    "database_locks", "bad_deploy_or_config_change", "certificate_expiry", "dns_failure",
    "upstream_dependency_down", "network_loss_or_latency", "cache_down", "scheduled_job_overload",
]
CAUSES: tuple[str, ...] = Cause.__args__  # type: ignore[attr-defined]


class Evidence(BaseModel):
    """One log line that backs up the cause: the file it came from and the line, copied exactly.

    Round 1, step 1 (Kaya writes the fields). See docs/ticket-template.md.
    """


class Ticket(BaseModel):
    """The ticket the agent files for one group of related alerts.

    Round 1, step 2 (Kaya writes the fields and the one-line title rule). See docs/ticket-template.md.
    """
