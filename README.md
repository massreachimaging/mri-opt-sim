# mri-opt-sim

The simulator of the Mass Reach Imaging magnet optimiser: meshing, forward and adjoint
finite-element solves with NGSolve, random seeds, the trust-region optimiser loop, saving and
continuing runs, and the agent that runs on a cloud machine and talks to
[mri-opt-api](https://github.com/massreachimaging/mri-opt-api). It also owns the data schemas that
the API and the website build on.

The optimiser searches for the cheapest iron-and-ferrite permanent magnet per cubic metre of
homogeneous field volume for a low-cost MRI scanner. The algorithm is written out in
[`docs/spec.md`](docs/spec.md); the software around it, and the rules this repository is developed
by, are in [`docs/system.md`](docs/system.md). Milestones are in [`docs/build-plan.md`](docs/build-plan.md).

**Nothing here runs a real optimisation on a personal computer.** Real runs only happen on Azure
spot machines that the system starts, inside this repository's container image. Tests use tiny
problems only.

## What is where

| Path | What |
|---|---|
| `src/mriopt_sim/` | The Python package `mriopt_sim`; the command is `mriopt-sim`. |
| `schema/` | The JSON Schemas (draft 2020-12) this repository owns: `run-config`, `iteration`, `snapshot`, `resolve` and `machine-protocol`. `schema/examples/` holds example documents that the tests validate. |
| `tests/` | pytest tests. |
| `docker/Dockerfile` | The container image published to `ghcr.io/massreachimaging/mri-opt-sim`. |
| `docs/` | `system.md`, `spec.md`, `build-plan.md`, `decisions.md` (notable implementation choices), `questions.md` (open questions and David's answers), `checks.md` (the checks before real spending). |
| `.github/workflows/` | `ci.yml` (every push and pull request) and `release.yml` (on a `v*` tag). |

## Developing

Requirements: Python 3.12 and [uv](https://docs.astral.sh/uv/). Everything else comes from the
committed lock file.

```bash
uv sync --locked
```

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```

`uv run mriopt-sim version` prints the package, NGSolve and schema versions, the CPU model,
its instruction-set flags (AVX2, AVX-512) and the core count as JSON.

Conventions (system document, section 17): type hints everywhere, `ruff` for linting and
formatting, `mypy --strict`, British spelling in anything a person reads, SI units with the unit in
the field name (`dx_sim_m`, `b0_t`), and comments that explain the physics in plain words.

## Testing

`uv run pytest` runs everything in `tests/`. The tests are small enough to finish in seconds in CI.
Milestone S1 covers the schemas (they are valid, versioned and complete; the defaults validate;
every per-batch setting of system section 13.2 is present with its stated default; invalid
configurations are rejected with readable messages; the settings hash is independent of key
order), the random streams (every stream repeats for the same seed number and a stream restored
from saved state continues identically) and the `version` command. Later milestones add the
analytic field checks, the adjoint gradient check, repeatability and continue-from-iteration-k
tests described in system section 15.

## The container

```bash
docker build -f docker/Dockerfile -t mri-opt-sim:dev .
docker run --rm mri-opt-sim:dev version
```

The base image and the `uv` image are pinned by digest and every Python dependency by the lock
file, so the image digest identifies exactly what ran. The image runs as a non-root user and its
entrypoint is `mriopt-sim`.

## How it is deployed

CI builds the image on every push and pull request without pushing it. When David publishes a
GitHub release with a `v*` tag, the release workflow builds the image, pushes it to
`ghcr.io/massreachimaging/mri-opt-sim:<version>` and writes the image digest into the release
notes. The API pins one release in its `sim-version.txt`, copies that release's schema files, and
records the image digest with every batch. The worker in mri-opt-api starts Azure spot machines
from a gallery image that holds this container, which runs `mriopt-sim agent` and talks to the API
at `/api/machine/v1/`; the machines never hold storage keys or cloud credentials.

## Licence

MIT, copyright Mass Reach Imaging. See [`LICENSE`](LICENSE).
