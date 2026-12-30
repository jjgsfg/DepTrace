"""Cross-version dependency and exported-API evolution."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .gitio import GitError, checkout_tree, list_release_tags
from .graph import DependencyGraph
from .scanner import scan_repository


def _jaccard_distance(old: set[str], new: set[str]) -> float:
    union = old | new
    if not union:
        return 0.0
    return 1.0 - len(old & new) / len(union)


def _compact_snapshot(scan: dict[str, Any], tag: dict[str, Any]) -> dict[str, Any]:
    modules = scan["modules"]
    edges = scan["edges"]
    graph = DependencyGraph(modules, edges)
    metrics = graph.metrics().to_dict()
    outgoing: dict[str, list[str]] = {name: [] for name in modules}
    for edge in edges:
        outgoing[edge["source"]].append(edge["target"])
    return {
        "ref": tag["ref"],
        "commit": tag["commit"],
        "date": tag["commit_date"],
        "subject": tag["subject"],
        "modules": len(modules),
        "edges": len(edges),
        "density": round(len(edges) / max(1, len(modules) * (len(modules) - 1)), 6),
        "cycles": metrics["cycle_count"],
        "module_names": sorted(modules),
        "outgoing": {name: sorted(set(targets)) for name, targets in outgoing.items()},
        "exports": {name: sorted(module["exports"]) for name, module in modules.items()},
    }


def analyze_evolution(
    repo: str | Path,
    *,
    max_tags: int = 8,
    until: str | None = None,
) -> dict[str, Any]:
    """Build snapshots for recent stable releases and compare neighbours."""

    tags = list_release_tags(repo, until=until, limit=max_tags)
    snapshots: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for tag in tags:
        try:
            with checkout_tree(repo, tag["commit"]) as tree:
                scan = scan_repository(tree)
        except (GitError, ValueError) as exc:
            skipped.append({"ref": tag["ref"], "reason": str(exc)[:240]})
            continue
        snapshots.append(_compact_snapshot(scan, tag))

    transitions: list[dict[str, Any]] = []
    volatility: dict[str, dict[str, Any]] = {}
    for old, new in zip(snapshots, snapshots[1:]):
        old_modules, new_modules = set(old["module_names"]), set(new["module_names"])
        old_edges = {(source, target) for source in old["outgoing"] for target in old["outgoing"][source]}
        new_edges = {(source, target) for source in new["outgoing"] for target in new["outgoing"][source]}
        edge_union = old_edges | new_edges
        edge_intersection = old_edges & new_edges
        edge_jaccard = len(edge_intersection) / len(edge_union) if edge_union else 1.0
        api_added: list[dict[str, Any]] = []
        api_removed: list[dict[str, Any]] = []
        for name in sorted(old_modules & new_modules):
            before, after = set(old["exports"][name]), set(new["exports"][name])
            for symbol in sorted(after - before):
                api_added.append({"module": name, "symbol": symbol})
            for symbol in sorted(before - after):
                api_removed.append({"module": name, "symbol": symbol})
        public_modules_changed = sorted(
            {item["module"] for item in [*api_added, *api_removed]}
        )
        transitions.append(
            {
                "from": old["ref"],
                "to": new["ref"],
                "from_date": old["date"],
                "to_date": new["date"],
                "added_modules": sorted(new_modules - old_modules),
                "removed_modules": sorted(old_modules - new_modules),
                "added_edges": [list(edge) for edge in sorted(new_edges - old_edges)],
                "removed_edges": [list(edge) for edge in sorted(old_edges - new_edges)],
                "edge_jaccard": round(edge_jaccard, 6),
                "edge_churn": round(1.0 - edge_jaccard, 6),
                "api_added_count": len(api_added),
                "api_removed_count": len(api_removed),
                "api_added": api_added[:150],
                "api_removed": api_removed[:150],
                "api_changed_modules": public_modules_changed,
            }
        )
        # Per-module volatility is the average Jaccard distance across all
        # neighbouring releases in which the module exists on at least one side.
        for name in sorted(old_modules | new_modules):
            record = volatility.setdefault(
                name, {"dependency": [], "api": [], "appearances": 0}
            )
            if name in old_modules and name in new_modules:
                dep_distance = _jaccard_distance(
                    set(old["outgoing"][name]), set(new["outgoing"][name])
                )
                api_distance = _jaccard_distance(
                    set(old["exports"][name]), set(new["exports"][name])
                )
            else:
                dep_distance = 1.0
                api_distance = 1.0
            record["dependency"].append(dep_distance)
            record["api"].append(api_distance)

    for name, record in volatility.items():
        appears = sum(1 for snapshot in snapshots if name in snapshot["module_names"])
        record["appearances"] = appears
        record["dependency_volatility"] = round(
            sum(record["dependency"]) / len(record["dependency"]), 6
        ) if record["dependency"] else 0.0
        record["api_volatility"] = round(
            sum(record["api"]) / len(record["api"]), 6
        ) if record["api"] else 0.0
        record.pop("dependency")
        record.pop("api")

    transition_summary = {
        "edge_churn_mean": round(
            sum(item["edge_churn"] for item in transitions) / len(transitions), 6
        ) if transitions else 0.0,
        "api_added": sum(item["api_added_count"] for item in transitions),
        "api_removed": sum(item["api_removed_count"] for item in transitions),
        "modules_added": sum(len(item["added_modules"]) for item in transitions),
        "modules_removed": sum(len(item["removed_modules"]) for item in transitions),
    }
    return {
        "tag_count": len(snapshots),
        "snapshots": snapshots,
        "transitions": transitions,
        "module_volatility": volatility,
        "summary": transition_summary,
        "skipped_tags": skipped,
        "requested_tags": max_tags,
        "until": until,
    }
