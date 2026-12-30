"""Dependency graph metrics and risk propagation (no third-party runtime)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable


@dataclass
class GraphMetrics:
    nodes: list[str]
    edges: list[dict]
    fan_in: dict[str, int]
    fan_out: dict[str, int]
    pagerank: dict[str, float]
    sccs: list[list[str]]

    def to_dict(self) -> dict:
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "fan_in": self.fan_in,
            "fan_out": self.fan_out,
            "pagerank": self.pagerank,
            "sccs": self.sccs,
            "cycle_count": len(self.sccs),
            "cycle_nodes": sum(len(component) for component in self.sccs),
        }


class DependencyGraph:
    """Directed module graph where an edge means ``source imports target``."""

    def __init__(self, nodes: Iterable[str], edges: Iterable[dict]):
        self.nodes = sorted(set(nodes))
        self.node_set = set(self.nodes)
        self._weights: dict[str, dict[str, float]] = {node: {} for node in self.nodes}
        self.edges: list[dict] = []
        for edge in edges:
            source, target = edge["source"], edge["target"]
            if source == target or source not in self.node_set or target not in self.node_set:
                continue
            weight = float(edge.get("weight", 1.0))
            previous = self._weights[source].get(target, 0.0)
            if weight > previous:
                self._weights[source][target] = weight
            self.edges.append({**edge, "weight": weight})

    def outgoing(self, node: str) -> dict[str, float]:
        return self._weights.get(node, {})

    def fan_in(self) -> dict[str, int]:
        counts = {node: 0 for node in self.nodes}
        for source in self.nodes:
            for target in self._weights[source]:
                counts[target] += 1
        return counts

    def fan_out(self) -> dict[str, int]:
        return {node: len(self._weights[node]) for node in self.nodes}

    def reverse_adjacency(self) -> dict[str, set[str]]:
        reverse: dict[str, set[str]] = {node: set() for node in self.nodes}
        for source in self.nodes:
            for target in self._weights[source]:
                reverse[target].add(source)
        return reverse

    def strongly_connected_components(self) -> list[list[str]]:
        """Iterative Kosaraju; returns only components with at least two nodes."""

        visited: set[str] = set()
        finish_order: list[str] = []
        for start in self.nodes:
            if start in visited:
                continue
            stack: list[tuple[str, bool]] = [(start, False)]
            while stack:
                node, expanded = stack.pop()
                if expanded:
                    finish_order.append(node)
                    continue
                if node in visited:
                    continue
                visited.add(node)
                stack.append((node, True))
                for target in sorted(self._weights[node], reverse=True):
                    if target not in visited:
                        stack.append((target, False))
        reverse = self.reverse_adjacency()
        assigned: set[str] = set()
        components: list[list[str]] = []
        for start in reversed(finish_order):
            if start in assigned:
                continue
            component: list[str] = []
            stack = [start]
            assigned.add(start)
            while stack:
                node = stack.pop()
                component.append(node)
                for source in sorted(reverse[node], reverse=True):
                    if source not in assigned:
                        assigned.add(source)
                        stack.append(source)
            if len(component) > 1:
                components.append(sorted(component))
        return sorted(components)

    def pagerank(self, damping: float = 0.85, max_iter: int = 200, tolerance: float = 1e-10) -> dict[str, float]:
        """Weighted PageRank in which importers pass rank to dependencies."""

        if not self.nodes:
            return {}
        n = len(self.nodes)
        rank = {node: 1.0 / n for node in self.nodes}
        out_strength = {node: sum(self._weights[node].values()) for node in self.nodes}
        for _ in range(max_iter):
            new = {node: (1.0 - damping) / n for node in self.nodes}
            dangling = 0.0
            for source in self.nodes:
                strength = out_strength[source]
                if strength == 0.0:
                    dangling += rank[source]
                    continue
                share = damping * rank[source] / strength
                for target, weight in self._weights[source].items():
                    new[target] += share * weight
            if dangling:
                extra = damping * dangling / n
                for node in self.nodes:
                    new[node] += extra
            if sum(abs(new[node] - rank[node]) for node in self.nodes) < tolerance:
                rank = new
                break
            rank = new
        return rank

    def propagate_risk(
        self,
        base_risk: dict[str, float],
        *,
        damping: float = 0.35,
        max_iter: int = 200,
        tolerance: float = 1e-10,
    ) -> dict[str, float]:
        """Propagate local risk from dependencies to their importers.

        ``r_i = (1 - d) * b_i + d * sum_j p(i -> j) * r_j`` where ``p`` is the
        row-normalised dependency weight.  The fixed point exists because
        ``d < 1`` and ``p`` is substochastic (row sums are at most one).
        """

        if not (0.0 <= damping < 1.0):
            raise ValueError("damping must be in [0, 1)")
        base = {node: max(0.0, float(base_risk.get(node, 0.0))) for node in self.nodes}
        risk = dict(base)
        strength = {node: sum(self._weights[node].values()) for node in self.nodes}
        for _ in range(max_iter):
            new: dict[str, float] = {}
            for node in self.nodes:
                influence = 0.0
                total = strength[node]
                if total:
                    influence = sum(
                        weight * risk[target] for target, weight in self._weights[node].items()
                    ) / total
                new[node] = (1.0 - damping) * base[node] + damping * influence
            if max(abs(new[node] - risk[node]) for node in self.nodes) < tolerance:
                risk = new
                break
            risk = new
        return risk

    def transitive_dependents(self, module: str, *, max_depth: int | None = None) -> list[str]:
        reverse = self.reverse_adjacency()
        if module not in reverse:
            return []
        seen = {module}
        frontier = [(module, 0)]
        while frontier:
            node, depth = frontier.pop(0)
            if max_depth is not None and depth >= max_depth:
                continue
            for dependent in sorted(reverse[node]):
                if dependent not in seen:
                    seen.add(dependent)
                    frontier.append((dependent, depth + 1))
        return sorted(seen - {module})

    def metrics(self) -> GraphMetrics:
        fan_in = self.fan_in()
        fan_out = self.fan_out()
        return GraphMetrics(
            nodes=list(self.nodes),
            edges=list(self.edges),
            fan_in=fan_in,
            fan_out=fan_out,
            pagerank=self.pagerank(),
            sccs=self.strongly_connected_components(),
        )

    def shortest_dependency_chains(self, module: str, limit: int = 8) -> list[list[str]]:
        """Shortest outgoing dependency chains, useful for examples in reports."""

        if module not in self.node_set:
            return []
        chains: list[list[str]] = []
        queue: list[list[str]] = [[module]]
        seen = {module}
        while queue and len(chains) < limit:
            chain = queue.pop(0)
            if len(chain) > 1:
                chains.append(chain)
            if len(chain) >= 5:
                continue
            for target in sorted(self.outgoing(chain[-1])):
                if target not in seen:
                    seen.add(target)
                    queue.append([*chain, target])
        return chains


def graph_from_snapshot(snapshot: dict) -> DependencyGraph:
    return DependencyGraph(snapshot["modules"], snapshot["edges"])


def reverse_dependency_map(graph: DependencyGraph) -> dict[str, list[str]]:
    reverse: dict[str, list[str]] = defaultdict(list)
    for source in graph.nodes:
        for target in graph.outgoing(source):
            reverse[target].append(source)
    return {node: sorted(dependents) for node, dependents in sorted(reverse.items())}
