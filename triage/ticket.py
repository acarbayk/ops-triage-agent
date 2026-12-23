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
    file: str
    line: str = Field(min_length=1)


class Ticket(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    severity: Literal["P1", "P2", "P3", "P4"]
    services: list[str] = Field(min_length=1)
    start_time: datetime
    alerts: list[str] = Field(min_length=1)
    cause: Cause
    cause_summary: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(min_length=1)
    next_steps: list[str] = Field(min_length=1, max_length=5)

    @field_validator("title")
    @classmethod
    def one_line(cls, v: str) -> str:
        if "\n" in v:
            raise ValueError("title must be one line")
        return v
