"""Thin, testable wrappers around the Git command line."""

from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any, Iterator

RELEASE_TAG_RE = re.compile(r"^v?(\d+)\.(\d+)(?:\.(\d+))?$")


class GitError(RuntimeError):
    """Git failed or the directory is not a Git repository."""


def git_executable() -> str:
    """Return Git from PATH, or a local portable Git if one is present."""

    executable = shutil.which("git")
    if executable:
        return executable
    candidates = [
        Path.cwd() / "tools" / "git" / "cmd" / "git.exe",
        Path(__file__).resolve().parents[2] / "tools" / "git" / "cmd" / "git.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return "git"


def run_git(repo: str | Path, args: list[str], *, timeout: int = 180, check: bool = True) -> str:
    """Run Git in *repo* with a stable, non-interactive environment."""

    environment = os.environ.copy()
    environment.setdefault("GIT_TERMINAL_PROMPT", "0")
    environment.setdefault("LC_ALL", "C.UTF-8")
    command = [git_executable(), "-C", str(Path(repo).resolve()), *args]
    completed = subprocess.run(
        command,
        capture_output=True,
        timeout=timeout,
        check=False,
        env=environment,
    )
    stdout = completed.stdout.decode("utf-8", errors="replace")
    stderr = completed.stderr.decode("utf-8", errors="replace").strip()
    if check and completed.returncode != 0:
        raise GitError(f"git {' '.join(args[:3])} failed: {stderr or f'exit {completed.returncode}'}")
    return stdout


def ensure_repository(repo: str | Path) -> None:
    path = Path(repo).resolve()
    if not path.is_dir():
        raise GitError(f"repository directory does not exist: {path}")
    try:
        run_git(path, ["rev-parse", "--git-dir"])
    except GitError as exc:
        raise GitError(f"not a Git repository: {path}") from exc


def resolve_ref(repo: str | Path, ref: str = "HEAD") -> str:
    return run_git(repo, ["rev-parse", f"{ref}^{{commit}}"]).strip()


def commit_details(repo: str | Path, ref: str = "HEAD") -> dict[str, str]:
    """Return commit hash, committer date and subject for *ref*."""

    raw = run_git(repo, ["log", "-1", "--format=%H%x1f%cI%x1f%aI%x1f%s", ref]).strip()
    commit, committed_at, authored_at, subject = (raw.split("\x1f") + ["", "", "", ""])[:4]
    return {
        "commit": commit,
        "commit_date": committed_at,
        "author_date": authored_at,
        "subject": subject,
    }


def list_release_tags(
    repo: str | Path,
    *,
    until: str | None = None,
    limit: int | None = 8,
) -> list[dict[str, Any]]:
    """Return stable release tags in semantic-version order.

    Dates come from the tagged commit, so annotated and lightweight tags are
    handled uniformly.  Only simple ``X.Y``/``X.Y.Z`` releases are included;
    pre-releases and post-releases are deliberately excluded from evolution
    comparisons to keep consecutive snapshots semantically comparable.
    """

    raw = run_git(
        repo,
        ["for-each-ref", "refs/tags", "--sort=refname", "--format=%(refname:short)"],
    )
    tags: list[dict[str, Any]] = []
    for name in raw.splitlines():
        match = RELEASE_TAG_RE.fullmatch(name.strip())
        if not match:
            continue
        try:
            details = commit_details(repo, name)
        except GitError:
            continue
        if until and details["commit_date"] > until:
            continue
        version = tuple(int(part or 0) for part in match.groups())
        tags.append({**details, "ref": name, "version": version})
    tags.sort(key=lambda tag: (tag["version"], tag["commit_date"]))
    if limit is not None:
        if limit <= 0:
            return []
        tags = tags[-limit:]
    return tags


def _safe_member_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise GitError(f"refusing to extract unsafe archive path: {name!r}")
    return path


@contextlib.contextmanager
def checkout_tree(repo: str | Path, ref: str) -> Iterator[Path]:
    """Yield a temporary directory containing the Python files at *ref*.

    ``git archive`` is used instead of checkout/worktree so analysing dozens of
    historical tags never changes the user's working tree or index.  Only
    regular ``.py`` files are extracted, which keeps snapshots small and avoids
    executing or following archived symlinks.
    """

    with tempfile.TemporaryDirectory(prefix="deptrace-") as temporary:
        destination = Path(temporary)
        archive = destination / ".snapshot.tar"
        environment = os.environ.copy()
        environment.setdefault("GIT_TERMINAL_PROMPT", "0")
        command = [git_executable(), "-C", str(Path(repo).resolve()), "archive", "--format=tar", ref]
        with archive.open("wb") as handle:
            completed = subprocess.run(
                command,
                stdout=handle,
                stderr=subprocess.PIPE,
                timeout=180,
                check=False,
                env=environment,
            )
        if completed.returncode != 0:
            raise GitError(completed.stderr.decode("utf-8", errors="replace").strip() or "git archive failed")
        tree = destination / "tree"
        tree.mkdir()
        with tarfile.open(archive, "r") as tar:
            for member in tar:
                if not member.isfile() or not member.name.endswith(".py"):
                    continue
                relative = _safe_member_path(member.name)
                target = tree.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                source = tar.extractfile(member)
                if source is None:
                    continue
                with target.open("wb") as output:
                    shutil.copyfileobj(source, output)
        archive.unlink(missing_ok=True)
        yield tree


def remote_url(repo: str | Path) -> str | None:
    try:
        value = run_git(repo, ["config", "--get", "remote.origin.url"], check=False).strip()
    except GitError:
        return None
    value = re.sub(r"https?://[^/@]+@", "https://", value)
    return value or None
