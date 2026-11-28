"""The five schema files: valid, versioned, complete and cross-referenced."""

import json
from pathlib import Path

import pytest

from mriopt_sim.schemas import (
    SCHEMA_NAMES,
    check_metaschema,
    is_valid,
    iter_errors,
    load_schema,
    registry,
    schema_dir,
    schema_path,
    schema_version,
    schema_versions,
    validator,
)
from tests.conftest import EXAMPLES_DIR, SCHEMA_DIR, read_json

EXPECTED_FILES = {
    "run-config.schema.json",
    "iteration.schema.json",
    "snapshot.schema.json",
    "resolve.schema.json",
    "machine-protocol.schema.json",
}

X_UI_KEYS = {"group", "label", "display_unit", "display_factor", "order", "help"}


def test_schema_dir_is_the_repository_schema_dir_in_a_checkout() -> None:
    assert schema_dir().resolve() == SCHEMA_DIR.resolve()


def test_exactly_the_five_schema_files_exist() -> None:
    files = {path.name for path in SCHEMA_DIR.glob("*.schema.json")}
    assert files == EXPECTED_FILES
    assert {f"{name}.schema.json" for name in SCHEMA_NAMES} == EXPECTED_FILES


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_each_schema_is_a_valid_draft_2020_12_schema(name: str) -> None:
    schema = load_schema(name)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    check_metaschema(schema)


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_each_schema_has_schema_version_0_1_0(name: str) -> None:
    assert schema_version(name) == "0.1.0"
    assert load_schema(name)["schema_version"] == "0.1.0"


def test_schema_versions_lists_every_schema() -> None:
    assert schema_versions() == dict.fromkeys(SCHEMA_NAMES, "0.1.0")


def test_schema_ids_are_unique_and_match_file_names() -> None:
    ids = {name: load_schema(name)["$id"] for name in SCHEMA_NAMES}
    assert len(set(ids.values())) == len(ids)
    for name, schema_id in ids.items():
        assert schema_id.endswith(f"/{name}.schema.json")


def test_schema_files_are_committed_as_indented_json(tmp_path: Path) -> None:
    """Every file must round-trip through json (no trailing commas, no duplicate keys)."""
    for name in SCHEMA_NAMES:
        text = schema_path(name).read_text(encoding="utf-8")
        parsed = json.loads(text)
        assert isinstance(parsed, dict)
        assert text.endswith("}\n")


def test_unknown_schema_name_is_rejected() -> None:
    with pytest.raises(KeyError):
        schema_path("nope")


def test_cross_file_references_resolve() -> None:
    """The snapshot refers to the iteration schema's $defs; a valid example must pass."""
    snapshot_state = read_json(EXAMPLES_DIR / "snapshot.state.json")
    assert list(iter_errors("snapshot", snapshot_state)) == []
    broken = dict(snapshot_state)  # type: ignore[call-overload]
    broken["generator_state"] = {"seed_number": 1, "streams": {}}
    assert not is_valid("snapshot", broken)


def test_registry_holds_every_schema_under_its_id_and_file_name() -> None:
    reg = registry()
    for name in SCHEMA_NAMES:
        schema = load_schema(name)
        assert reg.get_or_retrieve(schema["$id"]).value.contents is schema
        assert reg.get_or_retrieve(f"{name}.schema.json").value.contents is schema


