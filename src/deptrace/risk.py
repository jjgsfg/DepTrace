"""Local change-risk scoring and dependency-guided propagation."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

from .graph import DependencyGraph
from .models import ranked_names


@dataclass(frozen=True)
class RiskConfig:
    """Weights of the local risk baseline and graph propagation strength."""

    defect_weight: float = 0.45
    churn_weight: float = 0.30
    activity_weight: float = 0.25
    damping: float = 0.35
    max_iterations: int = 200
    tolerance: float = 1e-10

    def __post_init__(self) -> None:
        total = self.defect_weight + self.churn_weight + self.activity_weight
        if abs(total - 1.0) > 1e-6:
            raise ValueError("local risk weights must sum to 1")
        if any(weight < 0 for weight in (self.defect_weight, self.churn_weight, self.activity_weight)):
            raise ValueError("risk weights cannot be negative")
        if not 0.0 <= self.damping < 1.0:
            raise ValueError("damping must be in [0, 1)")

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _minmax_log(values: dict[str, float]) -> tuple[dict[str, float], dict[str, float]]:
    logged = {name: math.log1p(max(0.0, float(value))) for name, value in values.items()}
    if not logged:
        return {}, {}
    low, high = min(logged.values()), max(logged.values())
    if math.isclose(high, low):
        return {name: 0.0 for name in logged}, logged
    return {name: (value - low) / (high - low) for name, value in logged.items()}, logged


def compute_local_risk(history_modules: dict[str, dict[str, Any]], config: RiskConfig) -> dict[str, Any]:
    """Return baseline scores and interpretable normalised features."""

    defect, defect_log = _minmax_log(
        {name: entry.get("bugfix_commits", 0) for name, entry in history_modules.items()}
    )
    churn, churn_log = _minmax_log(
        {name: entry.get("churn", 0) for name, entry in history_modules.items()}
    )
    activity, activity_log = _minmax_log(
        {name: entry.get("commits", 0) for name, entry in history_modules.items()}
    )
    scores: dict[str, float] = {}
    features: dict[str, dict[str, Any]] = {}
    for name in history_modules:
        value = (
            config.defect_weight * defect.get(name, 0.0)
            + config.churn_weight * churn.get(name, 0.0)
            + config.activity_weight * activity.get(name, 0.0)
        )
        scores[name] = round(value, 8)
        features[name] = {
            "defect": {
                "raw": history_modules[name].get("bugfix_commits", 0),
                "log1p": defect_log.get(name, 0.0),
                "normalized": defect.get(name, 0.0),
                "contribution": config.defect_weight * defect.get(name, 0.0),
            },
            "churn": {
                "raw": history_modules[name].get("churn", 0),
                "log1p": churn_log.get(name, 0.0),
                "normalized": churn.get(name, 0.0),
                "contribution": config.churn_weight * churn.get(name, 0.0),
            },
            "activity": {
                "raw": history_modules[name].get("commits", 0),
                "log1p": activity_log.get(name, 0.0),
                "normalized": activity.get(name, 0.0),
                "contribution": config.activity_weight * activity.get(name, 0.0),
            },
        }
    return {"scores": scores, "features": features}


def compute_risk(
    graph: DependencyGraph,
    history_modules: dict[str, dict[str, Any]],
    config: RiskConfig | None = None,
) -> dict[str, Any]:
    """Combine local change risk with reverse-dependency propagation."""

    config = config or RiskConfig()
    relevant_history = {node: history_modules.get(node, {}) for node in graph.nodes}
    local_bundle = compute_local_risk(relevant_history, config)
    local = local_bundle["scores"]
    propagated = graph.propagate_risk(
        local,
        damping=config.damping,
        max_iter=config.max_iterations,
        tolerance=config.tolerance,
    )
    propagated = {name: round(value, 8) for name, value in propagated.items()}
    local_order = ranked_names(local)
    final_order = ranked_names(propagated)
    local_rank = {name: index + 1 for index, name in enumerate(local_order)}
    final_rank = {name: index + 1 for index, name in enumerate(final_order)}
    reverse = graph.reverse_adjacency()
    rows: list[dict[str, Any]] = []
    for name in graph.nodes:
        direct = sorted(reverse[name])
        transitive = graph.transitive_dependents(name)
        rows.append(
            {
                "module": name,
                "local_risk": local[name],
                "propagated_risk": propagated[name],
                "local_rank": local_rank[name],
                "rank": final_rank[name],
                "delta_rank": local_rank[name] - final_rank[name],
                "fan_in": len(direct),
                "fan_out": len(graph.outgoing(name)),
                "direct_dependents": direct,
                "transitive_dependents": transitive,
                "dependent_count": len(transitive),
                "features": local_bundle["features"][name],
                "history": {
                    "commits": relevant_history[name].get("commits", 0),
                    "bugfix_commits": relevant_history[name].get("bugfix_commits", 0),
                    "churn": relevant_history[name].get("churn", 0),
                },
            }
        )
    rows.sort(key=lambda row: (row["rank"], row["module"]))
    return {
        "config": config.as_dict(),
        "local_scores": local,
        "propagated_scores": propagated,
        "rows": rows,
        "ranking": final_order,
        "local_ranking": local_order,
    }


def risk_rows_to_dict(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {row["module"]: row for row in rows}
