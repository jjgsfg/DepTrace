"""Prospective validation: does propagated risk anticipate future repairs?"""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .gitio import checkout_tree, commit_details, ensure_repository
from .graph import DependencyGraph, graph_from_snapshot
from .history import collect_history
from .risk import RiskConfig, compute_local_risk, compute_risk
from .scanner import scan_repository


def _average_ranks(values: list[float]) -> list[float]:
    indexed = sorted(enumerate(values), key=lambda item: item[1])
    ranks = [0.0] * len(values)
    position = 0
    while position < len(indexed):
        end = position + 1
        while end < len(indexed) and indexed[end][1] == indexed[position][1]:
            end += 1
        rank = (position + 1 + end) / 2.0
        for offset in range(position, end):
            ranks[indexed[offset][0]] = rank
        position = end
    return ranks


def auc_score(labels: list[int], scores: list[float]) -> float | None:
    """Mann-Whitney AUC with average ranks for ties."""

    positives = sum(1 for label in labels if label)
    negatives = len(labels) - positives
    if positives == 0 or negatives == 0:
        return None
    ranks = _average_ranks(scores)
    rank_sum = sum(rank for rank, label in zip(ranks, labels) if label)
    return (rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


def precision_recall_at_k(
    labels: list[int], scores: list[float], fraction: float = 0.2
) -> tuple[float | None, float | None, float | None]:
    """Precision@k and recall@k for k = ceil(fraction * n), at least one."""

    if not labels:
        return None, None, None
    n = len(labels)
    k = max(1, math.ceil(n * fraction))
    order = sorted(range(n), key=lambda i: (-scores[i], i))
    hits = sum(labels[i] for i in order[:k])
    positives = sum(labels)
    precision = hits / k
    recall = hits / positives if positives else None
    return precision, recall, float(k)


def spearman_correlation(x: list[float], y: list[float]) -> float | None:
    if len(x) != len(y) or len(x) < 2:
        return None
    rx, ry = _average_ranks(x), _average_ranks(y)
    mean_x, mean_y = sum(rx) / len(rx), sum(ry) / len(ry)
    covariance = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry))
    variance_x = sum((a - mean_x) ** 2 for a in rx)
    variance_y = sum((b - mean_y) ** 2 for b in ry)
    if variance_x == 0 or variance_y == 0:
        return None
    return covariance / math.sqrt(variance_x * variance_y)


def _shift_iso(value: str, *, seconds: int) -> str:
    return (datetime.fromisoformat(value.replace("Z", "+00:00")) + timedelta(seconds=seconds)).isoformat()


def evaluate_repository(
    repo: str | Path,
    ref: str,
    *,
    history_days: int = 730,
    horizon_days: int = 180,
    config: RiskConfig | None = None,
) -> dict[str, Any]:
    """Train on history before *ref* and label repairs after *ref*.

    The evaluation snapshot, training window and label window never overlap.
    No future commit information is used to build either risk variant.
    """

    config = config or RiskConfig()
    ensure_repository(repo)
    details = commit_details(repo, ref)
    cutoff = details["commit_date"]
    cutoff_dt = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
    training_start = (cutoff_dt - timedelta(days=history_days)).isoformat()
    label_start = _shift_iso(cutoff, seconds=1)
    label_end = (cutoff_dt + timedelta(days=horizon_days)).isoformat()
    with checkout_tree(repo, details["commit"]) as tree:
        scan = scan_repository(tree)
        scan.update(
            {
                "ref": ref,
                "commit": details["commit"],
                "commit_date": cutoff,
                "subject": details["subject"],
                "repository": Path(repo).resolve().name,
            }
        )
        graph = graph_from_snapshot(scan)
        training = collect_history(repo, scan["modules"], since=training_start, until=cutoff)
        future = collect_history(repo, scan["modules"], since=label_start, until=label_end)

    local = compute_local_risk(training["modules"], config)["scores"]
    propagated = compute_risk(graph, training["modules"], config)["propagated_scores"]
    modules = graph.nodes
    labels = [1 if future["modules"][name]["bugfix_commits"] > 0 else 0 for name in modules]
    future_counts = [future["modules"][name]["bugfix_commits"] for name in modules]
    metrics: dict[str, Any] = {}
    for key, score_map in (("local", local), ("propagated", propagated)):
        scores = [float(score_map.get(name, 0.0)) for name in modules]
        precision, recall, k = precision_recall_at_k(labels, scores)
        metrics[key] = {
            "auc": auc_score(labels, scores),
            "precision_at_k": precision,
            "recall_at_k": recall,
            "k": k,
            "spearman": spearman_correlation(scores, future_counts),
        }
    return {
        "repository": Path(repo).resolve().name,
        "ref": ref,
        "commit": details["commit"],
        "cutoff": cutoff,
        "training_start": training_start,
        "label_end": label_end,
        "history_days": history_days,
        "horizon_days": horizon_days,
        "modules": len(modules),
        "positive_modules": sum(labels),
        "future_bugfix_commits": sum(future_counts),
        "negative_modules": len(labels) - sum(labels),
        "metrics": metrics,
        "config": config.as_dict(),
    }
