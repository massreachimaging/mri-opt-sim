"""The run-configuration loader: defaults, validation messages and the settings hash."""

import json
from pathlib import Path

import pytest

from mriopt_sim.canonical import canonical_json, canonical_sha256
from mriopt_sim.config import (
    HASH_EXCLUDED_FIELDS,
    ConfigError,
    RunConfig,
    default_run_config,
    fill_defaults,
    load_run_config,
    parse_run_config,
    settings_hash,
)
from mriopt_sim.schemas import load_schema

# Every per-batch setting in system document section 13.2 with its stated default, in SI units.
SECTION_13_2_DEFAULTS: dict[str, object] = {
    # Field
    "b0_t": 0.31848,
    "homogeneity_half_width_ppm": 500,
    # Geometry (full machine): 105 x 95 x 200 cm as width (x) x height (z) x length (y)
    "seeded_region_width_m": 1.05,
    "seeded_region_height_m": 0.95,
    "seeded_region_length_m": 2.0,
    "void_width_m": 0.65,
    "void_height_m": 0.55,
    "air_buffer_fraction": 0.1,
    "growth_step_fraction": 0.01,
    "safety_limit_m": 6.0,
    "air_margin_box_widths": 1.0,
    # Grid and seeds
    "dx_sim_m": 0.005,
    "dx_seed_noise_m": None,  # equal to dx_sim
    "blur_length_min_m": None,  # dx_sim
    "blur_length_max_m": None,  # the starting box's diagonal
    "seed_count": 1,
    "first_seed_number": None,  # the next unused
    # Optimiser
    "trust_region_shrink_threshold": 0.25,
    "trust_region_grow_threshold": 0.75,
    "step_size_factor": 2,
    "initial_step_size": 1,
    "iteration_limit": None,
    # Materials
    "ferrite_br_t": 0.4,
    "ferrite_hcb_a_per_m": 275_000,
    "ferrite_hcj_a_per_m": 290_000,
    "ferrite_h_lim_a_per_m": None,  # H_cj
    "ferrite_failed_remanence_fraction": 0.0,
    # Costs
    "steel_price_usd_per_kg": 1.20,
    "steel_density_kg_per_m3": 7_870,
    "ferrite_price_usd_per_kg": 4.0,
    "ferrite_density_kg_per_m3": 4_900,
    # Solver
    "newton_rel_tol": 1e-8,
    "linear_rel_tol": 1e-8,
    "newton_max_steps": 20,
    "preconditioner": "bddc",
    "element_order": 1,
    # Compute
    "machine_size": "Standard_F16als_v7",
    "azure_region": None,  # the cheapest allowed
    "threads_per_seed": 8,
    "seeds_per_machine": 2,
    # Saving and metadata
    "snapshot_interval_iterations": 25,
    "depth_curve_depths_m": [0.001, 0.005, 0.01, 0.02],
    "homogeneous_cube_size_m": 0.01,
}


@pytest.fixture
def defaults() -> RunConfig:
    return default_run_config(budget_usd=100.0)


def test_defaults_validate_and_fill_every_setting(defaults: RunConfig) -> None:
    properties = load_schema("run-config")["properties"]
    assert set(defaults.settings) == set(properties)
    assert defaults.budget_usd == 100.0
    assert defaults.schema_version == "0.1.0"


@pytest.mark.parametrize(("name", "value"), sorted(SECTION_13_2_DEFAULTS.items()))
def test_every_setting_of_section_13_2_has_its_stated_default(
    defaults: RunConfig, name: str, value: object
) -> None:
    assert name in defaults.settings, f"setting {name} missing from run-config.schema.json"
    assert defaults[name] == value


def test_section_13_2_table_covers_every_schema_setting() -> None:
    """Catches a setting added to the schema without being listed here (and so in 13.2)."""
    properties = set(load_schema("run-config")["properties"])
    listed = set(SECTION_13_2_DEFAULTS) | {"steel_bh_curve", "c_elec_items", "budget_usd"}
    assert properties == listed


def test_c_elec_default_totals_8000_dollars(defaults: RunConfig) -> None:
    assert defaults.c_elec_usd == 8000
    assert len(defaults["c_elec_items"]) == 11


