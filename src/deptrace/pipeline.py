"""End-to-end single-repository analysis pipeline."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .evolution import analyze_evolution
from .gitio import checkout_tree, commit_details, ensure_repository, remote_url
from .graph import graph_from_snapshot
from .history import collect_history
from .risk import RiskConfig, compute_risk
from .scanner import scan_repository
from .version import __version__


def _normalise_time(value: str | None) -> str | None:
    if value is None:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamps must contain an explicit timezone")
    return parsed.isoformat()


def analyse_repository(
    repo: str | Path,
    *,
    ref: str = "HEAD",
    max_tags: int = 8,
    history_days: int = 1095,
    since: str | None = None,
    damping: float = 0.35,
    name: str | None = None,
) -> dict[str, Any]:
    """Analyse dependency structure, history, evolution and risk at *ref*."""

    repo_path = Path(repo).resolve()
    ensure_repository(repo_path)
    commit = commit_details(repo_path, ref)
    cutoff = commit["commit_date"]
    if since is not None:
        since_value = _normalise_time(since)
    else:
        since_value = (
            datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
            - timedelta(days=history_days)
        ).isoformat()
    config = RiskConfig(damping=damping)

    with checkout_tree(repo_path, commit["commit"]) as tree:
        scan = scan_repository(tree)
    scan.update(
        {
            "ref": ref,
            "commit": commit["commit"],
            "commit_date": cutoff,
            "subject": commit["subject"],
            "repository": name or repo_path.name,
            "source_url": remote_url(repo_path),
        }
    )
    history = collect_history(repo_path, scan["modules"], since=since_value, until=cutoff)
    graph = graph_from_snapshot(scan)
    graph_metrics = graph.metrics().to_dict()
    risk = compute_risk(graph, history["modules"], config)
    evolution = analyze_evolution(repo_path, max_tags=max_tags, until=cutoff)

    return {
        "schema_version": 1,
        "tool": {"name": "DepTrace", "version": __version__},
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "repository": {
            "name": scan["repository"],
            "path": str(repo_path),
            "ref": ref,
            "commit": commit["commit"],
            "commit_date": cutoff,
            "subject": commit["subject"],
            "source_url": scan["source_url"],
        },
        "settings": {
            "since": since_value,
            "until": cutoff,
            "history_days": history_days,
            "max_tags": max_tags,
            "damping": damping,
            "risk_config": config.as_dict(),
        },
        "snapshot": scan,
        "history": history,
        "graph": graph_metrics,
        "risk": risk,
        "evolution": evolution,
    }


def load_analysis(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
