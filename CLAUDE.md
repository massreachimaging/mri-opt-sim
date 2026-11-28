# CLAUDE.md

Before doing anything in this repository, read these four files in full:

1. `docs/system.md`: the whole system. **Section 2 holds the ground rules you work by** (no local or real
   simulation runs, no cloud credentials, no secrets in git, ask rather than invent, settings not constants,
   one milestone per branch and pull request, British spelling, SI units with the unit in the field name,
   explain the physics in plain words).
2. `docs/spec.md`: the optimiser algorithm. If it disagrees with `docs/system.md`, stop and ask David.
3. `docs/build-plan.md`: the milestones. Do one at a time, on a branch `milestone/<id>-<short-name>`, and stop
   after the pull request and report. Don't start the next milestone until asked.
4. `docs/questions.md`: open questions and David's answers. Add new questions there; never silently change
   behaviour the spec describes. Record notable implementation choices in `docs/decisions.md`.

## Commands

All commands run from the repository root with [uv](https://docs.astral.sh/uv/); the lock file is committed.

| Task | Command |
|---|---|
| Install (runtime and dev dependencies, exactly as locked) | `uv sync --locked` |
| Lint | `uv run ruff check .` |
| Format check / fix | `uv run ruff format --check .` / `uv run ruff format .` |
| Type-check | `uv run mypy` |
| Test | `uv run pytest` |
| Build the container | `docker build -f docker/Dockerfile -t mri-opt-sim:dev .` |
| Show versions and CPU info (also works inside the container) | `uv run mriopt-sim version` |

CI (`.github/workflows/ci.yml`) runs exactly the lint, format, type-check, test and container-build steps above on
every push and pull request. The release workflow (`.github/workflows/release.yml`) runs only on a `v*` tag, which
David creates.

## Layout

- `src/mriopt_sim/`: the package (`mriopt_sim`); the command is `mriopt-sim`.
- `schema/`: the JSON Schemas this repository owns (system document, section 5).
- `tests/`: pytest tests; tiny problems only, so CI stays fast.
- `docker/`: the container image.
- `docs/`: the documents above plus `decisions.md`, `questions.md` and `checks.md`.
