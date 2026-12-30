from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    source = Path(__file__).resolve().parents[1] / "src"
    environment["PYTHONPATH"] = str(source)
    environment["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-m", "deptrace", *args],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_cli_version_and_scan(sample_repo: Path, tmp_path: Path) -> None:
    version = _run("version")
    assert version.returncode == 0 and "DepTrace" in version.stdout
    output = tmp_path / "scan.json"
    result = _run("scan", str(sample_repo), "-o", str(output))
    assert result.returncode == 0, result.stderr
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["diagnostics"]["files_scanned"] == 5
    assert "demo.core" in data["modules"]


def test_cli_analyze_and_reports(sample_repo: Path, tmp_path: Path) -> None:
    analysis_path = tmp_path / "analysis.json"
    html_path = tmp_path / "report.html"
    md_path = tmp_path / "report.md"
    result = _run(
        "analyze",
        str(sample_repo),
        "--ref",
        "v1.1.0",
        "--max-tags",
        "2",
        "--output",
        str(analysis_path),
        "--html",
        str(html_path),
        "--markdown",
        str(md_path),
    )
    assert result.returncode == 0, result.stderr
    assert "DepTrace" in result.stdout
    assert analysis_path.is_file() and html_path.is_file() and md_path.is_file()
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    assert analysis["repository"]["ref"] == "v1.1.0"
    assert len(analysis["evolution"]["snapshots"]) == 2


def test_cli_validation_and_errors(sample_repo: Path, tmp_path: Path) -> None:
    output = tmp_path / "validation.json"
    result = _run("validate", str(sample_repo), "--ref", "v1.0.0", "-o", str(output))
    assert result.returncode == 0, result.stderr
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["positive_modules"] >= 1
    bad = _run("analyze", str(tmp_path / "missing"))
    assert bad.returncode != 0
    assert "error" in bad.stderr.lower()
