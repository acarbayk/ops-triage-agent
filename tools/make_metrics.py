"""Write an incident's metrics.json from a few values per series.

Usage:  python tools/make_metrics.py spec.json incidents/work/work-01/metrics.json

spec.json:
  {"start": "2026-11-04T02:30:00Z", "minutes": 60,
   "series": [{"metric": "node_filesystem_avail_ratio",
               "labels": {"instance": "db-1", "mountpoint": "/var/lib/postgresql"},
               "values": [0.21, 0.21, 0.05, 0.02]}]}

Each series' values are spread evenly over the window and joined by straight lines,
sampled every 2 minutes like the generated incidents.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

STEP_SECONDS = 120


def build_metrics(spec: dict) -> dict:
    start = int(datetime.fromisoformat(spec["start"].replace("Z", "+00:00")).timestamp())
    steps = spec["minutes"] * 60 // STEP_SECONDS + 1
    series = []
    for s in spec["series"]:
        anchors = s["values"]
        if len(anchors) < 2:
            raise ValueError(f'{s["metric"]}: give at least two values')
        values = []
        for i in range(steps):
            pos = i / (steps - 1) * (len(anchors) - 1)
            lo = min(int(pos), len(anchors) - 2)
            v = anchors[lo] + (anchors[lo + 1] - anchors[lo]) * (pos - lo)
            values.append([start + i * STEP_SECONDS, round(v, 4)])
        series.append({"metric": s["metric"], "labels": s["labels"], "values": values})
    return {"step_seconds": STEP_SECONDS, "series": series}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    Path(sys.argv[2]).write_text(json.dumps(build_metrics(spec)), encoding="utf-8", newline="\n")
