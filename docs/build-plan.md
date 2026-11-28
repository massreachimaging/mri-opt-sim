# mri-opt-sim build plan

Read `docs/system.md` (rules in section 2) and `docs/spec.md` before any milestone. The Python package is `mriopt_sim` (src layout) and the command is `mriopt-sim`. Tests use tiny problems only (for example 20–40 mm cells in a small box) so CI stays fast; real runs only ever happen on cloud machines started by the system.

Every milestone ends the same way: tests pass locally and in CI, a pull request is open, and you report what was built, how it was tested, what was skipped or stubbed, open questions (also in `docs/questions.md`), and anything David has to do. Then stop.

---

## S1 · Skeleton, schemas, container and CI

Build:

1. Repository layout: `src/mriopt_sim/`, `tests/`, `schema/`, `docs/`, `docker/`, `.github/workflows/`. Add `README.md`, `CLAUDE.md`, `LICENSE` (MIT, copyright Mass Reach Imaging), `docs/decisions.md`, `docs/questions.md` and `docs/checks.md` (a template for recording the checks in system section 16).
2. A `uv` project on Python 3.12 with a committed lock file. Pin NGSolve (the latest stable release with Linux x86-64 wheels; record the version and why in `docs/decisions.md`), NumPy, SciPy, zstandard and jsonschema. Add ruff, mypy and pytest.
3. The five JSON Schemas in system section 5, complete:
   - `run-config.schema.json` has every per-batch setting in system section 13.2, each with type, SI unit in the field name, default, minimum and maximum where sensible, a plain-English description, and `x-ui` hints (group, label, display unit and conversion factor, order, help text). The C_elec default is the itemised list in spec step 1, totalling $8,000. The steel B–H curve is a table of (H, B) pairs with the AISI 1010 default filled in in S2 (leave a clearly marked placeholder until then).
   - `iteration.schema.json` covers every metadata item in spec 3.6 plus the fields in system section 5.
   - `snapshot.schema.json`, `resolve.schema.json` and `machine-protocol.schema.json` as described in system sections 4, 7 and 8.
   - Each has `schema_version` 0.1.0.
4. A config loader: read JSON, validate against the schema, fill defaults, and compute the settings hash as SHA-256 of canonical JSON (sorted keys, no whitespace, UTF-8).
5. `rng.py`: NumPy PCG64 generators derived from `SeedSequence(seed_number)`, with separate named child streams for the blur length, each material's noise field, ferrite directions and tie-breaks, so adding a use of one stream never shifts another. Generator state can be serialised to JSON and restored exactly.
6. A Dockerfile with a base image pinned by digest, a non-root user and the package installed; entrypoint `mriopt-sim`. `mriopt-sim version` prints the package, NGSolve and schema versions, CPU model, instruction-set flags (AVX2, AVX-512) and core count as JSON.
7. CI on every push and pull request: ruff, mypy, pytest, and a container build (not pushed). A release workflow that, on a `v*` tag, builds and pushes `ghcr.io/massreachimaging/mri-opt-sim:<version>` and writes the image digest into the GitHub release notes. Don't create a tag.

Acceptance:

- CI is green and the container builds.
- Schema tests: the defaults validate; every setting in system section 13.2 is present with its stated default; invalid configs are rejected with readable messages; the settings hash doesn't change with key order.
- Generator tests: every stream repeats for the same seed number, and a stream restored from saved state continues identically.

---

## S2 · Grid, mesh and forward solve

Build:

