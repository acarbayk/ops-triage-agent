"""Intent source: the incident-set brief (25 incidents, 10 dev and 15 test, the file
set, 1-4 unrelated alerts, 3-5 two-fault incidents, fixed 12 causes, invented names)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import generate_incidents as gen  # noqa: E402
import validate_incidents as val  # noqa: E402


def test_committed_set_meets_the_spec():
    assert val.validate() == []


def test_committed_files_are_what_the_generator_produces():
    for spec in gen.S:
        iid, split, webhook, logs, metrics, changes, truth = gen.build_incident(spec)
        d = ROOT / "incidents" / split / iid
        assert json.loads((d / "truth.json").read_text(encoding="utf-8")) == json.loads(json.dumps(truth))
        assert json.loads((d / "alerts.json").read_text(encoding="utf-8")) == json.loads(json.dumps(webhook))
        assert json.loads((d / "changes.json").read_text(encoding="utf-8")) == changes
        for kind, rel in gen.LOG_FILES.items():
            expected = "".join(l + chr(10) for _, l in sorted(logs.get(kind, []), key=lambda r: (r[0], r[1])))
            assert (d / rel).read_text(encoding="utf-8") == expected, (iid, rel)


def test_fixed_cause_list_has_twelve_and_generator_agrees_with_validator():
    assert len(val.CAUSES) == 12
    assert set(gen.CAUSES) == val.CAUSES == set(gen.BUILDERS)


def test_every_cause_appears_in_the_dev_split():
    dev = {g["cause"] for p in (ROOT / "incidents/dev").glob("*/truth.json")
           for g in json.loads(p.read_text(encoding="utf-8"))["groups"]}
    assert dev == val.CAUSES


def test_lab_has_one_fault_script_and_answer_per_cause():
    answers = json.loads((ROOT / "lab/answers.json").read_text(encoding="utf-8"))
    scripts = {p.stem for p in (ROOT / "lab/faults").glob("*.sh")}
    assert set(answers) == scripts == val.CAUSES
