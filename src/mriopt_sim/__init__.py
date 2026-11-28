"""Mass Reach Imaging magnet optimiser: the simulator package.

Everything here runs on cloud machines started by the system (or in tests on tiny problems);
nothing in this package starts a real run on its own. See ``docs/system.md`` and ``docs/spec.md``.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("mriopt-sim")
except PackageNotFoundError:  # pragma: no cover - only when run from a bare checkout
    __version__ = "0.0.0+unknown"

__all__ = ["__version__"]
