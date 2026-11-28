"""Access to the JSON Schemas this repository owns (system document, section 5).

The schema files live in ``schema/`` at the repository root and are also packaged into the
wheel as ``mriopt_sim/schema/``. All five are registered together so that cross-file ``$ref``s
(for example the snapshot's generator state, defined in ``iteration.schema.json``) resolve.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

SCHEMA_NAMES: tuple[str, ...] = (
    "run-config",
    "iteration",
    "snapshot",
    "resolve",
    "machine-protocol",
)
"""The five schema files, without the ``.schema.json`` suffix."""

_ID_BASE = "https://massreachimaging.com/schema/mri-opt-sim/"


def schema_dir() -> Path:
    """Return the directory holding the schema files.

    Inside an installed wheel this is the packaged copy; in a checkout (editable install) it is
    ``schema/`` at the repository root.
    """
    packaged = resources.files("mriopt_sim") / "schema"
    packaged_path = Path(str(packaged))
    if packaged_path.is_dir():
        return packaged_path
    return Path(__file__).resolve().parents[2] / "schema"


def schema_path(name: str) -> Path:
    """Return the path of one schema file, by its short name (for example ``"run-config"``)."""
    if name not in SCHEMA_NAMES:
        raise KeyError(f"unknown schema {name!r}; expected one of {', '.join(SCHEMA_NAMES)}")
    return schema_dir() / f"{name}.schema.json"


@cache
def load_schema(name: str) -> dict[str, Any]:
    """Load one schema file as a dictionary (cached; treat the result as read-only)."""
    with schema_path(name).open("rb") as handle:
        schema: dict[str, Any] = json.load(handle)
    return schema


def schema_version(name: str) -> str:
    """Return the ``schema_version`` of one schema file."""
    return str(load_schema(name)["schema_version"])


def schema_versions() -> dict[str, str]:
    """Return the ``schema_version`` of every schema file, keyed by short name."""
    return {name: schema_version(name) for name in SCHEMA_NAMES}


@cache
def registry() -> Registry[Any]:
    """Return a registry holding all five schemas, so cross-file references resolve."""
    reg: Registry[Any] = Registry()
    for name in SCHEMA_NAMES:
        schema = load_schema(name)
        resource = Resource.from_contents(schema, default_specification=DRAFT202012)
        reg = reg.with_resource(uri=str(schema["$id"]), resource=resource)
        # Also register the bare file name, which is how the schemas refer to each other.
        reg = reg.with_resource(uri=f"{name}.schema.json", resource=resource)
    return reg


def validator(name: str, pointer: str = "") -> Draft202012Validator:
    """Return a validator for one schema, or for a sub-schema inside it.

    Args:
        name: Short schema name, for example ``"resolve"``.
        pointer: Optional JSON pointer to a sub-schema, for example ``"/$defs/options"``. Empty
            means the whole schema.
    """
    schema = load_schema(name)
    if pointer:
        schema = {"$ref": f"{_ID_BASE}{name}.schema.json#{pointer}"}
    return Draft202012Validator(schema, registry=registry(), format_checker=None)


def iter_errors(name: str, instance: Any, pointer: str = "") -> Iterator[ValidationError]:
    """Yield every validation error of ``instance`` against a schema, in a stable order."""
    errors = list(validator(name, pointer).iter_errors(instance))
    errors.sort(key=lambda error: (list(map(str, error.absolute_path)), error.message))
    yield from errors


def is_valid(name: str, instance: Any, pointer: str = "") -> bool:
    """Return whether ``instance`` validates against a schema or sub-schema."""
    return next(iter_errors(name, instance, pointer), None) is None


def check_metaschema(schema: Mapping[str, Any]) -> None:
    """Raise if ``schema`` is not itself a valid draft 2020-12 schema."""
    Draft202012Validator.check_schema(dict(schema))
