"""DepTrace: dependency evolution and risk propagation for Python libraries."""

from .scanner import scan_repository
from .version import __version__

__all__ = ["__version__", "scan_repository"]