1. **Grid** (`grid.py`): the octant's cell grid from the settings (seeded region plus the air buffer, rounded to whole cells), the void mask, the design mask, conversion between full-machine and octant sizes, the mirror rules for ferrite directions (spec step 2), and a growth function that adds cells on chosen outer faces while keeping every existing index (system section 4).
2. **Mesh** (`mesh.py`): the design region is meshed in alignment with the cells (structured; each cube split into tetrahedra in a pattern whose faces match between neighbours, or hexahedra if NGSolve couples them cleanly to the outer region). The outer air margin, one box-width beyond each outer face of the octant by default, is meshed by Netgen with elements coarsening outward and conforming to the design region's boundary. Meshing must be deterministic (single-threaded Netgen, fixed parameters). Each element knows its cell, so changing a cell's material changes coefficients, not the mesh. If joining the structured region to the Netgen region proves impractical, write the problem and options in `docs/questions.md` and stop before choosing.
3. **Materials** (`materials.py`): the AISI 1010 B–H curve from a published source (cite it in `docs/decisions.md`), stored as the default table in the run-config schema, with a smooth, monotone interpolation that gives μ(H) and its derivative for Newton's method; a measured curve can replace it through the settings. Ferrite is a straight recoil line: B = μ₀ μ_rec H + B_r m̂, with μ_rec = B_r ÷ (μ₀ H_cb).
4. **Forward solve** (`fem.py`): magnetic scalar potential φ with H = −∇φ and the weak form of "no net flux of B out of any region". Boundary conditions: φ = 0 on z = 0; no flux of B through x = 0 and y = 0 (the natural condition); the asymptotic condition ∂φ/∂r = −2φ/r on the outer edge, with r measured from the centre of the void. For re-solve checks only, also: no flux of B through the outer edge, φ = 0 on it, and NGSolve's perfectly matched layer. Newton's method with a line search for the iron; each step solved by conjugate gradients with the preconditioner from the settings (BDDC by default; geometric multigrid and PETSc algebraic multigrid as options if the pinned NGSolve build supports them, otherwise say so); tolerances and iteration limits from the settings; warm start from a previous solution; the thread count from the settings through NGSolve's TaskManager. It returns H and B per cell (cell averages), |B| at every void sample point (cell centres), and solver statistics (Newton iterations, linear iterations, times).
5. An internal "no symmetry" mode, used only by tests, that solves the full machine without mirror planes.
6. **Analytic tests** from system section 15: a uniformly magnetised cube (recoil permeability 1) against its closed-form field; a linear iron sphere (staircased from cells on a fine grid, with the tolerance justified) in a uniform applied field, where H inside is 3 ÷ (μ_r + 2) of the outside H; one octant against the full model for a design that is mirror-symmetric; and the asymptotic edge against a dipole's far field.

Acceptance:

- The analytic tests pass with tolerances stated and justified in the tests.
- A 20 mm test problem solves in CI in under a few minutes.
- The same input solved twice on one thread gives bit-identical fields.

---

## S3 · Demagnetisation, score, adjoint and predictions

Build:

1. **Demagnetisation correction** (spec 3.4): for each ferrite cell, h_e = −H_e · m̂_e from the cell-averaged H. Cells with h_e > H_lim keep the fraction of their remanence set by the settings (default 0%). Re-solve once, warm-started; skip the second solve if no cell fails. Record the counts, largest excess, total remanence lost and cells still past their knee after the second solve.
2. **Score** (spec 3.4): the homogeneous mask at the void sample points; face-connected regions (6 neighbours); V as the largest region's volume for the whole machine; the number of regions; δ₁ in stage one; the material cost C for the whole machine; J for each stage.
3. **Adjoint** (spec 3.5): one extra linear solve on the corrected field with the lowered B_r values held fixed, using the last Newton system. Stage one's source is the closest sample point. Stage two's source is the edge surface of the main homogeneous region, weighted as in spec 3.5 with the cap applied as proposed in note A26, unless `docs/questions.md` records a different decision by David. Mark the A26 code as provisional. Define the edge faces and how ∇e is estimated in `docs/decisions.md`.
4. **Sensitivities and predictions** (spec 3.5): P_e per cell; for every design cell, the predicted ΔV for each other state (air, iron, ferrite along −P_e / |P_e|, or a ferrite cell re-pointed), using the ON/OFF method, with every prediction of a cell turning into iron multiplied by 3 ÷ (μ_r + 2), μ_r read from the B–H curve at the cell's field before the flip. ΔC is the price difference × cell volume × 8. ΔJ from the ranking formula. Each cell keeps its best change; cells predicted to improve J are ranked, with exact ties broken by the tie-break stream.
5. **Tests**: the adjoint gradient check against finite differences on small problems for both stage functionals (perturb one ferrite cell's B_r and one iron cell's permeability; state the tolerance, aiming for a relative error under 10⁻⁴); the demagnetisation correction on a thin ferrite plate magnetised through its thickness, which should fail; connectivity and V on hand-built masks; the ranking formula on the spec's example (ferrite at three times iron's price needs three times the volume to rank equally).

