"""Run the agent and the baseline over a split, score both, write results.json and REPORT.md."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from triage.agent import Settings, run_agent
from triage.baseline import run_baseline
from triage.incident import Incident, list_incidents
from triage.scoring import overall, per_incident, score_run


def evaluate(split: str, runs: int, settings: Settings, out: Path, workers: int = 1,
             only: list[str] | None = None, client=None, root: Path | None = None) -> dict:
    incidents = list_incidents(split, *([root] if root else []))
    if only:
        incidents = [i for i in incidents if i.id in only]
    run_dir = out / "runs"
    run_dir.mkdir(parents=True, exist_ok=True)

    def one(job: tuple[Incident, int]) -> tuple[str, int, dict, dict]:
        inc, k = job
        rec = run_agent(inc, settings, client=client)
        (run_dir / inc.id).mkdir(exist_ok=True)
        (run_dir / inc.id / f"run-{k + 1}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8", newline="\n")
        return inc.id, k, rec, score_run(inc, rec, k)

    jobs = [(inc, k) for inc in incidents for k in range(runs)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        agent_scores = [r[3] for r in pool.map(one, jobs)]

    base_scores = []
    for inc in incidents:
        rec = run_baseline(inc)
        for k in range(runs):
            base_scores.append(score_run(inc, rec, k))

    def section(scores: list[dict]) -> dict:
        return {"overall": overall(scores),
                "per_incident": {i.id: per_incident([s for s in scores if s["incident"] == i.id]) for i in incidents}}

    results = {
        "model": settings.model, "base_url": settings.base_url, "date": date.today().isoformat(),
        "split": split, "runs": runs, "incidents": [i.id for i in incidents],
        "price_per_million_tokens_usd": {"input": settings.price_in, "output": settings.price_out},
        "agent": section(agent_scores), "baseline": section(base_scores),
    }
    (out / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8", newline="\n")
    (out / "REPORT.md").write_text(render_report(results), encoding="utf-8", newline="\n")
    return results


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def render_report(r: dict) -> str:
    a, b = r["agent"], r["baseline"]
    ao, bo = a["overall"], b["overall"]
    rows = [
        ("Cause accuracy (headline)", pct(ao["cause_accuracy"]), pct(bo["cause_accuracy"])),
        ("Grouping pairwise F1", f'{ao["grouping_f1"]:.3f}', f'{bo["grouping_f1"]:.3f}'),
        ("Evidence rate", pct(ao["evidence_rate"]), pct(bo["evidence_rate"])),
        ("Severity match", pct(ao["severity_match"]), pct(bo["severity_match"])),
        ("Latency per run", f'{ao["latency_s"]:.1f} s', f'{bo["latency_s"]:.2f} s'),
        ("Cost per run", f'${ao["cost_usd"]:.4f}', "$0"),
    ]
    out = [
        f'# Evaluation report: {r["split"]} split', "",
        f'- Model: `{r["model"]}` through an OpenAI-compatible endpoint',
        f'- Date: {r["date"]}',
        f'- Incidents: {len(r["incidents"])} in the {r["split"]} split, {r["runs"]} runs each ({ao["runs"]} agent runs)',
        f'- Cause accuracy per run: {", ".join(pct(x) for x in ao["cause_accuracy_per_run"])} '
        f'(standard deviation {100 * ao["cause_accuracy_stdev"]:.1f} points)',
        f'- Runs that failed with an API or loop error: {ao["failed_runs"]}',
        f'- Evidence lines quoted that are not in the logs: {ao["fabricated_lines"]} of {ao["quoted_lines"]}',
        f'- Mean tool calls per run: {ao["tool_calls"]:.1f} (limit 8); mean tokens per run: '
        f'{ao["tokens_in"]:.0f} in, {ao["tokens_out"]:.0f} out',
        "", "## Overall", "", "| Score | Agent | Rule baseline |", "|---|---|---|",
        *[f"| {n} | {x} | {y} |" for n, x, y in rows], "",
        "Cost is tokens times the price per million tokens in `results.json`; the NVIDIA trial key "
        "charges nothing, so it is zero unless a price is set.", "",
        "## Per incident", "",
        "Each cell is agent / baseline, averaged over the runs of that incident.", "",
        "| Incident | Cause accuracy | Grouping F1 | Evidence rate | Severity match | Latency (s) | Cost ($) |",
        "|---|---|---|---|---|---|---|",
    ]
    for iid in r["incidents"]:
        x, y = a["per_incident"][iid], b["per_incident"][iid]
        out.append(
            f'| {iid} | {pct(x["cause_accuracy"])} / {pct(y["cause_accuracy"])} '
            f'| {x["grouping_f1"]:.2f} / {y["grouping_f1"]:.2f} '
            f'| {pct(x["evidence_rate"])} / {pct(y["evidence_rate"])} '
            f'| {pct(x["severity_match"])} / {pct(y["severity_match"])} '
            f'| {x["latency_s"]:.1f} / {y["latency_s"]:.2f} | {x["cost_usd"]:.4f} / 0 |')
    out += ["", "## How the scores are defined", "",
            "- **Cause accuracy:** share of true groups whose matching ticket has the true cause. A ticket matches the true group it shares most alerts with; a group with no ticket is wrong.",
            "- **Grouping pairwise F1:** F1 over pairs of alerts placed on the same ticket, against pairs in the same true group. Unrelated alerts must stay out of tickets with fault alerts.",
            "- **Evidence rate:** share of true groups whose matching ticket quotes at least one answer-key evidence line exactly.",
            "- **Severity match:** share of true groups whose matching ticket has the true severity.",
            "- **Latency and cost:** mean per run. Latency is wall-clock time of the whole tool-calling run.",
            "- **Rule baseline:** alerts of the same service within 10 minutes form one group; keywords in the alert text and nearby log lines choose the cause.", ""]
    return "\n".join(out)
