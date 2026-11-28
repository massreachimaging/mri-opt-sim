# Decisions

Notable implementation choices that the spec and the system document leave open (system document,
section 2, rule 6). Each entry says what was decided, why, and where it lives. Decisions are
numbered by milestone. Questions for David are in `docs/questions.md`; when an answer changes a
decision, update the entry rather than appending a contradiction.

## Milestone S1

### S1-1 · NGSolve 6.2.2608

Pinned `ngsolve==6.2.2608`, the latest stable release on PyPI (1 October 2026) with CPython 3.12
`manylinux_2_28` x86-64 wheels. Newer `6.2.2608.postNNN.dev0` builds exist but are development
snapshots, which rule 1's "pinned, repeatable" container would not want. It pulls in
`netgen-mesher 6.2.2608`, `netgen-occt` and `ngsolve-openblas`. Checked in this environment:
`import ngsolve` works headless; its core libraries need no X11 or OpenGL (only the GUI modules
do, and nothing imports them), but the bundled OpenBLAS needs the system `libquadmath0`, which the
Dockerfile installs. Every other dependency is pinned to the latest release at the time
(NumPy 2.5.5, SciPy 1.18.1, zstandard 0.25.0, jsonschema 4.26.0; ruff, mypy, pytest and stubs in
the `dev` group), and `uv.lock` is committed. Python is `==3.12.*` as the system document says.

### S1-2 · Where the schemas live and how the package finds them

The five schema files are at `schema/` in the repository root, which is what the system document
and the API's `sync-schema.sh` expect. The wheel also carries them as `mriopt_sim/schema/`
(hatchling `force-include`), so the installed package in the container needs no checkout.
`mriopt_sim.schemas.schema_dir()` uses the packaged copy when it exists and falls back to the
repository's `schema/` in an editable install. All five schemas share one `referencing.Registry`,
registered both under their `$id` (`https://massreachimaging.com/schema/mri-opt-sim/<file>`) and
under the bare file name, so a `$ref` such as `iteration.schema.json#/$defs/generator_state`
resolves. The `$id` host is an identifier only; nothing is served there.

### S1-3 · The settings hash leaves out the budget, and canonical JSON follows RFC 8785 for numbers

`settings_sha256` is the SHA-256 of the canonical JSON (sorted keys, no whitespace, UTF-8) of the
settings document with every default filled in and `budget_usd` removed (see Q1 in
`docs/questions.md`: the budget can be raised after the batch exists). Hashing the filled document
means that spelling out a default does not change the hash. Two rules from RFC 8785 make the hash
depend on values rather than spelling: a float with no fractional part is written as an integer
(`2.0` hashes like `2`), and NaN or infinity are refused. Lives in `mriopt_sim.canonical` and
`mriopt_sim.config`.

### S1-4 · Settings whose default is "derived" are stored as `null`

Six settings have a default that depends on other settings or on the server: `dx_seed_noise_m`
(= Δx_sim), `blur_length_min_m` (= Δx_sim), `blur_length_max_m` (= the starting box's diagonal,
which needs the grid's rounding from S2), `ferrite_h_lim_a_per_m` (= H_cj), `first_seed_number`
(next unused, chosen by the API) and `azure_region` (cheapest allowed, chosen by the worker).
`iteration_limit` is `null` for "none". The schema gives each the default `null` and its
description says what `null` means; the stored document keeps the `null`, and the code that uses
the setting resolves it at run time. This keeps the stored settings explicit about what was
derived, so the hash of "all defaults" is the same whatever the derived value turns out to be, and
a change in how a derived value is computed is a code change, not a settings change.

### S1-5 · Cross-field checks in the loader

JSON Schema cannot compare two fields, so `mriopt_sim.config` checks after validation that the void
fits inside the seeded region, the trust-region shrink threshold is below the grow threshold,
Δx_sim is a whole multiple of the seed-noise spacing, the blur-length range is ordered, H_cb does
not exceed H_cj, and the B–H table starts at H = 0 with H strictly increasing and B non-decreasing.
Every problem is reported at once, each line naming its field as a JSON-pointer-like path.

### S1-6 · Random streams

`SeedSequence(seed_number).spawn(6)` gives one child per stream in the fixed order `blur_length`,
`noise_air`, `noise_iron`, `noise_ferrite`, `ferrite_direction`, `tie_break`, each driving a
PCG64 generator. Names may only be appended; reordering would change every stored run's meaning,
which is a schema major-version change. The serialised state writes the two 128-bit PCG integers
as decimal strings because JSON numbers cannot hold them; `has_uint32` and `uinteger` are kept so
a restored stream continues bit for bit even mid-draw. The spec's other random uses (resampling
and map layout in 3.8) belong to the worker, not the simulator (see Q2).

