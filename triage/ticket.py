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

    Round 1, step 1 (Claude wrote the fields). See docs/ticket-template.md.
    """

    file: str
    line: str = Field(min_length=1)


class Ticket(BaseModel):
    """The ticket the agent files for one group of related alerts.

    Round 1, step 2 (Claude wrote the fields and the one-line title rule). See docs/ticket-template.md.
    """

    title: str = Field(min_length=1, max_length=80)
    severity: Literal["P1", "P2", "P3", "P4"]
    services: list[str] = Field(min_length=1)
    start_time: datetime
    cause: Cause
    cause_summary: str
    confidence: float = Field(ge=0, le=1)
    alerts: list[str]
    evidence: list[Evidence] = Field(min_length=1)
    next_steps: list[str] = Field(min_length=1, max_length=5)

    @field_validator("title")
    @classmethod
    def title_is_one_line(cls, value: str) -> str:
        if "\n" in value or "\r" in value:
            raise ValueError("title must be one line")
        return value
