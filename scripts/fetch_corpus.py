#!/usr/bin/env python3
"""Clone the six public repositories used by the DepTrace experiment."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-dir", default="corpus", help="target directory for clones")
    parser.add_argument("--metadata", default="data/corpus.json")
    args = parser.parse_args()
    metadata = json.loads(Path(args.metadata).read_text(encoding="utf-8"))
    git = shutil.which("git") or "git"
    root = Path(args.corpus_dir)
    root.mkdir(parents=True, exist_ok=True)
    for library in metadata["libraries"]:
        destination = root / library["name"]
        if (destination / ".git").is_dir():
            print(f"[skip] {library['name']} already exists")
            continue
        print(f"[clone] {library['url']} -> {destination}")
        completed = subprocess.run(
            [git, "clone", "--quiet", library["url"] + ".git", str(destination)],
            check=False,
        )
        if completed.returncode != 0:
            raise SystemExit(f"clone failed: {library['url']}")
    print("All repositories are available.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
