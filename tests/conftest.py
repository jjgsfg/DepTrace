from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from deptrace.gitio import git_executable


def _git(repo: Path, *args: str, date: str | None = None) -> None:
    environment = os.environ.copy()
    if date:
        environment["GIT_AUTHOR_DATE"] = date
        environment["GIT_COMMITTER_DATE"] = date
    completed = subprocess.run(
        [git_executable(), "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr or completed.stdout)


def _commit(repo: Path, message: str, date: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", message, date=date)


@pytest.fixture
def sample_repo(tmp_path: Path) -> Path:
    """A small repository with releases, a repair after v1.0.0 and a source import graph."""

    repo = tmp_path / "sample"
    package = repo / "src" / "demo"
    package.mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "README.md").write_text("# demo\n", encoding="utf-8")
    (package / "__init__.py").write_text(
        'from .api import run\n\n__all__ = ["run"]\n', encoding="utf-8"
    )
    (package / "util.py").write_text(
        "def helper():\n    return 1\n", encoding="utf-8"
    )
    (package / "core.py").write_text(
        "from .util import helper\n\n\ndef compute():\n    return helper() + 1\n",
        encoding="utf-8",
    )
    (package / "api.py").write_text(
        "from .core import compute\nfrom .util import helper\n\n\ndef run():\n    return compute() + helper()\n",
        encoding="utf-8",
    )
    (package / "optional.py").write_text(
        "from typing import TYPE_CHECKING\nimport importlib\n\n"
        "if TYPE_CHECKING:\n    from .core import compute\n\n\n"
        "def lazy():\n    return importlib.import_module('demo.util')\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_core.py").write_text(
        "from demo.core import compute\n\ndef test_compute():\n    assert compute()\n",
        encoding="utf-8",
    )

    _git(repo, "init")
    _git(repo, "config", "user.name", "DepTrace Test")
    _git(repo, "config", "user.email", "deptrace@example.invalid")
    _git(repo, "config", "commit.gpgsign", "false")
    _commit(repo, "chore: initialize demo package", "2025-01-10T10:00:00+00:00")
    (package / "core.py").write_text(
        "from .util import helper\n\n\ndef compute():\n    return helper() + 2\n",
        encoding="utf-8",
    )
    _commit(repo, "fix(core): correct retry limit", "2025-03-15T10:00:00+00:00")
    _git(repo, "tag", "v0.9.0")

    (repo / "README.md").write_text("# demo\n\nFixed documentation typo.\n", encoding="utf-8")
    (package / "util.py").write_text(
        "def helper():\n    # documented helper\n    return 1\n", encoding="utf-8"
    )
    _commit(repo, "docs: fix typo in readme", "2025-06-20T10:00:00+00:00")
    _git(repo, "tag", "v1.2.0rc1")

    (package / "api.py").write_text(
        "from .core import compute\n\n\ndef run():\n    return compute()\n",
        encoding="utf-8",
    )
    _commit(repo, "refactor: remove unused helper import", "2025-09-01T10:00:00+00:00")
    _git(repo, "tag", "v1.0.0")

    (package / "core.py").write_text(
        "from .util import helper\n\n\ndef compute():\n    return helper() + 3\n",
        encoding="utf-8",
    )
    _commit(repo, "fix(core): handle empty payload", "2025-10-15T10:00:00+00:00")

    (package / "api.py").write_text(
        "from .core import compute\n\n\ndef run():\n    return compute()\n\n\ndef extra():\n    return 42\n",
        encoding="utf-8",
    )
    _commit(repo, "feat(api): export extra helper", "2025-11-20T10:00:00+00:00")
    _git(repo, "tag", "v1.1.0")
    return repo


@pytest.fixture
def scanned_sample(sample_repo: Path) -> dict:
    from deptrace.scanner import scan_repository

    return scan_repository(sample_repo)

