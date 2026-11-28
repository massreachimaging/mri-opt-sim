"""Canonical JSON and SHA-256 hashing of settings and other documents.

The settings hash is the SHA-256 of the settings document written as canonical JSON: keys sorted,
no whitespace, UTF-8 (system document, section 6; build plan S1). Two extra rules make the hash
depend on the values rather than on how they were typed, following RFC 8785's treatment of
numbers: a float with no fractional part is written as an integer (``2.0`` and ``2`` hash alike),
and NaN or infinite values are refused because JSON has no representation for them.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any

JsonValue = None | bool | int | float | str | Sequence[Any] | Mapping[str, Any]


def _normalise(value: Any) -> Any:
    """Return ``value`` with integral floats turned into ints, recursively; refuse NaN or inf."""
    if isinstance(value, bool) or value is None or isinstance(value, str | int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError("canonical JSON cannot represent NaN or infinity")
        return int(value) if value.is_integer() else value
    if isinstance(value, Mapping):
        return {str(key): _normalise(item) for key, item in value.items()}
    if isinstance(value, Sequence):
        return [_normalise(item) for item in value]
    raise TypeError(f"cannot canonicalise a value of type {type(value).__name__}")


def canonical_json(value: JsonValue) -> bytes:
    """Return ``value`` as canonical JSON bytes: sorted keys, no whitespace, UTF-8."""
    text = json.dumps(
        _normalise(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return text.encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """Return the SHA-256 of ``data`` as 64 lowercase hexadecimal characters."""
    return hashlib.sha256(data).hexdigest()


def canonical_sha256(value: JsonValue) -> str:
    """Return the SHA-256 (hex) of the canonical JSON of ``value``."""
    return sha256_hex(canonical_json(value))
