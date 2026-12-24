"""Intent: the demo-site part of the ops triage plan. One English static page replays the recorded runs, shows the
held-out scores, holds no model key and calls no server."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "tools"))


def test_committed_data_matches_a_fresh_build(tmp_path, monkeypatch):
    import build_site

    monkeypatch.setattr(build_site, "OUT", tmp_path)
    build_site.build()
    fresh = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    committed = {p.name: p.read_bytes() for p in (SITE / "data").iterdir()}
    assert fresh == committed


def test_every_incident_has_three_recorded_runs_with_a_trace():
    index = json.loads((SITE / "data" / "index.json").read_text())
    assert [i["split"] for i in index].count("test") == 15 and len(index) == 25
    for i in index:
        data = json.loads((SITE / "data" / f"{i['id']}.json").read_text())
        assert len(data["runs"]) == 3, i["id"]
        assert all(r["trace"] for r in data["runs"]), i["id"]


def test_evaluation_data_carries_the_held_out_headline_from_results_json():
    ev = json.loads((SITE / "data" / "eval.json").read_text())
    assert round(ev["test"]["agent"]["overall"]["cause_accuracy"], 3) == 0.941
    assert round(ev["test"]["baseline"]["overall"]["cause_accuracy"], 3) == 0.412


def test_published_files_hold_no_key_and_call_no_other_host():
    for p in SITE.rglob("*"):
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"nvapi-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{20,}", text), p
    for name in ("index.html", "app.js", "replay.js", "style.css"):
        text = (SITE / name).read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), name
    assert "connect-src 'self'" in (SITE / "index.html").read_text()


def test_first_load_is_small():
    import gzip

    total = sum(len(gzip.compress((SITE / n).read_bytes())) for n in ("index.html", "app.js", "replay.js", "style.css"))
    total += len(gzip.compress((SITE / "data" / "index.json").read_bytes()))
    total += len(gzip.compress((SITE / "data" / "test-01.json").read_bytes()))
    assert total < 100_000


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_replay_logic():
    r = subprocess.run(["node", str(ROOT / "tests" / "site_replay.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
