from __future__ import annotations

from pathlib import Path

from deptrace.graph import DependencyGraph
from deptrace.scanner import scan_repository


def test_src_layout_modules_and_edges(scanned_sample: dict) -> None:
    names = set(scanned_sample["modules"])
    assert names == {"demo", "demo.api", "demo.core", "demo.optional", "demo.util"}
    edges = {(edge["source"], edge["target"]): edge for edge in scanned_sample["edges"]}
    assert ("demo.api", "demo.core") in edges
    assert ("demo.core", "demo.util") in edges
    assert ("demo", "demo.api") in edges
    assert ("demo.core", "demo") not in edges
    assert edges[("demo", "demo.api")]["kind"] == "top_level"
    assert scanned_sample["diagnostics"]["files_scanned"] == 5
    assert scanned_sample["diagnostics"]["parse_errors"] == 0


def test_conditional_deferred_and_dynamic_imports(scanned_sample: dict) -> None:
    optional = scanned_sample["modules"]["demo.optional"]
    by_target = {edge["target"]: edge for edge in optional["imports"]}
    assert by_target["demo.core"]["kind"] == "conditional"
    assert by_target["demo.util"]["kind"] == "dynamic"
    assert by_target["demo.core"]["weight"] == 0.85
    assert by_target["demo.util"]["weight"] == 0.8


def test_exports_ignore_tests_and_track_dunder_all(scanned_sample: dict) -> None:
    assert scanned_sample["modules"]["demo"]["exports"] == ["run"]
    assert "extra" in scanned_sample["modules"]["demo.api"]["exports"]
    assert "test_core" not in scanned_sample["diagnostics"]["packages"]


def test_cycle_detection(scanned_sample: dict) -> None:
    graph = DependencyGraph(scanned_sample["modules"], scanned_sample["edges"])
    # The fixture's current API no longer imports util; adding util -> core must
    # nevertheless form one strongly connected component for core and util.
    edges = [*scanned_sample["edges"], {"source": "demo.util", "target": "demo.core", "weight": 1.0}]
    cyclic = DependencyGraph(scanned_sample["modules"], edges)
    components = cyclic.strongly_connected_components()
    assert components == [["demo.core", "demo.util"]]
    assert graph.strongly_connected_components() == []


def test_root_layout_and_parse_errors(tmp_path: Path) -> None:
    package = tmp_path / "pkg"
    package.mkdir()
    (package / "__init__.py").write_text("from .a import value\n", encoding="utf-8")
    (package / "a.py").write_text("def value():\n    return 1\n", encoding="utf-8")
    (package / "broken.py").write_text("def oops(:\n", encoding="utf-8")
    result = scan_repository(tmp_path)
    assert result["diagnostics"]["parse_errors"] == 1
    assert result["modules"]["pkg.broken"]["parse_error"]
    assert result["modules"]["pkg.a"]["exports"] == ["value"]
    assert result["modules"]["pkg"]["path"] == "pkg/__init__.py"


def test_no_package_raises(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("nothing", encoding="utf-8")
    import pytest

    with pytest.raises(ValueError):
        scan_repository(tmp_path)


def test_package_duplicate_prefers_src(tmp_path: Path) -> None:
    root_pkg = tmp_path / "pkg"
    src_pkg = tmp_path / "src" / "pkg"
    root_pkg.mkdir()
    src_pkg.mkdir(parents=True)
    (root_pkg / "__init__.py").write_text("X = 1\n", encoding="utf-8")
    (src_pkg / "__init__.py").write_text("X = 2\n", encoding="utf-8")
    result = scan_repository(tmp_path)
    assert result["diagnostics"]["files_scanned"] == 1
