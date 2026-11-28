"""The ``mriopt-sim`` command.

Only ``version`` exists in milestone S1. Later milestones add ``agent`` (the cloud-machine agent,
S5) and the test-only ``run`` (S4). Real runs only ever happen on cloud machines started by the
system (system document, section 2, rule 1).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from mriopt_sim import __version__
from mriopt_sim.sysinfo import version_report


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""
    parser = argparse.ArgumentParser(
        prog="mriopt-sim",
        description=(
            "Mass Reach Imaging magnet optimiser: the simulator. Real runs happen on cloud "
            "machines started by the system; this command is what runs there."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser(
        "version",
        help="print the package, NGSolve and schema versions and the CPU details as JSON",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command; return the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "version":
        json.dump(version_report(), sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0
    parser.error(f"unknown command {args.command!r}")  # pragma: no cover - argparse exits first


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