### S1-7 · The delta's binary layout

Defined in `iteration.schema.json` under `x-delta-layout`: 20-byte little-endian records
(`i`, `j`, `k` as uint16, `material` as uint8, one reserved zero byte, then three float32 direction
components), concatenated with no header and compressed with zstd. The reserved byte keeps the
direction 4-byte aligned so NumPy can view the buffer without copying. A `seed` delta lists every
non-air cell (its parent is all air); a `growth` delta is empty because only the box changes.

### S1-8 · The snapshot container

A NumPy `.npz` written uncompressed with `numpy.savez` and then compressed as one file with zstd
(extension `.npz.zst`), so one hash covers everything and zstd, which is faster than zip's deflate,
does the compressing. Arrays: `material` (uint8, octant cells), `direction` (float32, × 3),
`b_abs_void_t` (float32, void cells of the octant) and `state_json` (the UTF-8 bytes of the state
block as a uint8 array). The state block is what `snapshot.schema.json` validates.

### S1-9 · The machine protocol's shapes

All bodies are JSON. The iteration upload carries its delta inline as base64 (deltas are small;
one request, one idempotency check). A snapshot upload is the raw zstd file as the PUT body with
its SHA-256 in `X-Snapshot-SHA256`, so the API can stream it to storage and check the hash without
buffering. The state download is `multipart/mixed`: a JSON manifest first, then the snapshot and
deltas as binary parts in the manifest's order. The root of `machine-protocol.schema.json` is the
spool envelope the agent writes to disk (`message`, `path`, `spooled_at`, `body`), so a spool file
is validated by the same schema as the messages it carries. Run and machine ids are opaque strings
the API issues.

### S1-10 · The iteration record is grouped

The record nests its metadata into `score`, `switch_point`, `box`, `materials`,
`demagnetisation`, `walls`, `field`, `homogeneous_region`, `pieces`, `solver`, `hashes`,
`generator_state` and `delta`, with `additionalProperties: false` throughout, so a renamed or
missing item fails validation rather than disappearing. "Distance from each outer wall" is
reported for the octant's three outer faces (+x, +y, +z); the mirror planes are not walls. Angles
are in radians, remanence lost in tesla × cubic metres, and the list of cells whose B_r was
lowered goes into the field hash but is not stored separately (its count is).

### S1-11 · The container

`python:3.12-slim-bookworm` and `ghcr.io/astral-sh/uv:0.11.32`, both pinned by their multi-arch
index digest (fetched 28 November 2026). Dependencies are installed first from the lock file and
the package second, so the dependency layer is cached between builds. The package is installed
non-editable into `/app/.venv`; the image runs as user `mriopt` (uid 1000), has a spool volume at
`/var/lib/mriopt`, and its entrypoint is `mriopt-sim` with `version` as the default command.
Image labels follow the OCI conventions; the release workflow adds the version and commit.

### S1-12 · GitHub Actions pinned to major version tags

`actions/checkout@v4`, `astral-sh/setup-uv@v5` (with uv pinned to 0.11.32), `docker/*@v3`/`v6`.
Pinning to commit SHAs would be tighter, but this session could not reach those repositories to
verify SHAs, and an unverifiable SHA is worse than a tag. David may tighten this later. The release
workflow refuses a tag that does not match the version in `pyproject.toml`, pushes with
`provenance: false` so the recorded digest is the image's own manifest digest, and appends the
digest to the release notes rather than replacing them.

### S1-13 · Tooling choices

`argparse` for the command line (no extra dependency; rule 7). The NGSolve version in
`mriopt-sim version` comes from the installed distribution's metadata rather than from importing
NGSolve, which is instant and needs no GUI libraries; the CI smoke test imports NGSolve inside the
container separately. CPU model and instruction-set flags are read from `/proc/cpuinfo`, which is
all the Azure machines have. `ruff` runs a broad rule set with the ambiguous-Unicode rules switched
off because the spec's symbols (ℓ, Δ, μ) appear in docstrings on purpose. `mypy --strict` runs on
the package; `types-jsonschema` and `scipy-stubs` supply stubs, and the NGSolve modules are
untyped. The package version is `0.1.0.dev0` until S5 sets `0.1.0` for the first release.
