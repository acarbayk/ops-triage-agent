"""Intent source: the captain's ask to write hand-written incidents themselves (incidents/work) and keep
the set valid: same files, Alertmanager fields, log formats, verbatim evidence and invented-name rules
as dev and test, but no count or two-fault rule. Fixtures are copies of committed dev incidents."""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_metrics  # noqa: E402
import validate_incidents as val  # noqa: E402

from triage.incident import load_incident  # noqa: E402
from triage.tools import Toolbox  # noqa: E402


@pytest.fixture
def tree(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "incidents", tmp_path / "incidents", ignore=shutil.ignore_patterns("work"))
    monkeypatch.setattr(val, "INCIDENTS", tmp_path / "incidents")
    return tmp_path / "incidents"


def add_work(tree, source, name):
    shutil.copytree(tree / "dev" / source, tree / "work" / name)
    return tree / "work" / name


def test_a_work_split_of_any_size_and_fault_mix_is_valid(tree):
    add_work(tree, "dev-01", "work-01")  # one fault
    add_work(tree, "dev-08", "work-02")  # two faults
    add_work(tree, "dev-08", "work-03")  # a second two-fault one: no two-fault limit applies
    assert val.validate() == []


def test_work_incident_with_an_invented_evidence_line_is_rejected(tree):
    d = add_work(tree, "dev-01", "work-01")
    truth = json.loads((d / "truth.json").read_text(encoding="utf-8"))
    truth["groups"][0]["evidence"][0]["line"] += " (edited)"
    (d / "truth.json").write_text(json.dumps(truth), encoding="utf-8")
    assert any("work/work-01: evidence line not found" in p for p in val.validate())


def test_work_incident_with_a_missing_file_or_a_real_company_name_is_rejected(tree):
    d = add_work(tree, "dev-01", "work-01")
    (d / "changes.json").unlink()
    add = add_work(tree, "dev-02", "work-02")
    (add / "logs" / "systemd.log").open("a", encoding="utf-8").write("Nov 04 03:00:00 web-1 app[1]: evren\n")
    problems = val.validate()
    assert "work/work-01: missing changes.json" in problems
    assert any("work/work-02" in p and "forbidden name" in p for p in problems)


def test_metrics_helper_writes_a_file_the_metric_tool_reads(tmp_path):
    spec = {"start": "2026-11-04T02:30:00Z", "minutes": 60, "series": [
        {"metric": "node_filesystem_avail_ratio", "labels": {"instance": "db-1", "mountpoint": "/var/lib/postgresql"},
         "values": [0.21, 0.21, 0.05, 0.02]}]}
    out = make_metrics.build_metrics(spec)
    values = out["series"][0]["values"]
    assert out["step_seconds"] == 120 and len(values) == 31
    assert values[0] == [1793759400, 0.21] and values[-1] == [1793763000, 0.02]
    assert values[20][1] == pytest.approx(0.05, abs=1e-3)  # the third anchor sits two thirds along
    d = tmp_path / "work" / "work-01"
    shutil.copytree(ROOT / "incidents/dev/dev-01", d)
    (d / "metrics.json").write_text(json.dumps(out), encoding="utf-8")
    inc = load_incident("work", "work-01", tmp_path)
    series = Toolbox(inc).get_metric("filesystem_avail", instance="db-1")["series"][0]
    assert series["min"] == 0.02 and series["max"] == 0.21


def test_metrics_helper_needs_two_values_per_series():
    with pytest.raises(ValueError):
        make_metrics.build_metrics({"start": "2026-11-04T02:30:00Z", "minutes": 10,
                                    "series": [{"metric": "m", "labels": {}, "values": [1]}]})
