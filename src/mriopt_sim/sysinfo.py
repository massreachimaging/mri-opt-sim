"""What the machine is: versions, CPU model, instruction-set flags and core count.

Recorded with every run because different instruction sets and library versions round the last
digits of the field differently (spec 3.1). Reading ``/proc/cpuinfo`` keeps this dependency-free;
on other systems the fields fall back to what the standard library knows.
"""

from __future__ import annotations

import os
import platform
import re
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from mriopt_sim import __version__
from mriopt_sim.schemas import schema_versions

INTERESTING_FLAGS: tuple[str, ...] = (
    "sse4_2",
    "avx",
    "avx2",
    "fma",
    "avx512f",
    "avx512dq",
    "avx512bw",
    "avx512vl",
    "avx512_vnni",
    "avx512_bf16",
    "amx_tile",
)
"""CPU flags worth reporting: the vector instruction sets that change floating-point rounding."""


def package_version(name: str) -> str | None:
    """Return an installed distribution's version, or None if it is not installed."""
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _read_cpuinfo(path: Path = Path("/proc/cpuinfo")) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def cpu_model(cpuinfo: str | None = None) -> str:
    """Return the CPU model name, for example ``AMD EPYC 9V74 48-Core Processor``."""
    text = _read_cpuinfo() if cpuinfo is None else cpuinfo
    match = re.search(r"^model name\s*:\s*(.+)$", text, flags=re.MULTILINE)
    if match:
        return match.group(1).strip()
    return platform.processor() or platform.machine() or "unknown"


def instruction_set_flags(cpuinfo: str | None = None) -> list[str]:
    """Return the interesting instruction-set flags the CPU reports, in a fixed order."""
    text = _read_cpuinfo() if cpuinfo is None else cpuinfo
    match = re.search(r"^flags\s*:\s*(.+)$", text, flags=re.MULTILINE)
    if not match:
        return []
    present = set(match.group(1).split())
    return [flag for flag in INTERESTING_FLAGS if flag in present]


def core_count() -> int:
    """Return the number of cores this process may run on (its affinity), else all cores."""
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):  # pragma: no cover - non-Linux
        return os.cpu_count() or 1


def memory_bytes() -> int:
    """Return the machine's total memory in bytes (0 if unknown)."""
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):  # pragma: no cover - non-POSIX
        return 0


def version_report() -> dict[str, Any]:
    """Return what ``mriopt-sim version`` prints: versions and the machine's CPU details."""
    flags = instruction_set_flags()
    return {
        "package": "mriopt-sim",
        "package_version": __version__,
        "ngsolve_version": package_version("ngsolve"),
        "netgen_version": package_version("netgen-mesher"),
        "numpy_version": package_version("numpy"),
        "python_version": platform.python_version(),
        "schema_versions": schema_versions(),
        "cpu_model": cpu_model(),
        "instruction_set_flags": flags,
        "has_avx2": "avx2" in flags,
        "has_avx512": "avx512f" in flags,
        "core_count": core_count(),
        "total_core_count": os.cpu_count() or 1,
        "memory_bytes": memory_bytes(),
        "platform": platform.platform(),
    }
