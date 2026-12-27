"""Intent source: the ask that running tools/generate_incidents.py rebuilds the 25 generated
incidents without touching the hand-written incidents in incidents/work/, uncommitted ones
included. The generator runs against a copy of incidents/ in a temporary folder."""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import generate_incidents as gen  # noqa: E402


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    out = tmp_path / "incidents"
    shutil.copytree(ROOT / "incidents", out)
    monkeypatch.setattr(gen, "OUT", out)
    return out


def test_rebuild_leaves_work_alone_including_uncommitted_drafts(tree):
    draft = tree / "work" / "work-99"
    (draft / "logs").mkdir(parents=True)
    (draft / "truth.json").write_text('{"draft": true}\n', encoding="utf-8")
    (draft / "logs" / "systemd.log").write_text("Nov 04 03:00:00 web-1 app[1]: half written\n", encoding="utf-8")
    with (tree / "work" / "work-01" / "changes.json").open("a", encoding="utf-8") as f:
        f.write("uncommitted edit\n")
    before = snapshot(tree / "work")

    gen.main()

    assert snapshot(tree / "work") == before


def test_rebuild_rewrites_dev_and_test_exactly_as_committed(tree):
    committed = {split: snapshot(ROOT / "incidents" / split) for split in ("dev", "test")}
    (tree / "dev" / "dev-99").mkdir()
    (tree / "dev" / "dev-99" / "truth.json").write_text("{}\n", encoding="utf-8")
    (tree / "test" / "test-01" / "truth.json").write_text("{}\n", encoding="utf-8")

    gen.main()

    assert {split: snapshot(tree / split) for split in ("dev", "test")} == committed
    assert len(list((tree / "dev").iterdir())) + len(list((tree / "test").iterdir())) == 25
