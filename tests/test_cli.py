"""The `mriopt-sim version` command."""

import json
import subprocess
import sys

import pytest

from mriopt_sim import __version__
from mriopt_sim.cli import main
from mriopt_sim.sysinfo import cpu_model, instruction_set_flags, version_report

FAKE_CPUINFO = """processor\t: 0
vendor_id\t: GenuineIntel
model name\t: Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz
flags\t\t: fpu vme sse4_2 avx avx2 fma avx512f avx512dq hypervisor
"""


def test_version_command_prints_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["package"] == "mriopt-sim"
    assert report["package_version"] == __version__
    assert report["ngsolve_version"] == "6.2.2608"
    assert report["schema_versions"] == {
        "run-config": "0.1.0",
        "iteration": "0.1.0",
        "snapshot": "0.1.0",
        "resolve": "0.1.0",
        "machine-protocol": "0.1.0",
    }
    assert isinstance(report["cpu_model"], str) and report["cpu_model"]
    assert isinstance(report["instruction_set_flags"], list)
    assert isinstance(report["has_avx2"], bool)
    assert isinstance(report["has_avx512"], bool)
    assert report["core_count"] >= 1
    assert report["memory_bytes"] >= 0


def test_version_report_matches_the_command() -> None:
    report = version_report()
    assert set(report) >= {
        "package_version",
        "ngsolve_version",
        "schema_versions",
        "cpu_model",
        "core_count",
    }


def test_cpu_parsing_from_proc_cpuinfo_text() -> None:
    assert cpu_model(FAKE_CPUINFO) == "Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz"
    assert instruction_set_flags(FAKE_CPUINFO) == [
        "sse4_2",
        "avx",
        "avx2",
        "fma",
        "avx512f",
        "avx512dq",
    ]
    assert instruction_set_flags("no flags here") == []


def test_installed_command_runs_as_a_subprocess() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "mriopt_sim.cli", "version"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout)["package"] == "mriopt-sim"


def test_no_command_is_an_error() -> None:
    with pytest.raises(SystemExit) as info:
        main([])
    assert info.value.code == 2
