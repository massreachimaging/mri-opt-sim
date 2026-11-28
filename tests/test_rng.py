"""The named random streams: repeatable, independent, and restorable from saved state."""

import json

import numpy as np
import pytest

from mriopt_sim.canonical import canonical_json
from mriopt_sim.rng import STREAM_NAMES, STREAM_PURPOSES, RunStreams
from mriopt_sim.schemas import iter_errors


def test_stream_names_are_the_six_the_spec_needs() -> None:
    assert STREAM_NAMES == (
        "blur_length",
        "noise_air",
        "noise_iron",
        "noise_ferrite",
        "ferrite_direction",
        "tie_break",
    )
    assert set(STREAM_PURPOSES) == set(STREAM_NAMES)


@pytest.mark.parametrize("name", STREAM_NAMES)
def test_every_stream_repeats_for_the_same_seed_number(name: str) -> None:
    first = RunStreams.for_seed(42)[name].random(1000)
    second = RunStreams.for_seed(42)[name].random(1000)
    np.testing.assert_array_equal(first, second)


@pytest.mark.parametrize("name", STREAM_NAMES)
def test_different_seed_numbers_give_different_numbers(name: str) -> None:
    assert not np.array_equal(
        RunStreams.for_seed(1)[name].random(16), RunStreams.for_seed(2)[name].random(16)
    )


def test_streams_are_independent_of_each_other() -> None:
    """Using one stream must never shift another."""
    untouched = RunStreams.for_seed(7)
    busy = RunStreams.for_seed(7)
    busy.tie_break.random(10_000)
    busy.blur_length.random(3)
    for name in STREAM_NAMES:
        if name in {"tie_break", "blur_length"}:
            continue
        np.testing.assert_array_equal(untouched[name].random(100), busy[name].random(100))


def test_streams_differ_from_each_other() -> None:
    streams = RunStreams.for_seed(3)
    draws = {name: tuple(streams[name].random(8)) for name in STREAM_NAMES}
    assert len(set(draws.values())) == len(STREAM_NAMES)


def test_state_round_trips_through_json_and_continues_identically() -> None:
    streams = RunStreams.for_seed(11)
    streams.noise_iron.standard_normal(1234)
    streams.tie_break.integers(0, 10, size=7)  # leaves a buffered 32-bit draw behind
    state = streams.to_state()

    text = json.dumps(state)
    restored = RunStreams.from_state(json.loads(text))
    assert restored.seed_number == 11
    assert restored.to_state() == state

    for name in STREAM_NAMES:
        np.testing.assert_array_equal(streams[name].random(500), restored[name].random(500))
        np.testing.assert_array_equal(
            streams[name].integers(0, 1_000_000, size=500),
            restored[name].integers(0, 1_000_000, size=500),
        )


def test_state_validates_against_the_iteration_schema() -> None:
    streams = RunStreams.for_seed(5)
    streams.ferrite_direction.standard_normal(3)
    state = streams.to_state()
    assert list(iter_errors("iteration", state, "/$defs/generator_state")) == []
    for stream_state in state["streams"].values():
        assert stream_state["bit_generator"] == "PCG64"
        assert isinstance(stream_state["state"], str) and stream_state["state"].isdigit()
        assert isinstance(stream_state["inc"], str) and stream_state["inc"].isdigit()


def test_state_is_canonical_json_hashable() -> None:
    state = RunStreams.for_seed(5).to_state()
    assert canonical_json(state) == canonical_json(json.loads(json.dumps(state)))


def test_restoring_from_a_truncated_state_fails_clearly() -> None:
    state = RunStreams.for_seed(1).to_state()
    del state["streams"]["tie_break"]
    with pytest.raises(ValueError, match="missing streams: tie_break"):
        RunStreams.from_state(state)


def test_unknown_stream_and_negative_seed_are_rejected() -> None:
    with pytest.raises(KeyError, match="unknown stream"):
        RunStreams.for_seed(1)["dice"]
    with pytest.raises(ValueError, match="non-negative"):
        RunStreams.for_seed(-1)


def test_first_draws_are_pinned() -> None:
    """Pin the first draw of each stream so a change to the derivation is noticed, not silent.

    Changing these values would break continuing every stored run from its saved state, so they
    may only change together with a schema major-version bump.
    """
    streams = RunStreams.for_seed(0)
    first = {name: float(streams[name].random()) for name in STREAM_NAMES}
    expected = {
        name: float(np.random.Generator(np.random.PCG64(child)).random())
        for name, child in zip(
            STREAM_NAMES, np.random.SeedSequence(0).spawn(len(STREAM_NAMES)), strict=True
        )
    }
    assert first == expected
