import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = REPO_ROOT / "schema"
EXAMPLES_DIR = SCHEMA_DIR / "examples"


def read_json(path: Path) -> object:
    with path.open("rb") as handle:
        return json.load(handle)


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def examples_dir() -> Path:
    return EXAMPLES_DIR
