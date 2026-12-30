from __future__ import annotations

import pytest

from deptrace.graph import DependencyGraph
from deptrace.risk import RiskConfig, compute_local_risk, compute_risk


def test_local_risk_is_normalised_and_weighted() -> None:
    history = {
        "a": {"bugfix_commits": 10, "churn": 500, "commits": 20},
        "b": {"bugfix_commits": 0, "churn": 0, "commits": 0},
        "c": {"bugfix_commits": 2, "churn": 100, "commits": 5},
    }
    result = compute_local_risk(history, RiskConfig())
    assert result["scores"]["a"] == pytest.approx(1.0)
    assert result["scores"]["b"] == pytest.approx(0.0)
    assert 0 < result["scores"]["c"] < 1
    contributions = result["features"]["a"]
    assert sum(item["contribution"] for item in contributions.values()) == pytest.approx(1.0)


def test_flat_features_do_not_divide_by_zero() -> None:
    history = {"a": {"bugfix_commits": 0, "churn": 0, "commits": 0}}
    assert compute_local_risk(history, RiskConfig())["scores"]["a"] == 0.0


def test_config_validation() -> None:
    with pytest.raises(ValueError):
        RiskConfig(defect_weight=0.5, churn_weight=0.5, activity_weight=0.5)
    with pytest.raises(ValueError):
        RiskConfig(damping=1.0)


def test_propagated_risk_raises_importer_and_keeps_ranking() -> None:
    graph = DependencyGraph(
        ["api", "core", "util"],
        [
            {"source": "api", "target": "core", "weight": 1.0},
            {"source": "api", "target": "util", "weight": 1.0},
            {"source": "core", "target": "util", "weight": 1.0},
        ],
    )
    history = {
        "api": {"bugfix_commits": 0, "churn": 20, "commits": 4},
        "core": {"bugfix_commits": 0, "churn": 10, "commits": 2},
        "util": {"bugfix_commits": 8, "churn": 300, "commits": 12},
    }
    result = compute_risk(graph, history, RiskConfig(damping=0.35))
    rows = {row["module"]: row for row in result["rows"]}
    assert rows["util"]["rank"] < rows["api"]["rank"]
    assert rows["api"]["propagated_risk"] > rows["api"]["local_risk"]
    assert rows["util"]["propagated_risk"] < rows["util"]["local_risk"]
    assert result["ranking"][0] == "util"
    assert rows["util"]["dependent_count"] == 2
    assert rows["util"]["direct_dependents"] == ["api", "core"]