Acceptance: all of the above pass in CI.

---

## S4 · Seeds, the optimiser loop, saving and continuing

Build:

1. **Seeds** (spec 3.3): ℓ drawn log-uniformly over the configured range; three bell-curve noise fields on the seed-noise grid (Δx_sim by default; when finer, averaged into each cell before materials are chosen, as in spec 3.9), mirrored across the three planes before blurring; blurred with weight exp(−r² / 2ℓ²); each rescaled to a spread of 1; each cell takes the material with the highest value; the void and the buffer forced to air; every face-connected ferrite group, taken over the whole mirrored machine, gets one random direction from the direction stream, mirrored by the rules in spec step 2. Record how the blur treats the outer faces in `docs/decisions.md`.
2. **Trust-region loop** (spec 3.5–3.6): trial building, rejection rules, gain ratio, f updates from the settings, stage switch and switch-point record, ending at a local optimum, the iteration limit, and "never reached the band".
3. **Growth** (spec 3.6): detect material in the outermost layer of any outer face; grow only those faces by the growth step (default 1% of the box's length in that direction, at least one cell); move the air margin; rebuild the mesh; solve and score again; save a `growth` iteration with a snapshot; continue with the same f. Stop with `safety_limit` if any side would exceed the safety limit.
4. **Metadata**: every item in spec 3.6, including the depth curve (Euclidean distance transform), the largest inscribed sphere, the fully homogeneous cube count, separate iron pieces and ferrite groups, how far ferrite directions stray from ±z, solver statistics, and the four hashes from spec 3.1.
5. **Saving** (system section 4): iteration records matching the schema, binary deltas compressed with zstd, and snapshots, written through a `Sink` interface. Implement a local-directory sink for tests; the API sink comes in S5.
6. **Continuing**: rebuild the state at iteration k from a snapshot and deltas, then continue numbering from k + 1. Branching is the API's business; the simulator only needs "start from this state".
7. A test-only CLI, `mriopt-sim run --config FILE --seed N --out DIR --max-iterations M`, that prints a warning that real runs go through the website.
8. **Tests**: repeatability (one thread, identical hashes at every iteration); continuing from iteration k matches the uninterrupted run; growth on one face keeps every index and material and adds air only there; seeds have roughly a third of each material over many seeds and are mirror-symmetric; a case that never reaches the band; the iteration limit.

Acceptance: all tests pass in CI within a reasonable time.

---

## S5 · Cloud agent, re-solves and the first release

Build:

1. **`mriopt-sim agent`** (system section 8): read the API URL, machine ID and token from the cloud-init environment; `hello`; for each assignment start a worker process pinned to its own cores, with the thread count from the settings; an API sink that spools to local disk and uploads in order with retries and backoff, treating "same content already stored" as success; a heartbeat thread that applies stop commands; an Azure Scheduled Events watcher (the instance metadata endpoint, `Preempt` events) that posts `/eviction` and flushes the spool; log shipping with heartbeats; `finish` and `error` reporting; exit when every slot is done.
2. **Rebuilding from the API**: fetch the state at iteration k and continue.
3. **Re-solve jobs** (system section 7): load the design and solve it under each requested variant in turn, on the same machine, each with the demagnetisation correction: split cells by 2, 4 or 8, outer-edge condition, margin multiplier, preconditioner, element order, threads. The first variant is the reference. Upload each variant's |B| in the void and the statistics against the reference (largest and mean change in ppm, change in V, solve times).
4. **A fake API** in the tests that implements the machine protocol, used to test dropped connections, duplicate uploads, conflicts, stop, eviction notice and continuing.
5. **Sizing note** in `docs/decisions.md`: estimate memory and time per seed at the default settings, and say whether two seeds fit in a Standard_F16als_v7's memory. If not, say what to change.
6. **Release**: set the version to 0.1.0. In your report, tell David to create the GitHub release `v0.1.0` (which runs the release workflow) and then make the container package public in the organisation's package settings.

Acceptance: agent tests pass against the fake API; a re-solve test on a tiny design passes; the release workflow is ready.
