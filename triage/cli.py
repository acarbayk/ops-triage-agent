"""Command line: `python -m triage eval|run|baseline`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from triage.agent import Settings, run_agent
from triage.baseline import run_baseline
from triage.evaluate import evaluate
from triage.incident import ROOT, load_incident


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="triage", description="Ops triage agent")
    sub = ap.add_subparsers(dest="cmd", required=True)

    ev = sub.add_parser("eval", help="score the agent and the rule baseline over a split")
    ev.add_argument("--split", choices=["dev", "test"], required=True)
    ev.add_argument("--runs", type=int, default=3)
    ev.add_argument("--model", help="model name; default is $TRIAGE_MODEL")
    ev.add_argument("--out", type=Path, help="output folder; default eval/ for test, eval/dev/ for dev")
    ev.add_argument("--workers", type=int, default=1)
    ev.add_argument("--only", nargs="*", help="incident ids to run")

    run = sub.add_parser("run", help="triage one incident folder and print its tickets")
    run.add_argument("incident", help="incident id such as dev-01")
    run.add_argument("--model")
    run.add_argument("--save", type=Path, help="write the record here instead of printing it")

    base = sub.add_parser("baseline", help="triage one incident with the rule baseline")
    base.add_argument("incident")

    args = ap.parse_args(argv)
    if args.cmd == "eval":
        out = args.out or ROOT / "eval" / ("dev" if args.split == "dev" else "")
        r = evaluate(args.split, args.runs, Settings.from_env(args.model), out, args.workers, args.only)
        print(f'{r["model"]} {r["split"]}: cause accuracy {r["agent"]["overall"]["cause_accuracy"]:.3f} '
              f'(baseline {r["baseline"]["overall"]["cause_accuracy"]:.3f}); wrote {out}')
        return 0
    inc = load_incident(args.incident.split("-")[0], args.incident)
    rec = run_agent(inc, Settings.from_env(args.model)) if args.cmd == "run" else run_baseline(inc)
    text = json.dumps(rec, indent=1)
    if getattr(args, "save", None):
        args.save.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text)
    return 0
