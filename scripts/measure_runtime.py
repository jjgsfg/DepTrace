#!/usr/bin/env python3
"""Measure end-to-end analysis wall time on the pinned six-library corpus."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from deptrace.pipeline import analyse_repository
from deptrace.version import __version__


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-dir", default="corpus")
    parser.add_argument("--metadata", default="data/corpus.json")
    parser.add_argument("--output", default="data/results/performance.json")
    parser.add_argument("--max-tags", type=int, default=8)
    args = parser.parse_args()
    metadata = json.loads(Path(args.metadata).read_text(encoding="utf-8"))
    rows = []
    for library in metadata["libraries"]:
        repo = Path(args.corpus_dir) / library["name"]
        started = time.perf_counter()
        analysis = analyse_repository(
            repo,
            ref=library["ref"],
            name=library["name"],
            max_tags=args.max_tags,
            history_days=1095,
        )
        elapsed = time.perf_counter() - started
        record = {
            "name": library["name"],
            "ref": library["ref"],
            "modules": analysis["graph"]["nodes"],
            "edges": analysis["graph"]["edges"],
            "tags": analysis["evolution"]["tag_count"],
            "seconds": round(elapsed, 3),
        }
        rows.append(record)
        print(f"{record['name']}: {record['seconds']:.2f}s")
    total = sum(row["seconds"] for row in rows)
    payload = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "deptrace": __version__,
        },
        "max_tags": args.max_tags,
        "history_days": 1095,
        "rows": rows,
        "total_seconds": round(total, 3),
        "mean_seconds": round(statistics.mean(row["seconds"] for row in rows), 3),
    }
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"total {total:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
