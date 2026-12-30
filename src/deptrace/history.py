"""Git-history aggregation at module granularity."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Iterable

from .gitio import GitError, run_git

_BUGFIX_RE = re.compile(
    r"(?i)(?<![a-z])(fix(?:e[sd]?|ing)?|bug(?:fix)?s?|hotfix|crash(?:es|ed)?|"
    r"regression|fault|broken|incorrect|fail(?:s|ed|ure)?|exception)(?![a-z])"
)
_NOISE_RE = re.compile(
    r"(?i)(?:^|\s)(docs?|chore|style)(?:\([^)]*\))?!?:\s|\b(?:typo|lint|formatting|whitespace)\b"
)
_STRONG_RE = re.compile(r"(?i)(?<![a-z])(bug(?:fix)?|hotfix|crash|regression|fault|exception)(?![a-z])")
_NUMSTAT_RE = re.compile(r"^(\d+|-)\t(\d+|-)\t(.+)$")
_END = "@@DEPT_END@@"


def classify_bugfix(message: str) -> bool:
    """Conservative message-based classification of defect-repair commits.

    The rule is intentionally documented as a proxy rather than ground truth:
    fix-like verbs count unless the message is only about documentation,
    formatting or spelling.  Strong defect terms override the noise filter.
    """

    subject = message.strip().splitlines()[0] if message.strip() else ""
    if not _BUGFIX_RE.search(message):
        return False
    if _NOISE_RE.search(subject) and not _STRONG_RE.search(message):
        return False
    return True


def _empty_history() -> dict[str, Any]:
    return {
        "commits": 0,
        "bugfix_commits": 0,
        "additions": 0,
        "deletions": 0,
        "churn": 0,
        "authors": [],
        "first_commit": None,
        "last_commit": None,
    }


def _split_commit_records(raw: str) -> Iterable[tuple[dict[str, str], list[tuple[str, int, int]]]]:
    for chunk in raw.split("\x1e"):
        if not chunk.strip():
            continue
        header, _, stats = chunk.partition(_END)
        fields = header.strip("\n").split("\x1f", 5)
        if len(fields) < 5:
            continue
        commit, author, email, date, subject = fields[:5]
        body = fields[5] if len(fields) > 5 else ""
        changes: list[tuple[str, int, int]] = []
        for line in stats.splitlines():
            match = _NUMSTAT_RE.match(line.strip())
            if not match:
                continue
            added_raw, deleted_raw, path = match.groups()
            changes.append((path, int(added_raw) if added_raw.isdigit() else 0, int(deleted_raw) if deleted_raw.isdigit() else 0))
        yield {
            "commit": commit,
            "author": author,
            "email": email,
            "date": date,
            "subject": subject,
            "message": f"{subject}\n{body}".strip(),
        }, changes


def collect_history(
    repo: str,
    modules: dict[str, dict[str, Any]],
    *,
    since: str | None = None,
    until: str | None = None,
) -> dict[str, Any]:
    """Aggregate commits, defect repairs and churn for every module."""

    histories = {name: _empty_history() for name in modules}
    file_to_module: dict[str, str] = {}
    for name, module in modules.items():
        path = module.get("path", "").replace("\\", "/")
        if path:
            file_to_module[path] = name
    args = [
        "log",
        "--no-merges",
        "--no-renames",
        "--numstat",
        f"--format=%x1e%H%x1f%an%x1f%ae%x1f%aI%x1f%s%x1f%b%x1f{_END}",
    ]
    if since:
        args.extend(["--since", since])
    if until:
        args.extend(["--until", until])
    try:
        raw = run_git(repo, args, timeout=300)
    except GitError:
        return {
            "modules": histories,
            "totals": {"commits": 0, "bugfix_commits": 0, "churn": 0},
            "window": {"since": since, "until": until},
        }

    totals = {"commits": 0, "bugfix_commits": 0, "churn": 0}
    for meta, changes in _split_commit_records(raw):
        totals["commits"] += 1
        is_bugfix = classify_bugfix(meta["message"])
        if is_bugfix:
            totals["bugfix_commits"] += 1
        per_module: dict[str, list[int]] = {}
        for path, added, deleted in changes:
            module = file_to_module.get(path)
            if not module:
                continue
            aggregate = per_module.setdefault(module, [0, 0])
            aggregate[0] += added
            aggregate[1] += deleted
        for module, (added, deleted) in per_module.items():
            entry = histories[module]
            churn = added + deleted
            entry["commits"] += 1
            entry["bugfix_commits"] += int(is_bugfix)
            entry["additions"] += added
            entry["deletions"] += deleted
            entry["churn"] += churn
            totals["churn"] += churn
            date = meta["date"]
            if entry["first_commit"] is None or date < entry["first_commit"]:
                entry["first_commit"] = date
            if entry["last_commit"] is None or date > entry["last_commit"]:
                entry["last_commit"] = date
            entry["authors"] = sorted({*entry["authors"], meta["author"]})
    return {
        "modules": histories,
        "totals": totals,
        "window": {"since": since, "until": until},
    }


def normalize_window(since: str | None, until: str | None) -> tuple[str | None, str | None]:
    """Validate ISO-8601 datetimes and return canonical strings."""

    def check(value: str | None) -> str | None:
        if value is None:
            return None
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("time window must include an explicit timezone, e.g. 2024-01-01T00:00:00+00:00")
        return parsed.isoformat()

    return check(since), check(until)
