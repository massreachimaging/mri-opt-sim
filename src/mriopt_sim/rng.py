"""Pseudo-random streams for a run (spec 3.1, 3.3, 3.5).

All randomness in a run comes from its seed number. ``SeedSequence(seed_number)`` is spawned into
one child per named stream, each driving its own NumPy PCG64 generator, so adding a use of one
stream (say, drawing more tie-breaks) never shifts the numbers another stream produces. The child
keys are fixed by :data:`STREAM_NAMES` order: never reorder or remove a name; append new ones.

The complete state of every stream can be written as JSON (``iteration.schema.json``,
``$defs/generator_state``) and restored exactly, which is what lets a run continue from any saved
iteration as if it had never stopped.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

STREAM_NAMES: tuple[str, ...] = (
    "blur_length",
    "noise_air",
    "noise_iron",
    "noise_ferrite",
    "ferrite_direction",
    "tie_break",
)
"""The named streams, in child-key order. Append only."""

STREAM_PURPOSES: Mapping[str, str] = {
    "blur_length": "the seed's blur length ℓ (spec 3.3)",
    "noise_air": "the seed's air noise field (spec 3.3)",
    "noise_iron": "the seed's iron noise field (spec 3.3)",
    "noise_ferrite": "the seed's ferrite noise field (spec 3.3)",
    "ferrite_direction": "random magnetisation directions of ferrite groups (spec 3.3)",
    "tie_break": "exact ties in the ranking of candidate changes (spec 3.5)",
}

_BIT_GENERATOR = "PCG64"


def _state_to_json(generator: np.random.Generator) -> dict[str, Any]:
    """Serialise one PCG64 generator's exact state. 128-bit integers become decimal strings."""
    raw = generator.bit_generator.state
    if raw["bit_generator"] != _BIT_GENERATOR:  # pragma: no cover - guards a programming error
        raise TypeError(f"expected a {_BIT_GENERATOR} generator, got {raw['bit_generator']}")
    return {
        "bit_generator": _BIT_GENERATOR,
        "state": str(raw["state"]["state"]),
        "inc": str(raw["state"]["inc"]),
        "has_uint32": int(raw["has_uint32"]),
        "uinteger": int(raw["uinteger"]),
    }


def _state_from_json(state: Mapping[str, Any]) -> np.random.Generator:
    """Rebuild one PCG64 generator from its serialised state."""
    if state["bit_generator"] != _BIT_GENERATOR:
        raise ValueError(f"expected a {_BIT_GENERATOR} state, got {state['bit_generator']!r}")
    bit_generator = np.random.PCG64()
    bit_generator.state = {
        "bit_generator": _BIT_GENERATOR,
        "state": {"state": int(state["state"]), "inc": int(state["inc"])},
        "has_uint32": int(state["has_uint32"]),
        "uinteger": int(state["uinteger"]),
    }
    return np.random.Generator(bit_generator)


@dataclass(frozen=True)
class RunStreams:
    """The named random streams of one run.

    Use :meth:`for_seed` to start a run and :meth:`from_state` to continue one. Get a stream with
    ``streams.blur_length`` or ``streams[name]``; each is an ordinary ``numpy.random.Generator``.
    """

    seed_number: int
    _generators: Mapping[str, np.random.Generator]

    @classmethod
    def for_seed(cls, seed_number: int) -> RunStreams:
        """Create the streams of a fresh run from its seed number."""
        if seed_number < 0:
            raise ValueError(f"seed_number must be non-negative, got {seed_number}")
        children = np.random.SeedSequence(seed_number).spawn(len(STREAM_NAMES))
        generators = {
            name: np.random.Generator(np.random.PCG64(child))
            for name, child in zip(STREAM_NAMES, children, strict=True)
        }
        return cls(seed_number=seed_number, _generators=generators)

    @classmethod
    def from_state(cls, state: Mapping[str, Any]) -> RunStreams:
        """Restore every stream exactly from a serialised ``generator_state`` document."""
        streams: Mapping[str, Any] = state["streams"]
        missing = [name for name in STREAM_NAMES if name not in streams]
        if missing:
            raise ValueError(f"generator state is missing streams: {', '.join(missing)}")
        generators = {name: _state_from_json(streams[name]) for name in STREAM_NAMES}
        return cls(seed_number=int(state["seed_number"]), _generators=generators)

    def to_state(self) -> dict[str, Any]:
        """Serialise every stream's exact state as a ``generator_state`` document."""
        return {
            "seed_number": self.seed_number,
            "streams": {name: _state_to_json(self._generators[name]) for name in STREAM_NAMES},
        }

    def __getitem__(self, name: str) -> np.random.Generator:
        """Return one stream by name."""
        try:
            return self._generators[name]
        except KeyError:
            raise KeyError(
                f"unknown stream {name!r}; expected one of {', '.join(STREAM_NAMES)}"
            ) from None

    @property
    def blur_length(self) -> np.random.Generator:
        """Stream for the seed's blur length ℓ."""
        return self._generators["blur_length"]

    @property
    def noise_air(self) -> np.random.Generator:
        """Stream for the seed's air noise field."""
        return self._generators["noise_air"]

    @property
    def noise_iron(self) -> np.random.Generator:
        """Stream for the seed's iron noise field."""
        return self._generators["noise_iron"]

    @property
    def noise_ferrite(self) -> np.random.Generator:
        """Stream for the seed's ferrite noise field."""
        return self._generators["noise_ferrite"]

    @property
    def ferrite_direction(self) -> np.random.Generator:
        """Stream for random ferrite magnetisation directions."""
        return self._generators["ferrite_direction"]

    @property
    def tie_break(self) -> np.random.Generator:
        """Stream for breaking exact ties in the candidate ranking."""
        return self._generators["tie_break"]
