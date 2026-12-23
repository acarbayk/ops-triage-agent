"""Scores for one run, and their roll-up. Definitions are in eval/REPORT.md's header text.

- cause accuracy: share of true groups whose matched ticket has the true cause.
- grouping pairwise F1: F1 over pairs of alerts filed on the same ticket, against pairs in the same true group.
- evidence rate: share of true groups whose matched ticket quotes at least one answer-key evidence line.
- severity match: share of true groups whose matched ticket has the true severity.
- fabricated lines: quoted evidence lines that are not in the incident's logs.
"""

from __future__ import annotations

from itertools import combinations
from statistics import mean, pstdev

from triage.incident import LOG_FILES, Incident

METRICS = ["cause_accuracy", "grouping_f1", "evidence_rate", "severity_match"]


def match_tickets(truth_groups: list[dict], tickets: list[dict]) -> dict[int, int | None]:
    """Map each true group to the ticket sharing most alerts with it; a ticket serves one group."""
    pairs = sorted(
        ((len(set(g["alerts"]) & set(t["alerts"])), gi, ti)
         for gi, g in enumerate(truth_groups) for ti, t in enumerate(tickets)),
        reverse=True)
    matched: dict[int, int | None] = {gi: None for gi in range(len(truth_groups))}
    used: set[int] = set()
    for overlap, gi, ti in pairs:
        if overlap and matched[gi] is None and ti not in used:
            matched[gi] = ti
            used.add(ti)
    return matched


def _pairs(groups: list[list[str]]) -> set[frozenset]:
    return {frozenset(p) for g in groups for p in combinations(sorted(set(g)), 2)}


def pairwise_f1(truth_groups: list[list[str]], ticket_groups: list[list[str]]) -> float:
    t, p = _pairs(truth_groups), _pairs(ticket_groups)
    if not t and not p:
        return 1.0
    hit = len(t & p)
    if not hit:
        return 0.0
    precision, recall = hit / len(p), hit / len(t)
    return 2 * precision * recall / (precision + recall)


def log_lines_of(incident: Incident) -> set[tuple[str, str]]:
    return {(rel, ln) for rel in LOG_FILES for ln in incident.log_lines(rel)}


def score_run(incident: Incident, run: dict, run_index: int = 0) -> dict:
    truth = incident.truth()
    groups, tickets = truth["groups"], run["tickets"]
    matched = match_tickets(groups, tickets)
    cause = sev = evid = 0
    for gi, g in enumerate(groups):
        ti = matched[gi]
        if ti is None:
            continue
        t = tickets[ti]
        cause += t["cause"] == g["cause"]
        sev += t["severity"] == g["severity"]
        key = {(e["file"], e["line"]) for e in g["evidence"]}
        evid += any((e["file"], e["line"]) in key for e in t["evidence"])
    n = len(groups)
    real = log_lines_of(incident)
    quoted = [(e["file"], e["line"]) for t in tickets for e in t["evidence"]]
    return {
        "incident": incident.id, "run_index": run_index,
        "groups": n, "cause_correct": cause, "severity_correct": sev, "evidence_hit": evid,
        "cause_accuracy": cause / n, "severity_match": sev / n, "evidence_rate": evid / n,
        "grouping_f1": pairwise_f1([g["alerts"] for g in groups], [t["alerts"] for t in tickets]),
        "tickets": len(tickets),
        "fabricated_lines": sum(q not in real for q in quoted), "quoted_lines": len(quoted),
        "latency_s": run["latency_s"], "cost_usd": run["cost_usd"],
        "tokens_in": run["tokens_in"], "tokens_out": run["tokens_out"],
        "tool_calls": run["tool_calls"], "error": run["error"],
    }


def per_incident(scores: list[dict]) -> dict:
    """Mean over the runs of one incident."""
    keys = [*METRICS, "latency_s", "cost_usd", "tokens_in", "tokens_out", "tool_calls", "fabricated_lines"]
    out = {k: mean(s[k] for s in scores) for k in keys}
    out["runs"] = len(scores)
    return out


def overall(scores: list[dict]) -> dict:
    """Group-weighted rates over every run; means for grouping F1, latency and cost."""
    groups = sum(s["groups"] for s in scores)
    out = {
        "cause_accuracy": sum(s["cause_correct"] for s in scores) / groups,
        "severity_match": sum(s["severity_correct"] for s in scores) / groups,
        "evidence_rate": sum(s["evidence_hit"] for s in scores) / groups,
        "grouping_f1": mean(s["grouping_f1"] for s in scores),
        "latency_s": mean(s["latency_s"] for s in scores),
        "cost_usd": mean(s["cost_usd"] for s in scores),
        "tokens_in": mean(s["tokens_in"] for s in scores),
        "tokens_out": mean(s["tokens_out"] for s in scores),
        "tool_calls": mean(s["tool_calls"] for s in scores),
        "fabricated_lines": sum(s["fabricated_lines"] for s in scores),
        "quoted_lines": sum(s["quoted_lines"] for s in scores),
        "failed_runs": sum(1 for s in scores if s["error"]),
        "runs": len(scores),
    }
    by_run: dict[int, list[dict]] = {}
    for s in scores:
        by_run.setdefault(s["run_index"], []).append(s)
    accs = [sum(s["cause_correct"] for s in v) / sum(s["groups"] for s in v) for v in by_run.values()]
    out["cause_accuracy_per_run"] = accs
    out["cause_accuracy_stdev"] = pstdev(accs)
    return out
