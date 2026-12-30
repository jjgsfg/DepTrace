"""Small, JSON-friendly data objects shared by the analysis pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ImportEdge:
    """A resolved dependency on another module in the same library."""

    target: str
    kind: str
    weight: float
    line: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Module:
    """Static information extracted from one Python module."""

    name: str
    path: str
    loc: int
    exports: list[str] = field(default_factory=list)
    functions: int = 0
    classes: int = 0
    imports: list[ImportEdge] = field(default_factory=list)
    parse_error: str | None = None

    def public_exports(self) -> set[str]:
        return set(self.exports)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["imports"] = [edge.to_dict() for edge in self.imports]
        return data


def module_sort_key(name: str) -> tuple[str, ...]:
    """Stable, human-friendly ordering for dotted module names."""

    return tuple(name.split("."))


def ranked_names(scores: dict[str, float]) -> list[str]:
    """Sort score dictionaries by descending score, then name."""

    return sorted(scores, key=lambda name: (-scores[name], name))

