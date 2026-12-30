from __future__ import annotations

from pathlib import Path

from deptrace.gitio import checkout_tree, commit_details, list_release_tags
from deptrace.history import classify_bugfix, collect_history, normalize_window
from deptrace.scanner import scan_repository


def test_bugfix_classifier() -> None:
    assert classify_bugfix("fix(core): correct retry limit")
    assert classify_bugfix("Fix crash when payload is empty\n\nRegression from #42")
    assert not classify_bugfix("feat: add retry option")
    assert not classify_bugfix("docs: fix typo in readme")
    assert not classify_bugfix("style: fix formatting")
    assert classify_bugfix("hotfix: resolve broken regression")


def test_collect_history_maps_commits_and_churn(sample_repo: Path) -> None:
    scan = scan_repository(sample_repo)
    history = collect_history(str(sample_repo), scan["modules"])
    totals = history["totals"]
    assert totals["commits"] == 6
    assert totals["bugfix_commits"] == 2
    core = history["modules"]["demo.core"]
    api = history["modules"]["demo.api"]
    util = history["modules"]["demo.util"]
    assert core["bugfix_commits"] == 2
    assert core["commits"] == 3
    assert api["commits"] == 3
    assert util["commits"] == 2
    assert util["bugfix_commits"] == 0
    assert core["churn"] > 0
    assert core["authors"] == ["DepTrace Test"]
    assert core["first_commit"] < core["last_commit"]
    assert "demo.core" not in history["modules"]["demo"] or history["modules"]["demo"]["commits"] >= 0


def test_history_window_filters_old_commits(sample_repo: Path) -> None:
    scan = scan_repository(sample_repo)
    history = collect_history(
        str(sample_repo),
        scan["modules"],
        since="2025-09-01T00:00:00+00:00",
        until="2025-12-31T23:59:59+00:00",
    )
    assert history["modules"]["demo.core"]["commits"] == 1
    assert history["modules"]["demo.util"]["commits"] == 0
    assert history["modules"]["demo.api"]["commits"] == 2


def test_release_tags_and_checkout_are_isolated(sample_repo: Path) -> None:
    tags = list_release_tags(sample_repo, limit=10)
    assert [tag["ref"] for tag in tags] == ["v0.9.0", "v1.0.0", "v1.1.0"]
    assert [tag["ref"] for tag in list_release_tags(sample_repo, until=tags[1]["commit_date"], limit=10)] == [
        "v0.9.0",
        "v1.0.0",
    ]
    assert list_release_tags(sample_repo, limit=0) == []
    with checkout_tree(sample_repo, "v0.9.0") as tree:
        assert (tree / "src" / "demo" / "core.py").is_file()
        assert not (tree / "README.md").exists()
        result = scan_repository(tree)
        assert "demo.optional" in result["modules"]
    # The original worktree must remain untouched.
    assert "extra" in (sample_repo / "src" / "demo" / "api.py").read_text(encoding="utf-8")
    assert commit_details(sample_repo, "v1.0.0")["commit"]


def test_invalid_timezone_window_rejected() -> None:
    import pytest

    with pytest.raises(ValueError):
        normalize_window("2025-01-01T00:00:00", None)
    since, until = normalize_window("2025-01-01T00:00:00Z", None)
    assert since.startswith("2025-01-01T00:00:00") and since.endswith("+00:00")
    assert until is None
