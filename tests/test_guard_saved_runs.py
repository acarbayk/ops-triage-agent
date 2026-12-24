"""Intent source: the captain's ask to write about 60% of the agent's code, with tests guarding each
rewrite so every published score stays true. Fixtures are the committed saved runs (eval/runs for the
test split, eval/dev/v3-super-vl/runs for dev) and the published scores in eval/results.json."""

import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from triage import cli
from triage.agent import Settings, run_agent
from triage.baseline import run_baseline
from triage.incident import ROOT, list_incidents, load_incident
from triage.scoring import overall, score_run
from triage.ticket import Ticket
from triage.tools import Toolbox

TEST_RUNS = ROOT / "eval" / "runs"
DEV_RUNS = ROOT / "eval" / "dev" / "v3-super-vl" / "runs"
RESULTS = json.loads((ROOT / "eval" / "results.json").read_text(encoding="utf-8"))
SCORES = ["cause_accuracy", "grouping_f1", "evidence_rate", "severity_match"]
BUDGET_REFUSAL = "investigation budget used up"


def saved_runs(folder, split):
    """(incident, run index, record) for every saved run file, in a stable order."""
    out = []
    for path in sorted(folder.glob(f"{split}-*/run-*.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        out.append((load_incident(split, path.parent.name), int(path.stem.split("-")[1]) - 1, rec))
    return out


TEST_SAVED = saved_runs(TEST_RUNS, "test")
ALL_SAVED = TEST_SAVED + saved_runs(DEV_RUNS, "dev")


def run_id(item):
    return f"{item[0].id}-run-{item[1] + 1}"


def executed_tool_calls():
    """Non-submit calls the toolbox actually ran (not the ones the loop refused for budget)."""
    return [(inc, t) for inc, _, rec in TEST_SAVED for t in rec["trace"]
            if t["tool"] != "submit_ticket" and BUDGET_REFUSAL not in str(t["result"].get("error", ""))]


def submissions():
    return [t for _, _, rec in ALL_SAVED for t in rec["trace"] if t["tool"] == "submit_ticket"]


class Scripted:
    """A model that gives one recorded call per turn, then stops."""

    def __init__(self, trace):
        calls = [SimpleNamespace(id=f"c{i}", function=SimpleNamespace(name=t["tool"], arguments=json.dumps(t["args"])))
                 for i, t in enumerate(trace)]
        self.turns = iter([[c] for c in calls] + [[]] * 3)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **_):
        msg = SimpleNamespace(content="", tool_calls=next(self.turns) or None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)],
                               usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1))


def outcomes(rec):
    return [t["result"].get("accepted") for t in rec["trace"] if t["tool"] == "submit_ticket"]


# (1) tools ---------------------------------------------------------------------------

def test_recorded_tool_calls_replay_to_the_recorded_result():
    calls = executed_tool_calls()
    assert len(calls) == 148
    for inc, t in calls:
        assert Toolbox(inc).call(t["tool"], t["args"]) == t["result"], (inc.id, t["tool"], t["args"])


# (2) agent loop ----------------------------------------------------------------------

def test_scripted_replay_files_the_recorded_tickets_with_the_same_outcomes():
    assert len(ALL_SAVED) == 75
    for item in ALL_SAVED:
        inc, _, rec = item
        got = run_agent(inc, Settings(model="x"), client=Scripted(rec["trace"]))
        assert got["error"] is None, run_id(item)
        assert outcomes(got) == outcomes(rec), run_id(item)
        assert got["tickets"] == rec["tickets"], run_id(item)


# (3) scorer --------------------------------------------------------------------------

def test_rescoring_the_saved_test_runs_reproduces_the_published_agent_scores():
    assert len(TEST_SAVED) == 45
    got = overall([score_run(inc, rec, k) for inc, k, rec in TEST_SAVED])
    for key in SCORES:
        assert got[key] == pytest.approx(RESULTS["agent"]["overall"][key]), key


# (4) baseline ------------------------------------------------------------------------

def test_baseline_over_the_test_split_reproduces_the_published_baseline_scores():
    scores = []
    for inc in list_incidents("test"):
        rec = run_baseline(inc)
        scores += [score_run(inc, rec, k) for k in range(RESULTS["runs"])]
    got = overall(scores)
    for key in SCORES:
        assert got[key] == pytest.approx(RESULTS["baseline"]["overall"][key]), key


# (5) ticket --------------------------------------------------------------------------

def test_ticket_accepts_and_rejects_the_saved_submissions_on_the_same_field():
    accepted = [t for t in submissions() if t["result"].get("accepted")]
    rejected = [t for t in submissions() if not t["result"].get("accepted")]
    assert (len(accepted), len(rejected)) == (85, 54)
    for t in accepted:
        Ticket.model_validate(t["args"])
    for t in rejected:
        recorded = {e.split(":")[0] for e in t["result"]["errors"]}
        with pytest.raises(ValidationError) as caught:
            Ticket.model_validate(t["args"])
        assert {".".join(map(str, e["loc"])) for e in caught.value.errors()} == recorded, t["args"]


# (6) command line (plan B) ----------------------------------------------------------

def test_cli_baseline_prints_the_baseline_run(capsys):
    assert cli.main(["baseline", "test-01"]) == 0
    assert json.loads(capsys.readouterr().out) == run_baseline(load_incident("test", "test-01"))


def test_cli_run_files_the_recorded_tickets(monkeypatch, capsys):
    inc, _, rec = TEST_SAVED[0]
    monkeypatch.setattr("triage.agent.make_client", lambda settings: Scripted(rec["trace"]))
    assert cli.main(["run", inc.id]) == 0
    assert json.loads(capsys.readouterr().out)["tickets"] == rec["tickets"]


def test_cli_run_saves_the_record_to_a_file(monkeypatch, tmp_path, capsys):
    inc, _, rec = TEST_SAVED[0]
    monkeypatch.setattr("triage.agent.make_client", lambda settings: Scripted(rec["trace"]))
    out = tmp_path / "rec.json"
    assert cli.main(["run", inc.id, "--save", str(out)]) == 0
    assert capsys.readouterr().out == ""
    assert json.loads(out.read_text(encoding="utf-8"))["tickets"] == rec["tickets"]


def test_cli_eval_scores_the_agent_and_baseline_and_writes_the_results(monkeypatch, tmp_path, capsys):
    inc, _, rec = TEST_SAVED[0]
    monkeypatch.setattr("triage.agent.make_client", lambda settings: Scripted(rec["trace"]))
    assert cli.main(["eval", "--split", "test", "--runs", "1", "--only", inc.id, "--out", str(tmp_path)]) == 0
    written = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert written["agent"]["overall"]["cause_accuracy"] == score_run(inc, rec)["cause_accuracy"]
    assert written["baseline"]["overall"]["cause_accuracy"] == pytest.approx(
        RESULTS["baseline"]["per_incident"][inc.id]["cause_accuracy"])
    assert (tmp_path / "REPORT.md").is_file() and "cause accuracy" in capsys.readouterr().out