def test_steel_curve_default_is_the_marked_placeholder(defaults: RunConfig) -> None:
    assert "PLACEHOLDER" in defaults["steel_bh_curve"]["source"]
    hs = [point["h_a_per_m"] for point in defaults["steel_bh_curve"]["points"]]
    assert hs == sorted(hs) and hs[0] == 0


def test_budget_is_required() -> None:
    with pytest.raises(ConfigError) as info:
        parse_run_config({})
    assert info.value.problems == (
        "(document root): missing required setting: 'budget_usd' is a required property",
    )


def test_unknown_setting_is_rejected_with_its_name() -> None:
    with pytest.raises(ConfigError) as info:
        parse_run_config({"budget_usd": 10, "dx_sim_mm": 5})
    (problem,) = info.value.problems
    assert problem.startswith("(document root): unknown setting")
    assert "dx_sim_mm" in problem


def test_wrong_types_and_ranges_are_reported_together_with_their_field() -> None:
    with pytest.raises(ConfigError) as info:
        parse_run_config(
            {
                "budget_usd": 10,
                "dx_sim_m": "five",
                "b0_t": -1,
                "preconditioner": "magic",
                "threads_per_seed": 2.5,
            }
        )
    problems = info.value.problems
    assert len(problems) == 4
    fields = sorted(problem.split(":")[0] for problem in problems)
    assert fields == ["b0_t", "dx_sim_m", "preconditioner", "threads_per_seed"]
    message = str(info.value)
    assert message.startswith("invalid run configuration (4 problems):")
    assert "'five' is not of type 'number'" in message
    assert "-1 is less than the minimum of 0.01" in message
    assert "'magic' is not one of ['bddc', 'multigrid', 'amg_petsc']" in message


def test_nested_errors_name_the_path() -> None:
    with pytest.raises(ConfigError) as info:
        parse_run_config(
            {
                "budget_usd": 10,
                "c_elec_items": [{"name": "console", "cost_usd": -5}],
            }
        )
    (problem,) = info.value.problems
    assert problem.startswith("c_elec_items/0/cost_usd: ")


def test_void_must_fit_inside_the_seeded_region() -> None:
    with pytest.raises(ConfigError) as info:
        parse_run_config({"budget_usd": 10, "void_width_m": 1.05})
    (problem,) = info.value.problems
    assert problem.startswith("void_width_m: the void must be narrower than the seeded region")


def test_trust_region_thresholds_must_be_ordered() -> None:
    with pytest.raises(ConfigError) as info:
        parse_run_config(
            {
                "budget_usd": 10,
                "trust_region_shrink_threshold": 0.8,
                "trust_region_grow_threshold": 0.7,
            }
        )
    (problem,) = info.value.problems
    assert problem.startswith("trust_region_shrink_threshold:")


def test_seed_noise_grid_must_divide_the_cell_size() -> None:
    parse_run_config({"budget_usd": 10, "dx_seed_noise_m": 0.00125})  # 5 mm / 1.25 mm = 4
    with pytest.raises(ConfigError) as info:
        parse_run_config({"budget_usd": 10, "dx_seed_noise_m": 0.003})
    (problem,) = info.value.problems
    assert problem.startswith("dx_seed_noise_m: dx_sim_m must be a whole multiple")


def test_blur_length_range_must_be_ordered() -> None:
    parse_run_config({"budget_usd": 10, "blur_length_min_m": 0.01, "blur_length_max_m": 0.5})
    with pytest.raises(ConfigError) as info:
        parse_run_config({"budget_usd": 10, "blur_length_min_m": 0.5, "blur_length_max_m": 0.01})
    assert info.value.problems[0].startswith("blur_length_min_m:")


def test_bh_table_must_start_at_zero_and_increase() -> None:
    curve = {
        "source": "test",
        "points": [{"h_a_per_m": 10, "b_t": 0.1}, {"h_a_per_m": 5, "b_t": 0.0}],
    }
    with pytest.raises(ConfigError) as info:
        parse_run_config({"budget_usd": 10, "steel_bh_curve": curve})
    problems = info.value.problems
    assert any("must start at H = 0" in problem for problem in problems)
    assert any("H must strictly increase" in problem for problem in problems)
    assert any("B must not decrease" in problem for problem in problems)