class TestRunConfigSchemaShape:
    """Every setting has what the website needs to build the form."""

    @pytest.fixture
    def properties(self) -> dict:
        return load_schema("run-config")["properties"]

    def test_rejects_unknown_settings(self) -> None:
        assert load_schema("run-config")["additionalProperties"] is False

    def test_only_the_budget_is_required(self) -> None:
        assert load_schema("run-config")["required"] == ["budget_usd"]

    def test_every_setting_has_a_type_description_and_ui_hints(self, properties: dict) -> None:
        groups = {group["name"] for group in load_schema("run-config")["x-ui-groups"]}
        for name, subschema in properties.items():
            assert "type" in subschema, name
            assert subschema.get("description", "").strip(), f"{name} needs a description"
            ui = subschema.get("x-ui")
            assert ui is not None, f"{name} needs x-ui hints"
            assert set(ui) == X_UI_KEYS, f"{name} x-ui keys: {sorted(ui)}"
            assert ui["group"] in groups, f"{name} is in an unknown group {ui['group']!r}"
            assert isinstance(ui["order"], int)
            assert isinstance(ui["display_factor"], int | float) and ui["display_factor"] > 0

    def test_every_setting_but_the_budget_has_a_default(self, properties: dict) -> None:
        missing = [name for name, sub in properties.items() if "default" not in sub]
        assert missing == ["budget_usd"]

    def test_orders_are_unique_within_each_group(self, properties: dict) -> None:
        seen: set[tuple[str, int]] = set()
        for name, subschema in properties.items():
            key = (subschema["x-ui"]["group"], subschema["x-ui"]["order"])
            assert key not in seen, f"{name} repeats order {key}"
            seen.add(key)

    def test_physical_quantities_carry_their_si_unit_in_the_name(self, properties: dict) -> None:
        """A numeric setting shown with a display unit must say its SI unit in its name."""
        unit_suffixes = ("_m", "_t", "_ppm", "_usd", "_usd_per_kg", "_kg_per_m3", "_a_per_m")
        for name, subschema in properties.items():
            display_unit = subschema["x-ui"]["display_unit"]
            physical = display_unit in {"mT", "cm", "mm", "m", "kA/m", "$/kg", "kg/m³", "ppm"}
            if physical and "number" in subschema["type"]:
                assert name.endswith(unit_suffixes), f"{name} has no SI unit suffix"

    def test_c_elec_default_is_the_itemised_list_totalling_8000(self, properties: dict) -> None:
        items = properties["c_elec_items"]["default"]
        assert len(items) == 11
        assert sum(item["cost_usd"] for item in items) == 8000

    def test_steel_curve_default_is_clearly_marked_as_a_placeholder(self, properties: dict) -> None:
        curve = properties["steel_bh_curve"]["default"]
        assert "PLACEHOLDER" in curve["source"]
        assert "PLACEHOLDER" in properties["steel_bh_curve"]["description"]
        assert curve["points"][0] == {"h_a_per_m": 0, "b_t": 0.0}


class TestExamples:
    """The example documents under schema/examples validate against their schemas."""

    def test_run_config_examples(self) -> None:
        for path in EXAMPLES_DIR.glob("run-config.*.json"):
            assert list(iter_errors("run-config", read_json(path))) == [], path.name

    def test_resolve_options_example(self) -> None:
        options = read_json(EXAMPLES_DIR / "resolve.options.json")
        assert list(iter_errors("resolve", options, "/$defs/options")) == []
        assert is_valid("resolve", options)
        assert not is_valid("resolve", options, "/$defs/result")

    def test_generator_state_example(self) -> None:
        state = read_json(EXAMPLES_DIR / "generator-state.json")
        assert list(iter_errors("iteration", state, "/$defs/generator_state")) == []

    def test_iteration_example(self) -> None:
        record = read_json(EXAMPLES_DIR / "iteration.step.json")
        assert list(iter_errors("iteration", record)) == []

    def test_iteration_rejects_a_bad_hash(self) -> None:
        record = dict(read_json(EXAMPLES_DIR / "iteration.step.json"))  # type: ignore[call-overload]
        record["hashes"] = dict(record["hashes"], design_sha256="not a hash")
        errors = list(iter_errors("iteration", record))
        assert errors and "design_sha256" in [str(part) for part in errors[0].absolute_path]

    def test_snapshot_example(self) -> None:
        state = read_json(EXAMPLES_DIR / "snapshot.state.json")
        assert list(iter_errors("snapshot", state)) == []

    def test_protocol_envelope_examples(self) -> None:
        for path in EXAMPLES_DIR.glob("machine-protocol.*.json"):
            if path.name.endswith("-response.json"):
                continue
            assert list(iter_errors("machine-protocol", read_json(path))) == [], path.name

    def test_protocol_envelope_body_must_match_its_message(self) -> None:
        envelope = dict(read_json(EXAMPLES_DIR / "machine-protocol.hello.json"))  # type: ignore[call-overload]
        envelope["message"] = "heartbeat_request"
        assert not is_valid("machine-protocol", envelope)

    def test_hello_response_example(self) -> None:
        response = read_json(EXAMPLES_DIR / "machine-protocol.hello-response.json")
        assert list(iter_errors("machine-protocol", response, "/$defs/hello_response")) == []

    def test_hello_response_rejects_a_bad_assignment(self) -> None:
        response = dict(read_json(EXAMPLES_DIR / "machine-protocol.hello-response.json"))  # type: ignore[call-overload]
        bad = dict(response["assignments"][0], settings={"dx_sim_m": "five millimetres"})
        response = dict(response, assignments=[bad])
        assert not validator("machine-protocol", "/$defs/hello_response").is_valid(response)
