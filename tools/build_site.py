"""Build the static demo data in site/data from the incident set and the recorded runs.

Run from the repo root: python tools/build_site.py. The output is deterministic; the test in
tests/test_site.py fails when the committed site/data is stale.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "data"
RUN_DIRS = {"test": ROOT / "eval" / "runs", "dev": ROOT / "eval" / "dev" / "v3-super-vl" / "runs"}
RESULTS = {"test": ROOT / "eval" / "results.json", "dev": ROOT / "eval" / "dev" / "v3-super-vl" / "results.json"}


def write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n")


def alert_view(a: dict) -> dict:
    return {
        "fingerprint": a["fingerprint"],
        "alertname": a["labels"].get("alertname", ""),
        "service": a["labels"].get("service", ""),
        "instance": a["labels"].get("instance", ""),
        "severity": a["labels"].get("severity", ""),
        "summary": a.get("annotations", {}).get("summary", ""),
        "startsAt": a.get("startsAt", ""),
    }


def build() -> None:
    index = []
    for split in ("dev", "test"):
        for inc in sorted((ROOT / "incidents" / split).iterdir()):
            truth = json.loads((inc / "truth.json").read_text(encoding="utf-8"))
            alerts = json.loads((inc / "alerts.json").read_text(encoding="utf-8"))["alerts"]
            runs = []
            for f in sorted((RUN_DIRS[split] / inc.name).glob("run-*.json")):
                r = json.loads(f.read_text(encoding="utf-8"))
                runs.append({k: r[k] for k in ("tickets", "trace", "final_message", "latency_s", "tokens_in", "tokens_out", "error")})
            data = {"id": inc.name, "split": split, "alerts": [alert_view(a) for a in alerts],
                    "groups": truth["groups"], "unrelated": truth["unrelated_alerts"], "runs": runs}
            write(OUT / f"{inc.name}.json", data)
            index.append({"id": inc.name, "split": split, "alerts": len(alerts), "groups": len(truth["groups"]),
                          "causes": sorted({g["cause"] for g in truth["groups"]}),
                          "services": sorted({a["labels"].get("service", "") for a in alerts})})
    write(OUT / "index.json", index)
    ev = {}
    for split, p in RESULTS.items():
        r = json.loads(p.read_text(encoding="utf-8"))
        ev[split] = {k: r[k] for k in ("model", "date", "runs", "incidents", "agent", "baseline")}
    write(OUT / "eval.json", ev)


if __name__ == "__main__":
    build()
