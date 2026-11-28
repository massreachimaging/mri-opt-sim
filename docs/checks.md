# Checks before real spending

The six checks of system document section 16 (spec: "Checks before real spending"). Nothing in the
software enforces them. David or Claude Code works through them with the website or the API and
records the results here, one entry per attempt, newest first within each check. Fill in the
template below; keep the entries short and link to the batch or run on the website.

Common fields for every entry:

- **Date** (UTC) and **who** ran it.
- **Simulator release** (`vX.Y.Z`) and **image digest** (`sha256:…`).
- **Batch / run** links on optimiser.massreachimaging.com.
- **Result**: pass, fail, or inconclusive, with the numbers that decide it.
- **Notes**: anything surprising, and what was changed because of it.

---

## 1. All tests in section 15 pass in GitHub Actions

Simulator, API and web test suites all green on the commits being released.

| Date | Who | Repository and commit | CI run | Result | Notes |
|---|---|---|---|---|---|
| | | mri-opt-sim @ | | | |
| | | mri-opt-api @ | | | |
| | | mri-opt-web @ | | | |

## 2. Coarse smoke run end to end

One machine, Δx_sim 20 mm, a few dollars of budget. Live iterations on the website; stop and
continue; a simulated eviction (`az vm simulate-eviction`, run by David); a budget stop; money
added; continue.

| Date | Who | Release / digest | Batch | Step | Result | Notes |
|---|---|---|---|---|---|---|
| | | | | live iterations shown | | |
| | | | | stop, then continue from the last iteration | | |
| | | | | simulated eviction, automatic continue | | |
| | | | | budget stop | | |
| | | | | budget raised, continued | | |
| | | | | hashes of the continued run match an uninterrupted run | | |

## 3. Solver accuracy (spec 3.9): splitting cells changes |B| in the void by under 50 ppm

Before any 5 mm run exists, use a design from the coarse run split down to 5 mm and 2.5 mm cells;
repeat on the first real 5 mm design.

| Date | Who | Release / digest | Source run, iteration | Split | Largest change (ppm) | Mean change (ppm) | Change in V (m³) | Result |
|---|---|---|---|---|---|---|---|---|
| | | | | 20 mm → 5 mm (×4) | | | | |
| | | | | 20 mm → 2.5 mm (×8) | | | | |
| | | | | 5 mm → 2.5 mm (×2) | | | | |
| | | | | 5 mm → 1.25 mm (×4) | | | | |

## 4. Air margin: other edge conditions change |B| in the void by under 50 ppm

Re-solve one converged design with no flux of B through the edge, φ = 0 on it, a perfectly matched
layer, and twice the margin.

| Date | Who | Release / digest | Source run, iteration | Variant | Largest change (ppm) | Mean change (ppm) | Result |
|---|---|---|---|---|---|---|---|
| | | | | no flux of B through the edge | | | |
| | | | | φ = 0 on the edge | | | |
| | | | | perfectly matched layer | | | |
| | | | | twice the air margin | | | |

## 5. Benchmarks: cheapest cost per iteration

Over threads per seed, seeds per machine, preconditioner (BDDC, multigrid, algebraic multigrid
through PETSc) and machine size. Record the chosen defaults at the end.

| Date | Who | Release / digest | Machine size | Region | Spot price ($/h) | Threads per seed | Seeds per machine | Preconditioner | Seconds per iteration | Dollars per iteration | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | |

Chosen defaults after benchmarking: machine size ____, threads per seed ____, seeds per machine
____, preconditioner ____ (date ____).

## 6. The first full single-seed run at 318.48 mT

| Date | Who | Release / digest | Batch / run | Seed number | Iterations | Final J ($/m³) | V (m³) | Cost ($) | Hours | Dollars | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | |
