"""Allow ``python -m deptrace``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())

