"""The run-configuration loader.

Reads a settings document (JSON), validates it against ``schema/run-config.schema.json``, fills in
every default, checks the few rules that one field alone cannot express (for example that the void
fits inside the seeded region), and computes the settings hash. Every physical quantity in the
document is in SI units with the unit in the field name (``dx_sim_m``, ``b0_t``), for the full
machine; the website converts to display units.

The settings hash is the SHA-256 of the canonical JSON of the filled document **without**
``budget_usd``: the budget can be raised after the batch is created (system document, sections 6
and 9), so it cannot be part of a hash that identifies the batch's settings. See
``docs/questions.md`` (Q1) and ``docs/decisions.md``.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema.exceptions import ValidationError

from mriopt_sim.canonical import canonical_sha256
from mriopt_sim.schemas import iter_errors, load_schema

RUN_CONFIG_SCHEMA = "run-config"

HASH_EXCLUDED_FIELDS: frozenset[str] = frozenset({"budget_usd"})
"""Fields of the settings document that the settings hash leaves out (the budget is mutable)."""


class ConfigError(ValueError):
    """A settings document is invalid. ``str(error)`` lists every problem, one per line."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        count = len(self.problems)
        noun = "problem" if count == 1 else "problems"
        super().__init__(
            f"invalid run configuration ({count} {noun}):\n" + "\n".join(self.problems)
        )


@dataclass(frozen=True)
class RunConfig:
    """A validated settings document with every default filled in, and its hash.

    Attributes:
        settings: The filled settings document. Treat it as read-only.
        settings_sha256: SHA-256 (hex) of the canonical JSON of ``settings`` without the budget.
        schema_version: The ``schema_version`` of the run-config schema it was validated against.
    """

    settings: Mapping[str, Any]
    settings_sha256: str
    schema_version: str

    def __getitem__(self, key: str) -> Any:
        """Return one setting by name."""
        return self.settings[key]

    @property
    def budget_usd(self) -> float:
        """The batch budget in US dollars."""
        return float(self.settings["budget_usd"])

    @property
    def c_elec_usd(self) -> float:
        """C_elec: the sum of the itemised fixed costs, in US dollars."""
        return float(sum(item["cost_usd"] for item in self.settings["c_elec_items"]))

    def to_json(self) -> str:
        """Return the filled settings as indented JSON (not canonical; for people to read)."""
        return json.dumps(self.settings, indent=2, ensure_ascii=False, sort_keys=False)


def _format_error(error: ValidationError) -> str:
    """Turn one jsonschema error into a readable line naming the field."""
    path = "/".join(str(part) for part in error.absolute_path) or "(document root)"
    message = error.message
    if error.validator == "additionalProperties":
        message = f"unknown setting; {error.message}"
    elif error.validator == "required":
        message = f"missing required setting: {error.message}"
    return f"{path}: {message}"


def _validate_schema(document: Mapping[str, Any]) -> list[str]:
    return [_format_error(error) for error in iter_errors(RUN_CONFIG_SCHEMA, document)]


