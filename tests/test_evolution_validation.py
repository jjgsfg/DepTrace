from __future__ import annotations

from pathlib import Path

import pytest

from deptrace.evolution import analyze_evolution
from deptrace.pipeline import analyse_repository
from deptrace.report import build_markdown, build_report
from deptrace.validation import (
    auc_score,
    evaluate_repository,
    precision_recall_at_k,
    spearman_correlation,
)


def test_evolution_tracks_edges_and_exports(sample_repo: Path) -> None:
    evolution = analyze_evolution(sample_repo, max_tags=8)
    assert [snapshot["ref"] for snapshot in evolution["snapshots"]] == [
        "v0.9.0",
        "v1.0.0",
        "v1.1.0",
    ]
    first, second = evolution["transitions"]
    assert ["demo.api", "demo.util"] in first["removed_edges"]
    assert first["api_added_count"] == 0
    assert second["api_added_count"] >= 1
    assert {"module": "demo.api", "symbol": "extra"} in second["api_added"]
    assert first["edge_jaccard"] < 1.0
    assert evolution["module_volatility"]["demo.api"]["dependency_volatility"] > 0
    assert evolution["module_volatility"]["demo.api"]["api_volatility"] > 0
    assert evolution["summary"]["api_added"] >= 1
    assert evolution["tag_count"] == 3


def test_auc_precision_and_spearman() -> None:
    assert auc_score([0, 0, 1, 1], [0.1, 0.4, 0.65, 0.9]) == pytest.approx(1.0)
    assert auc_score([1, 0], [0.7, 0.2]) == pytest.approx(1.0)
    assert auc_score([1, 0], [0.3, 0.6]) == pytest.approx(0.0)
    assert auc_score([0, 0], [0.3, 0.6]) is None
    precision, recall, k = precision_recall_at_k([1, 0, 0, 0], [0.9, 0.1, 0.2, 0.3])
    assert k == 1.0 and precision == 1.0 and recall == 1.0
    assert spearman_correlation([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)
    assert spearman_correlation([1, 1, 1], [1, 2, 3]) is None


def test_prospective_validation_has_no_label_leakage(sample_repo: Path) -> None:
    result = evaluate_repository(sample_repo, "v1.0.0", history_days=730, horizon_days=180)
    assert result["cutoff"].startswith("2025-09-01")
    assert result["training_start"] < result["cutoff"] < result["label_end"]
    assert result["modules"] == 5
    assert result["positive_modules"] >= 1
    assert set(result["metrics"]) == {"local", "propagated"}
    for metrics in result["metrics"].values():
        assert metrics["auc"] is not None
        assert 0.0 <= metrics["auc"] <= 1.0
        assert metrics["recall_at_k"] is not None


def test_pipeline_and_reports(sample_repo: Path, tmp_path: Path) -> None:
    analysis = analyse_repository(sample_repo, ref="v1.1.0", max_tags=3)
    assert analysis["repository"]["ref"] == "v1.1.0"
    assert analysis["graph"]["nodes"] == 5
    assert len(analysis["evolution"]["snapshots"]) == 3
    top = analysis["risk"]["rows"][0]
    assert top["rank"] == 1
    assert analysis["risk"]["config"]["damping"] == 0.35
    html_path = build_report(analysis, tmp_path / "report.html")
    markdown_path = build_markdown(analysis, tmp_path / "summary.md")
    document = html_path.read_text(encoding="utf-8")
    assert "DepTrace" in document
    assert "demo.core" in document
    assert "__DEPT_DATA_JSON__" not in document
    assert "cdn." not in document and "googleapis" not in document
    assert "传播风险前十" in markdown_path.read_text(encoding="utf-8")

