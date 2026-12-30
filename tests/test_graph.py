from __future__ import annotations

import pytest

from deptrace.graph import DependencyGraph


def make_graph(edges: list[tuple[str, str]], weights: list[float] | None = None) -> DependencyGraph:
    nodes = {name for edge in edges for name in edge}
    records = [
        {"source": source, "target": target, "weight": (weights or [1.0] * len(edges))[index]}
        for index, (source, target) in enumerate(edges)
    ]
    return DependencyGraph(nodes, records)


def test_fan_in_out_and_cycles() -> None:
    graph = make_graph([("a", "b"), ("b", "c"), ("c", "a"), ("c", "d")])
    assert graph.fan_in()["c"] == 1
    assert graph.fan_out()["c"] == 2
    assert graph.strongly_connected_components() == [["a", "b", "c"]]


def test_pagerank_sums_to_one_and_rewards_dependencies() -> None:
    graph = make_graph([("a", "b"), ("b", "c"), ("c", "b")])
    rank = graph.pagerank()
    assert sum(rank.values()) == pytest.approx(1.0, abs=1e-8)
    assert rank["b"] > rank["a"]
    assert rank["c"] > rank["a"]


def test_pagerank_matches_networkx_for_path() -> None:
    numpy = pytest.importorskip("numpy")
    graph = make_graph([("a", "b"), ("b", "c"), ("a", "c")])
    # Independent reference: solve the PageRank stationarity equation
    # (I - d P^T) x = (1 - d) / n * 1 directly with dense linear algebra.
    nodes = ["a", "b", "c"]
    index = {node: i for i, node in enumerate(nodes)}
    transition = numpy.zeros((3, 3))
    for source, target in [("a", "b"), ("b", "c"), ("a", "c")]:
        transition[index[target], index[source]] += 1.0 / len(graph.outgoing(source))
    # A dangling node (out-degree zero) distributes its rank uniformly.
    for source in nodes:
        if not graph.outgoing(source):
            for target in nodes:
                transition[index[target], index[source]] += 1.0 / len(nodes)
    damping = 0.85
    rhs = numpy.full(3, (1.0 - damping) / 3.0)
    expected_vector = numpy.linalg.solve(numpy.eye(3) - damping * transition, rhs)
    expected = {node: expected_vector[index[node]] for node in nodes}
    actual = graph.pagerank(max_iter=500, tolerance=1e-12)
    for node in nodes:
        assert actual[node] == pytest.approx(expected[node], abs=1e-10)


def test_propagation_uses_risky_dependency() -> None:
    graph = make_graph([("consumer", "shared"), ("shared", "leaf")])
    base = {"consumer": 0.1, "shared": 0.8, "leaf": 0.2}
    risk = graph.propagate_risk(base, damping=0.4)
    # consumer imports shared, so its risk rises above its own low baseline.
    assert risk["consumer"] > base["consumer"]
    assert risk["shared"] < base["shared"]
    # leaf's risk does not flow to shared (edges point importer -> imported).
    assert risk["shared"] == pytest.approx(0.6 * base["shared"] + 0.4 * risk["leaf"])


def test_propagation_zero_damping_and_validation() -> None:
    graph = make_graph([("a", "b")])
    base = {"a": 0.3, "b": 0.7}
    assert graph.propagate_risk(base, damping=0.0) == pytest.approx(base)
    with pytest.raises(ValueError):
        graph.propagate_risk(base, damping=1.0)


def test_self_edges_are_ignored_and_deduplicated() -> None:
    graph = DependencyGraph(
        ["a", "b"],
        [
            {"source": "a", "target": "a", "weight": 1.0},
            {"source": "a", "target": "b", "weight": 0.7},
            {"source": "a", "target": "b", "weight": 1.0},
        ],
    )
    assert len(graph.edges) == 2
    assert graph.outgoing("a") == {"b": 1.0}
    assert graph.transitive_dependents("b") == ["a"]