def test_measured_curve_can_replace_the_default() -> None:
    curve = {
        "source": "stacked-ring test, 2026-11-01",
        "points": [
            {"h_a_per_m": 0, "b_t": 0},
            {"h_a_per_m": 1000, "b_t": 1.2},
            {"h_a_per_m": 5000, "b_t": 1.6},
        ],
    }
    config = parse_run_config({"budget_usd": 10, "steel_bh_curve": curve})
    assert config["steel_bh_curve"] == curve


def test_non_object_document_is_rejected() -> None:
    with pytest.raises(ConfigError):
        parse_run_config([1, 2, 3])  # type: ignore[arg-type]


def test_fill_defaults_does_not_change_its_input() -> None:
    document = {"budget_usd": 10}
    filled = fill_defaults(document)
    assert document == {"budget_usd": 10}
    assert filled["dx_sim_m"] == 0.005
    filled["c_elec_items"][0]["cost_usd"] = 0
    assert load_schema("run-config")["properties"]["c_elec_items"]["default"][0]["cost_usd"] == 600


def test_load_from_file_and_bad_json(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"budget_usd": 25, "dx_sim_m": 0.02}), encoding="utf-8")
    config = load_run_config(path)
    assert config["dx_sim_m"] == 0.02
    assert config.budget_usd == 25
    assert json.loads(config.to_json()) == dict(config.settings)

    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError) as info:
        load_run_config(path)
    assert "not valid JSON" in info.value.problems[0]


class TestSettingsHash:
    def test_is_sha256_of_canonical_json_without_the_budget(self, defaults: RunConfig) -> None:
        hashed = {k: v for k, v in defaults.settings.items() if k not in HASH_EXCLUDED_FIELDS}
        assert {"budget_usd"} == HASH_EXCLUDED_FIELDS
        assert defaults.settings_sha256 == canonical_sha256(hashed)
        assert len(defaults.settings_sha256) == 64

    def test_does_not_change_with_key_order(self) -> None:
        forward = {"budget_usd": 10, "dx_sim_m": 0.02, "b0_t": 0.3, "seed_count": 3}
        backward = dict(reversed(list(forward.items())))
        assert list(forward) != list(backward)
        assert (
            parse_run_config(forward).settings_sha256 == parse_run_config(backward).settings_sha256
        )

    def test_does_not_change_with_the_budget(self) -> None:
        a = parse_run_config({"budget_usd": 10, "dx_sim_m": 0.02}).settings_sha256
        b = parse_run_config({"budget_usd": 5000, "dx_sim_m": 0.02}).settings_sha256
        assert a == b

    def test_changes_with_any_other_setting(self) -> None:
        a = parse_run_config({"budget_usd": 10}).settings_sha256
        b = parse_run_config({"budget_usd": 10, "seed_count": 2}).settings_sha256
        assert a != b

    def test_spelling_out_a_default_does_not_change_the_hash(self) -> None:
        a = parse_run_config({"budget_usd": 10}).settings_sha256
        b = parse_run_config(
            {"budget_usd": 10, "dx_sim_m": 0.005, "preconditioner": "bddc"}
        ).settings_sha256
        assert a == b

    def test_integral_floats_hash_like_integers(self) -> None:
        assert settings_hash({"step_size_factor": 2}) == settings_hash({"step_size_factor": 2.0})
        assert canonical_json({"a": 2.0, "b": [1.0, 1.5]}) == b'{"a":2,"b":[1,1.5]}'

    def test_canonical_json_is_sorted_compact_utf8(self) -> None:
        assert (
            canonical_json({"b": 1, "a": {"d": None, "c": True}})
            == b'{"a":{"c":true,"d":null},"b":1}'
        )
        assert canonical_json({"unit": "m³"}) == '{"unit":"m³"}'.encode()

    def test_canonical_json_refuses_nan(self) -> None:
        with pytest.raises(ValueError, match="NaN"):
            canonical_json({"x": float("nan")})