def fill_defaults(
    document: Mapping[str, Any], schema: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Return a deep copy of ``document`` with every missing property set to its schema default.

    Defaults are filled at the top level and recursively inside object-valued properties that are
    present. A property with no default (``budget_usd``) is left as it is.
    """
    if schema is None:
        schema = load_schema(RUN_CONFIG_SCHEMA)
    filled: dict[str, Any] = copy.deepcopy(dict(document))
    properties: Mapping[str, Any] = schema.get("properties", {})
    for name, subschema in properties.items():
        if name not in filled:
            if "default" in subschema:
                filled[name] = copy.deepcopy(subschema["default"])
        elif isinstance(filled[name], dict) and "properties" in subschema:
            filled[name] = fill_defaults(filled[name], subschema)
    return filled


def _cross_field_problems(settings: Mapping[str, Any]) -> list[str]:
    """Check the rules that involve more than one setting. Assumes the schema already passed."""
    problems: list[str] = []
    s = settings

    def below(field: str, limit: str, what: str) -> None:
        if s[field] >= s[limit]:
            problems.append(f"{field}: {what} ({s[field]} is not below {limit} = {s[limit]})")

    below(
        "void_width_m", "seeded_region_width_m", "the void must be narrower than the seeded region"
    )
    below(
        "void_height_m", "seeded_region_height_m", "the void must be lower than the seeded region"
    )
    below(
        "trust_region_shrink_threshold",
        "trust_region_grow_threshold",
        "the shrink threshold must be below the grow threshold",
    )

    dx_noise = s["dx_seed_noise_m"]
    if dx_noise is not None:
        ratio = s["dx_sim_m"] / dx_noise
        if abs(ratio - round(ratio)) > 1e-9 or round(ratio) < 1:
            problems.append(
                "dx_seed_noise_m: dx_sim_m must be a whole multiple of the seed-noise grid "
                f"spacing ({s['dx_sim_m']} / {dx_noise} = {ratio:g})"
            )
    lo, hi = s["blur_length_min_m"], s["blur_length_max_m"]
    if lo is not None and hi is not None and lo > hi:
        problems.append(f"blur_length_min_m: must not exceed blur_length_max_m ({lo} > {hi})")
    if s["ferrite_hcb_a_per_m"] > s["ferrite_hcj_a_per_m"]:
        problems.append(
            "ferrite_hcb_a_per_m: the normal coercivity H_cb cannot exceed the intrinsic "
            f"coercivity H_cj ({s['ferrite_hcb_a_per_m']} > {s['ferrite_hcj_a_per_m']} A/m)"
        )

    points = s["steel_bh_curve"]["points"]
    if points and points[0]["h_a_per_m"] != 0:
        problems.append("steel_bh_curve/points/0/h_a_per_m: the B–H table must start at H = 0")
    for index in range(1, len(points)):
        previous, current = points[index - 1], points[index]
        where = f"steel_bh_curve/points/{index}"
        if current["h_a_per_m"] <= previous["h_a_per_m"]:
            problems.append(
                f"{where}/h_a_per_m: H must strictly increase along the table "
                f"({current['h_a_per_m']} follows {previous['h_a_per_m']})"
            )
        if current["b_t"] < previous["b_t"]:
            problems.append(
                f"{where}/b_t: B must not decrease along the table "
                f"({current['b_t']} follows {previous['b_t']})"
            )
    return problems


def settings_hash(settings: Mapping[str, Any]) -> str:
    """Return the settings hash: SHA-256 of the canonical JSON of ``settings`` minus the budget."""
    hashed = {key: value for key, value in settings.items() if key not in HASH_EXCLUDED_FIELDS}
    return canonical_sha256(hashed)


def parse_run_config(document: Mapping[str, Any]) -> RunConfig:
    """Validate a settings document, fill its defaults and hash it.

    Raises:
        ConfigError: listing every problem found, with the field each one is in.
    """
    if not isinstance(document, Mapping):
        raise ConfigError(
            [f"(document root): expected a JSON object, got {type(document).__name__}"]
        )
    filled = fill_defaults(document)
    problems = _validate_schema(filled)
    if problems:
        raise ConfigError(problems)
    problems = _cross_field_problems(filled)
    if problems:
        raise ConfigError(problems)
    schema = load_schema(RUN_CONFIG_SCHEMA)
    return RunConfig(
        settings=filled,
        settings_sha256=settings_hash(filled),
        schema_version=str(schema["schema_version"]),
    )


def load_run_config(path: str | Path) -> RunConfig:
    """Read a settings document from a JSON file and parse it (see :func:`parse_run_config`)."""
    with Path(path).open("rb") as handle:
        try:
            document = json.load(handle)
        except json.JSONDecodeError as error:
            raise ConfigError([f"{path}: not valid JSON ({error})"]) from error
    return parse_run_config(document)


def default_run_config(budget_usd: float) -> RunConfig:
    """Return the run configuration made of every default plus the given budget."""
    return parse_run_config({"budget_usd": budget_usd})
