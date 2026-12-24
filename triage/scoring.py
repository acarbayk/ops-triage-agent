"""Scores for one run, and their roll-up. Definitions are in eval/REPORT.md's header text.

- cause accuracy: share of true groups whose matched ticket has the true cause.
- grouping pairwise F1: F1 over pairs of alerts filed on the same ticket, against pairs in the same true group.
- evidence rate: share of true groups whose matched ticket quotes at least one answer-key evidence line.
- severity match: share of true groups whose matched ticket has the true severity.
- fabricated lines: quoted evidence lines that are not in the incident's logs.
"""

from __future__ import annotations

from triage.incident import Incident

METRICS = ["cause_accuracy", "grouping_f1", "evidence_rate", "severity_match"]




def match_tickets(truth_groups: list[dict], tickets: list[dict]) -> dict[int, int | None]:
    """Map each true group (by index) to the index of the ticket sharing most alerts with it.

    A ticket serves one group only; a group with no overlapping ticket maps to None.
    """
    return {gi: None for gi in range(len(truth_groups))}


def _pairs(groups: list[list[str]]) -> set[frozenset]:
    """Every pair of alert fingerprints that sit in the same group."""
    return set()


def pairwise_f1(truth_groups: list[list[str]], ticket_groups: list[list[str]]) -> float:
    """F1 of the alert pairs filed together against the alert pairs truly together.

    1.0 when both sides have no pairs, 0.0 when none of the pairs agree.
    """
    return 0.0


def log_lines_of(incident: Incident) -> set[tuple[str, str]]:
    """Every (log file, line) of the incident, to check that quoted evidence is real."""
    return set()


def score_run(incident: Incident, run: dict, run_index: int = 0) -> dict:
    """Score one run (its tickets) against the incident's answer key.

    Returns a dict with: incident, run_index, groups, cause_correct, severity_correct, evidence_hit,
    cause_accuracy, severity_match, evidence_rate, grouping_f1, tickets, fabricated_lines, quoted_lines,
    latency_s, cost_usd, tokens_in, tokens_out, tool_calls, error.
    """
    return {
        "incident": incident.id, "run_index": run_index,
        "groups": 0, "cause_correct": 0, "severity_correct": 0, "evidence_hit": 0,
        "cause_accuracy": 0.0, "severity_match": 0.0, "evidence_rate": 0.0, "grouping_f1": 0.0,
        "tickets": 0, "fabricated_lines": 0, "quoted_lines": 0,
        "latency_s": run["latency_s"], "cost_usd": run["cost_usd"],
        "tokens_in": run["tokens_in"], "tokens_out": run["tokens_out"],
        "tool_calls": run["tool_calls"], "error": run["error"],
    }


def per_incident(scores: list[dict]) -> dict:
    """Mean over the runs of one incident, for each of METRICS and latency_s, cost_usd, tokens_in,
    tokens_out, tool_calls and fabricated_lines, plus "runs" (the number of runs)."""
    keys = [*METRICS, "latency_s", "cost_usd", "tokens_in", "tokens_out", "tool_calls", "fabricated_lines"]
    return {**{k: 0.0 for k in keys}, "runs": len(scores)}


def overall(scores: list[dict]) -> dict:
    """Roll all runs up. Cause accuracy, severity match and evidence rate are group-weighted (total correct
    over total groups); grouping_f1, latency_s, cost_usd, tokens_in, tokens_out and tool_calls are means.

    Also returns fabricated_lines and quoted_lines (sums), failed_runs (runs with an error), runs,
    cause_accuracy_per_run (one cause accuracy per run_index) and cause_accuracy_stdev (population
    standard deviation of those).
    """
    keys = ["cause_accuracy", "severity_match", "evidence_rate", "grouping_f1", "latency_s", "cost_usd",
            "tokens_in", "tokens_out", "tool_calls", "fabricated_lines", "quoted_lines", "failed_runs"]
    return {**{k: 0.0 for k in keys}, "runs": len(scores),
            "cause_accuracy_per_run": [], "cause_accuracy_stdev": 0.0}
