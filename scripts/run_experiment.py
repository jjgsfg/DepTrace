#!/usr/bin/env python3
"""Run the pinned multi-repository DepTrace experiment and save all results."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from deptrace.gitio import list_release_tags, resolve_ref
from deptrace.pipeline import analyse_repository
from deptrace.report import build_markdown, build_report
from deptrace.validation import evaluate_repository

VALIDATION_CUTOFFS = ["2024-06-30", "2025-01-31", "2025-08-31"]


def _latest_release_by_date(repo: Path, until: str) -> dict[str, Any] | None:
    tags = list_release_tags(repo, until=until, limit=None)
    if not tags:
        return None
    return max(tags, key=lambda tag: (tag["commit_date"], tag["version"]))


def _aggregate(observations: list[dict[str, Any]]) -> dict[str, Any]:
    aggregate: dict[str, Any] = {}
    for variant in ("local", "propagated"):
        values: dict[str, list[float]] = {
            "auc": [],
            "precision_at_k": [],
            "recall_at_k": [],
            "spearman": [],
        }
        for observation in observations:
            metrics = observation["metrics"][variant]
            for key in values:
                value = metrics.get(key)
                if value is not None:
                    values[key].append(float(value))
        aggregate[variant] = {
            "n_auc": len(values["auc"]),
            "n_recall": len(values["recall_at_k"]),
            **{
                f"{key}_mean": statistics.mean(items) if items else None
                for key, items in values.items()
            },
            **{
                f"{key}_std": statistics.pstdev(items) if items else None
                for key, items in values.items()
            },
        }
        aggregate[variant]["metrics_by_cutoff"] = [
            {
                "repository": observation["repository"],
                "ref": observation["ref"],
                "cutoff": observation["cutoff"][:10],
                "auc": observation["metrics"][variant]["auc"],
                "recall_at_k": observation["metrics"][variant]["recall_at_k"],
            }
            for observation in observations
        ]
    return aggregate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-dir", default="corpus")
    parser.add_argument("--metadata", default="data/corpus.json")
    parser.add_argument("--results-dir", default="data/results")
    parser.add_argument("--reports-dir", default="data/reports")
    parser.add_argument("--max-tags", type=int, default=8)
    parser.add_argument("--history-days", type=int, default=1095)
    parser.add_argument("--validation-history-days", type=int, default=730)
    parser.add_argument("--horizon-days", type=int, default=180)
    args = parser.parse_args()

    metadata = json.loads(Path(args.metadata).read_text(encoding="utf-8"))
    corpus = Path(args.corpus_dir)
    results_dir = Path(args.results_dir)
    reports_dir = Path(args.reports_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    experiments: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    risk_csv: list[dict[str, Any]] = []

    for library in metadata["libraries"]:
        name = library["name"]
        repo = corpus / name
        if not (repo / ".git").is_dir():
            raise SystemExit(f"missing corpus repository: {repo}; run scripts/fetch_corpus.py first")
        actual_commit = resolve_ref(repo, library["ref"])
        if actual_commit != library["commit"]:
            raise SystemExit(
                f"pinned commit mismatch for {name}@{library['ref']}: "
                f"{actual_commit} != {library['commit']}"
            )
        print(f"[analyse] {name}@{library['ref']}")
        analysis = analyse_repository(
            repo,
            ref=library["ref"],
            name=name,
            max_tags=args.max_tags,
            history_days=args.history_days,
        )
        analysis["repository"].update(
            {"url": library["url"], "domain": library["domain"], "license": library["license"]}
        )
        # Include provenance fields in the saved JSON.
        analysis["provenance"] = {
            "corpus_metadata": "data/corpus.json",
            "cutoff": metadata["cutoff"],
            "pinned_commit": library["commit"],
        }
        (results_dir / f"{name}.json").write_text(
            json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        build_report(analysis, reports_dir / f"{name}.html")
        build_markdown(analysis, reports_dir / f"{name}.md")
        experiments.append(
            {
                "name": name,
                "ref": library["ref"],
                "commit": library["commit"],
                "commit_date": analysis["repository"]["commit_date"],
                "modules": analysis["graph"]["nodes"],
                "edges": analysis["graph"]["edges"],
                "cycles": analysis["graph"]["cycle_count"],
                "commits": analysis["history"]["totals"]["commits"],
                "bugfix_commits": analysis["history"]["totals"]["bugfix_commits"],
                "top_risk": [
                    {
                        "module": row["module"],
                        "local": row["local_risk"],
                        "propagated": row["propagated_risk"],
                        "rank": row["rank"],
                    }
                    for row in analysis["risk"]["rows"][:10]
                ],
                "evolution": analysis["evolution"]["summary"],
                "tag_count": analysis["evolution"]["tag_count"],
            }
        )
        for row in analysis["risk"]["rows"]:
            risk_csv.append(
                {
                    "repository": name,
                    "ref": library["ref"],
                    "rank": row["rank"],
                    "module": row["module"],
                    "propagated_risk": f"{row['propagated_risk']:.6f}",
                    "local_risk": f"{row['local_risk']:.6f}",
                    "delta_rank": row["delta_rank"],
                    "fan_in": row["fan_in"],
                    "transitive_dependents": row["dependent_count"],
                    "commits": row["history"]["commits"],
                    "bugfix_commits": row["history"]["bugfix_commits"],
                    "churn": row["history"]["churn"],
                }
            )

        seen_commits: set[str] = set()
        for cutoff_day in VALIDATION_CUTOFFS:
            until = f"{cutoff_day}T23:59:59+00:00"
            tag = _latest_release_by_date(repo, until)
            if tag is None or tag["commit"] in seen_commits:
                continue
            seen_commits.add(tag["commit"])
            print(f"  [validate] {name}@{tag['ref']} (cutoff {cutoff_day})")
            observation = evaluate_repository(
                repo,
                tag["ref"],
                history_days=args.validation_history_days,
                horizon_days=args.horizon_days,
            )
            observation["repository"] = name
            observation["analysis_cutoff_day"] = cutoff_day
            observations.append(observation)

    aggregate = _aggregate(observations)
    validation_payload = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "design": {
            "validation_cutoffs": VALIDATION_CUTOFFS,
            "history_days": args.validation_history_days,
            "horizon_days": args.horizon_days,
            "label": "module has at least one heuristic defect-repair commit in the future window",
            "deduplication": "consecutive cutoff selections resolving to the same commit share one observation",
        },
        "aggregate": aggregate,
        "observations": observations,
    }
    (results_dir / "validation.json").write_text(
        json.dumps(validation_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    benchmark = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "metadata_cutoff": metadata["cutoff"],
        "experiments": experiments,
        "validation_aggregate": aggregate,
        "validation_observation_count": len(observations),
    }
    (results_dir / "benchmark.json").write_text(
        json.dumps(benchmark, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (results_dir / "risk_summary.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(risk_csv[0]))
        writer.writeheader()
        writer.writerows(risk_csv)
    validation_rows = []
    for observation in observations:
        for variant in ("local", "propagated"):
            metrics = observation["metrics"][variant]
            validation_rows.append(
                {
                    "repository": observation["repository"],
                    "ref": observation["ref"],
                    "cutoff": observation["cutoff"][:10],
                    "variant": variant,
                    "modules": observation["modules"],
                    "positive_modules": observation["positive_modules"],
                    "auc": "" if metrics["auc"] is None else f"{metrics['auc']:.6f}",
                    "precision_at_k": ""
                    if metrics["precision_at_k"] is None
                    else f"{metrics['precision_at_k']:.6f}",
                    "recall_at_k": ""
                    if metrics["recall_at_k"] is None
                    else f"{metrics['recall_at_k']:.6f}",
                    "spearman": ""
                    if metrics["spearman"] is None
                    else f"{metrics['spearman']:.6f}",
                }
            )
    with (results_dir / "validation.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(validation_rows[0]))
        writer.writeheader()
        writer.writerows(validation_rows)

    print(
        f"Saved {len(experiments)} analyses, {len(observations)} validation observations; "
        f"propagated AUC mean = {aggregate['propagated']['auc_mean']:.3f}"
        if aggregate["propagated"]["auc_mean"] is not None
        else f"Saved {len(experiments)} analyses and {len(observations)} validation observations."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
