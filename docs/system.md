# Mass Reach Imaging magnet optimiser: system document

This document describes the whole system that the three repositories build together. It is the same in all three repositories, at `docs/system.md`. The optimiser algorithm itself is specified in `docs/spec.md` (the "spec"); this document covers the software around it. If the two disagree, stop and ask David.

## 1. What we are building

Mass Reach Imaging is designing a low-cost MRI scanner whose magnet is made of ferrite permanent magnets and iron. The optimiser searches for the cheapest iron-and-ferrite magnet per cubic metre of homogeneous field volume. It starts from random designs (seeds) and improves each one cell by cell using finite-element solves and adjoint sensitivities (spec, step 3).

The system lets David, and later other approved people, create batches of optimisation runs on a website, watch every run live as it computes, stop them, continue any run from any saved iteration, and inspect and compare the results. All results are public. The code is open source under the MIT licence.

## 2. Ground rules for Claude Code

These apply in every repository and every session.

1. **No local or real simulation runs.** Real runs only happen on Azure cloud machines started by the system. Tests use tiny problems that finish in seconds or minutes in CI.
2. **You never hold cloud admin credentials.** You never receive Azure or Hetzner admin credentials, Coolify access, or database write access. Anything that creates accounts, keys or paid resources is done by David, following scripts and guides that you write. When a step needs one of those, write the script or guide, then stop and tell David exactly what to run.
3. **Your own access, once the system is live:** a runner account on the website with an API key and a spending allowance that only David can raise, read-only access to the Postgres database through an SSH tunnel, and read access to stored files through the public API. You cannot raise your own allowance, and you must not try to work around any limit.
4. **No secrets in git.** Configuration comes from environment variables. Commit `.env.example` files with placeholder values only. Never print a secret in logs, test output or messages.
5. **All storage access goes through mri-opt-api.** Cloud machines and browsers never talk to object storage directly and never hold storage keys. The buckets are private.
6. **Ask, don't invent.** If the spec or this document is ambiguous, contradictory, or can't be implemented as written, write the issue and two or three options in `docs/questions.md`, carry on with the parts that don't depend on it, and raise it in your report. When David answers, record the answer there. Never silently change behaviour that the spec describes. Implementation details that the spec and this document leave open (library choices within the stack below, file layout inside a module, internal function names) are yours to decide; record the notable ones in `docs/decisions.md`.
7. **Keep it simple.** Add a component, service or dependency only when it's needed. There is deliberately no Redis, cache, CDN, message broker or observability stack.
8. **Settings, not constants.** Only the items in section 13.1 are fixed in code. Every other number is a setting with a default, stored with each batch or as an admin setting, and shown on the website.
9. **Milestones.** Work one milestone at a time, on a branch named `milestone/<id>-<short-name>`. Finish with tests passing locally and in CI, open a pull request, and stop. Your report lists what was built, how it was tested, anything skipped or stubbed, open questions, and anything David has to do. David merges. Don't start the next milestone until asked.
10. **Spelling and units.** British spelling in user-facing text ("optimiser", "metre"). Store every physical quantity in SI units, with the unit in the field name (`dx_sim_m`, `b0_t`, `steel_price_usd_per_kg`). The website converts to display units (mm, cm, mT, ppm).
11. **Explain like the spec does.** Code comments and docs explain physics in plain words and name what each flux is a flux of (B, H or M). When a variable is a size, say whether it is a simulation cell (`dx_sim`) or an imaging voxel (`dx_imaging`).

## 3. Repositories and where they run

GitHub organisation: `massreachimaging`. All repositories public, MIT licence.

| Repository | What it is | Language and main libraries | Runs on |
|---|---|---|---|
| `mri-opt-sim` | The simulator: meshing, forward and adjoint solves, seeds, the optimiser loop, saving state, and the agent that talks to the API from a cloud machine. Owns the data schemas. | Python 3.12, NGSolve (with Netgen), NumPy, SciPy, zstandard | Azure spot machines, in a container image published to GitHub Container Registry (`ghcr.io/massreachimaging/mri-opt-sim`) |
| `mri-opt-api` | The server: public read API, accounts, batch and run control, the protocol cloud machines use, live updates, and file storage. Also a worker process, from the same code and image, that starts and stops cloud machines, meters spending and runs analysis jobs. | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, Pydantic 2, boto3, Azure SDK for Python | Hetzner Cloud server (Germany), deployed with Coolify |
| `mri-opt-web` | The website. | TypeScript, React, Vite, React Router, TanStack Query, uPlot (charts), three.js (3D), d3-force (design map), Tailwind CSS, openapi-typescript | Same Hetzner server, as a static site |

Supporting services:

- **Postgres 17**, a Coolify database resource on the same server. Holds everything except large files. Nightly backups by Coolify to the `mri-opt-backups` bucket.
- **Hetzner Object Storage**, S3-compatible, two private buckets: `mri-opt-results` (snapshots, viewer files, exports, analysis outputs) and `mri-opt-backups`. Only the API and worker hold the keys.
- **Azure**: one resource group, `mri-opt`, holding a virtual network with a subnet whose network security group blocks all inbound traffic, an Azure Compute Gallery with the machine image, and the spot machines while they run. The worker uses a service principal with Contributor rights on that resource group only. An Azure budget email alert to hello@massreachimaging.com is a backstop.
- **Uptime Kuma** (Coolify one-click service) watches `/api/health` and the website.
- **Email** for verification and password resets: SMTP, sent as `noreply@massreachimaging.com`. Zoho Mail hosts the domain's mail; whether David's Zoho plan allows SMTP for the custom domain must be checked in the setup guide, with a fallback to another SMTP provider. SMTP settings are environment variables.
- **Domain**: `optimiser.massreachimaging.com`, one A record at NameSilo pointing to the Hetzner server. The website is served at `/` and the API at `/api` on the same host, so cookies are first-party and no CORS is needed. Server-Sent Events must not be buffered or compressed by the proxy.

## 4. Coordinates, cells and files

- **Axes.** z is vertical, along the main field, between the pole faces. x is across the patient (width). y is along the patient (length). The three mirror planes are x = 0, y = 0 and z = 0, all through the centre of the void. Only the octant x ≥ 0, y ≥ 0, z ≥ 0 is simulated.
- **Cell indices.** Design cells are indexed (i, j, k) ≥ 0 counting outward from the mirror planes, so the cell with index 0 on each axis touches its mirror plane. The box only grows on its outer faces, so a cell's index never changes when the box grows. Indices are stored as unsigned 16-bit integers.
- **Materials.** 0 = air, 1 = iron, 2 = ferrite. Ferrite cells also have a unit magnetisation direction (three 32-bit floats). Void cells are always air and are not design cells.
- **Box settings** are given for the full machine (for example a seeded region of 105 × 95 × 200 cm as width × height × length, meaning x × z × y). The octant is half of each.
- **Delta** (one per iteration): the list of cells whose material or direction changed from the previous iteration, as (i, j, k, material, direction) records in a little-endian binary layout defined in the schema, compressed with zstd. Deltas are small and are stored in Postgres with the iteration row.
- **Snapshot**: the full state at one iteration, as a zstd-compressed NumPy `.npz`: the material array, the direction array, |B| at every sample point in the void (32-bit floats), and a JSON state block (iteration number, stage, f, J, V, C, generator state, box size in cells, switch-point iteration, settings hash, hashes). Snapshots are written at iteration 0, every N iterations (setting, default 25), at every box growth, and at the end of a run. They are stored in object storage, with their SHA-256 recorded in Postgres.
- **Rebuilding iteration k**: load the latest snapshot at or before k and apply the deltas up to k. For a branched run (section 6) the chain follows the parent run up to the branch point.

## 5. The schema contract

`mri-opt-sim` owns the data formats, as JSON Schema (draft 2020-12) files in `schema/`:

| File | Describes |
|---|---|
| `run-config.schema.json` | Every per-batch setting, with type, unit, default, limits, description, and `x-ui` hints (group, label, display unit, order, help text). The website builds the batch form from this file, so a new setting added in the simulator appears on the website without web changes. |
| `iteration.schema.json` | The iteration record a machine sends: number, kind (`seed`, `step`, `growth`), accepted or not and why, stage, f, J, V, C, predicted and actual ΔJ, gain ratio r, the four hashes, the generator state, and the metadata listed in spec 3.6. |
| `snapshot.schema.json` | The JSON state block inside a snapshot and the array names, shapes and types. |
| `resolve.schema.json` | Options and results for re-solve jobs (section 7). |
| `machine-protocol.schema.json` | Every message between a cloud machine and the API (section 8). |

Each schema file carries a `schema_version` (semantic versioning). The simulator's release tags (`v0.1.0` and so on) fix a set of schema files. `mri-opt-api` pins one simulator release in `sim-version.txt`; `scripts/sync-schema.sh` copies that release's schema files into the API and regenerates its Pydantic models; CI fails if the copy is stale. The API serves `run-config.schema.json` at `/api/schema/run-config` for the website's form, and commits its own `openapi.json`. `mri-opt-web` generates its TypeScript types from that `openapi.json` at a pinned API release; CI fails if they are stale.

A cloud machine reports its simulator version and schema version when it starts. The API refuses a machine whose schema major version differs from its own.

## 6. Batches, runs and iterations

- **Batch**: created by a runner on the website or through the API. It has a kind (`optimise` or `resolve`), a name, a settings document validated against `run-config.schema.json` (or `resolve.schema.json`), the settings' SHA-256 hash, the simulator image digest, an owner, and a budget in dollars. An optimise batch creates one run per seed, numbered from the first seed number (default: the next unused number; seed numbers are global and never reused).
- **Run**: one seed's optimisation, or one re-solve. Status is one of `queued`, `starting`, `running`, `stopping`, `stopped`, `finished`, `error`. A finished run has an end reason: `local_optimum`, `never_reached_band`, `iteration_limit` or `safety_limit` (the last is also flagged as an error). A stopped run has a stop reason: `user`, `batch_budget`, `allowance`, `monthly_cap`, `eviction_limit`.
- **Iteration**: one trial (spec 3.6), numbered from 0 (the scored seed). Every iteration is stored, accepted or not, with its delta, record and hashes.
- **Segment**: one stretch of a run on one machine. A run that is evicted and continued has several segments.
- **Go and stop.** There is no pause. Stopping a run ends it at the last iteration the API has received; nothing else needs saving because every iteration is already stored.
- **Continue.** Any stored iteration of any run can be continued. Continuing from a run's last iteration resumes the same run in a new segment. Continuing from an earlier iteration creates a new run in the same batch that branches from it (it records the parent run and parent iteration, and its own iterations are numbered on from there); the original run is never changed. A continued run restores the stored f, stage, generator state and box exactly, solves the design again, and carries on.
- **Budget stops** look exactly like user stops, with a different reason. After money is added, the runs are continued the normal way. The website offers "continue all runs stopped by the budget" for a batch.

## 7. Re-solve jobs

A re-solve takes one stored design (run, iteration) and solves it under a list of variants, without optimising; the first variant is the reference and every other one is compared with it. A variant can split every cell into n × n × n smaller cells of the same material (n = 2, 4 or 8; spec 3.9), use another outer-edge condition (no flux of B through the edge, φ = 0 on it, a perfectly matched layer), multiply the air margin, or change the preconditioner, element order or thread count (for benchmarks). Splitting lets a design from a coarse run be checked at the default cell size: a 20 mm design split by 4 is solved on 5 mm cells and split by 8 on 2.5 mm cells. Each variant's result is |B| in the void, and the comparison gives the largest and mean change in ppm, the change in V, and solve times. A re-solve is a run in a batch of kind `resolve`, so it is scheduled, metered, stopped and shown like any other run.

## 8. Cloud machines and the machine protocol

**Starting.** The worker's scheduler packs queued runs of the same batch onto machines, up to the batch's seeds-per-machine setting (default 2). It starts each machine as an Azure spot machine (eviction policy: delete) of the batch's size setting, in the cheapest allowed region with the gallery image, a Standard public IP with every inbound port blocked (new Azure subnets no longer get outbound internet by default), and the cheapest OS disk that works (ephemeral if the size supports it), all deleted with the machine. Cloud-init receives only the API URL, the machine ID and a one-time machine token. There is no SSH access; logs come back through the API.

**The agent.** The container runs `mriopt-sim agent`. It pins each seed's process to its own cores (default 8 threads per seed) and talks to the API at `/api/machine/v1/`, authenticated by its machine token, which only works for that machine's runs and expires when the machine is deleted:

| Call | Purpose |
|---|---|
| `POST /hello` | Report simulator version, schema version, image digest, CPU model, instruction set, core count. Receive assignments: for each slot, the run, its settings, and where to start (fresh seed, or continue from run R iteration k). |
| `GET /runs/{id}/state?at=k` | The snapshot and deltas needed to rebuild iteration k, streamed from storage by the API. |
| `POST /runs/{id}/iterations` | One iteration record plus its delta. Idempotent on (run, iteration): the same content again returns success; different content returns 409. |
| `PUT /runs/{id}/snapshots/{k}` | Upload a snapshot, with its SHA-256 in a header. The API streams it to storage and checks the hash. |
| `POST /heartbeat` | Every 30 s (admin setting). Reports each run's latest iteration and the agent's last log lines. The reply tells each run to go or stop. |
| `POST /runs/{id}/finish` | Final status and end reason. |
| `POST /runs/{id}/error` | Error message and traceback. |
| `POST /eviction` | Sent when Azure's Scheduled Events service gives notice that the machine is being taken back. |
| `POST /resolves/{id}/result` | The result of a re-solve. |

**Spool.** Every outgoing message is written to the machine's local disk first and sent by a background uploader in order, retrying with backoff until the API confirms. The optimiser never waits for the network. On eviction notice the agent spends its 30 seconds flushing the spool.

**Stop.** On a stop command the agent kills that run's process at once (any half-finished trial is simply lost), flushes its spool, and reports. When a machine has no runs left, the worker deletes it.

**Evictions and silence.** A machine that hasn't reported for 3 minutes (admin setting) is treated as taken back: the worker deletes it in Azure in case it still exists, ends the segment, and, if automatic continuing is on (default) and the run has fewer than 5 automatic restarts (admin setting), queues the run to continue from the last iteration the API received.

**Sweeper.** Every hour the worker lists every machine in the resource group and deletes any that doesn't belong to a live segment.

## 9. Money

- **Metering.** When a machine is started, the worker reads that size's spot price in that region from the Azure Retail Prices API (public, no key) and adds the margin (admin setting, default 10%). Cost accrues from the moment the machine is requested until Azure confirms deletion, split equally between the runs on the machine, and is written to a spend ledger at each heartbeat. Each ledger row records machine, run, batch, user, start and end time, seconds, price per hour and dollars.
- **Three limits**, all checked at every heartbeat and before starting a machine:
  1. the batch budget (set by its owner when creating the batch; the owner can raise it later);
  2. the owner's allowance: total spending allowed for that user, set and topped up only by an admin, never resetting on its own;
  3. the monthly cap on all spending in the current calendar month (UTC), set by an admin.
- When a limit is reached, the affected runs stop with the matching reason and their machines are deleted. Overshoot is at most one heartbeat interval plus deletion time of machine cost.
- **Checking the estimates.** David will hand Claude Code Azure cost exports. The ledger must make it easy to compare estimated with actual cost by machine, day and region; keep the Azure machine name and resource IDs in the ledger for that.

## 10. Accounts and security

- **Roles:** `viewer` (default for new accounts; can view, which anonymous visitors can also do), `runner` (can create batches and control their own batches' runs, within their allowance), `admin` (everything, including other people's runs).
- **Sign-up:** public, with email verification. Rate limited by IP and email. Disabled entirely if the admin setting "sign-up open" is off.
- **Passwords:** Argon2id. **Authenticator codes** (time-based one-time passwords) are required for runners and admins; a viewer must enrol before being promoted. TOTP secrets are encrypted at rest. Password reset by email.
- **Sessions:** server-side session table, an HttpOnly, Secure, SameSite=Lax cookie, rotated at login. State-changing requests made with the cookie must carry a custom header (CSRF guard).
- **API keys:** runners can create named keys (shown once, stored as SHA-256 hashes, revocable). A key acts as its user but **can never perform an admin action, even if the user is an admin**. This is how Claude Code operates the system.
- **Admin actions** (roles, allowances, global settings, other users' runs, sign-up switch) require a browser session with an authenticator code entered within the last 10 minutes. Every admin action and every money-related action writes an audit-log row with the before and after values.
- **Fixed security constants** (in code, not settings): rate limits, session lifetime (14 days), admin re-authentication window (10 minutes), API key format.
- **Machine tokens:** random, per machine, stored hashed, valid only for that machine's assigned runs and only while it exists.
- **Logs from machines** are visible to runners and admins only; everything else is public.

## 11. Live updates

When the API stores an iteration, a status change or a new file, it sends a Postgres `NOTIFY` with a small payload. Each API process holds one `LISTEN` connection and fans events out to browsers over Server-Sent Events: `/api/events` (everything, summarised), `/api/batches/{id}/events` and `/api/runs/{id}/events`. Events carry IDs so a reconnecting browser can catch up with `Last-Event-ID`. Charts update on every iteration. The 3D viewer updates whenever new viewer files exist (section 12).

## 12. The worker

One worker process (same image as the API, different command). A Postgres advisory lock guarantees only one scheduler runs. It does three things:

1. **Scheduler** (every few seconds): starts machines for queued runs, processes silence and evictions, enforces the money limits, and runs the hourly sweeper.
2. **Job queue** in Postgres (`SELECT … FOR UPDATE SKIP LOCKED`), for:
   - viewer files: from each snapshot, and for a live run at most once a minute from its latest accepted iteration, the iron and ferrite surfaces of the octant as compact binary meshes (the browser mirrors them into the full machine), ferrite directions, the homogeneous region's surface, and three mid-plane slices of |B| in the void;
   - exports: VTK files of a design and its void field for ParaView, on request;
   - batch analysis, on request or when a batch's runs have all ended: the comparisons and fits in spec 3.7 and 3.8 (earth mover's distances, with the placeholder in note A3 until David decides; switch-point comparisons; the J against ln ℓ fit with resampling and the Mann–Whitney test; the lowest-cost edge of cost against V), seeded from the batch ID so it repeats.
3. Heavy analysis never runs on the cloud machines; they only optimise and re-solve.

## 13. Settings

### 13.1 Fixed in code

Physical constants and the method's definition only: μ₀ = 4π × 10⁻⁷ H/m; γ̄ = 42.577 MHz/T (only for reporting frequencies); octet symmetry; the mirror-plane conditions; the asymptotic outer-edge condition ∂φ/∂r = −2φ/r for optimisation (re-solves may choose others); cells are 100% one material; |B| sampled at every cell centre in the void; face-to-face (6-neighbour) connectivity; the score J; the ranking formula ΔJ; the iron correction 3 / (μ_r + 2); one demagnetisation correction step per solve with full B_r at every iteration; go/stop and continue-from-any-iteration; the security constants in section 10.

### 13.2 Per batch (in `run-config.schema.json`, with these defaults)

- Field: B₀ 318.48 mT; homogeneity band ±500 ppm.
- Geometry: seeded region 105 × 95 × 200 cm (width × height × length); void 65 × 55 cm (width × height); air buffer 10%; growth step 1% of the box length in that direction, at least one cell; safety limit 6 m on any side; air margin one box-width beyond each face.
- Grid and seeds: Δx_sim 5 mm; seed-noise grid spacing equal to Δx_sim (1.25 mm for the study in spec 3.9); blur-length range ℓ from Δx_sim to the starting box's diagonal; number of seeds 1; first seed number, the next unused.
- Optimiser: trust-region thresholds 0.25 and 0.75; step-size factor 2; starting f 1; iteration limit none.
- Materials: steel B–H curve AISI 1010 (a measured curve can be uploaded as a table); ferrite B_r 400 mT, H_cb 275 kA/m, H_cj 290 kA/m; H_lim = H_cj; a failed cell keeps 0% of its remanence.
- Costs: steel $1.20/kg at 7,870 kg/m³; ferrite $4/kg at 4,900 kg/m³; C_elec $8,000 as an itemised list (spec step 1).
- Solver: Newton and linear-solver relative tolerances 10⁻⁸; at most 20 Newton steps; preconditioner BDDC; element order 1.
- Compute: machine size Standard_F16als_v7; region, the cheapest of the allowed regions; 8 threads per seed; 2 seeds per machine.
- Saving and metadata: snapshot every 25 iterations; depth-curve depths 1, 5, 10, 20 mm; cube size for the fully homogeneous count 1 cm.
- Budget: dollars, no default, must be entered.

### 13.3 Admin settings (stored in Postgres, edited on the admin page)

Monthly cap on all spending (no default; nothing runs until it is set); each runner's allowance (no default); spot-price margin +10%; allowed Azure regions (default: the regions the gallery image is replicated to); simulator image for new batches; continue automatically after eviction (on); at most 5 automatic restarts per run; heartbeat interval 30 s; silence timeout 3 minutes; sign-up open (yes); new accounts are viewers (yes); cell-size study field-change limit 50 ppm.

## 14. Data model (Postgres)

A starting point; refine it in the API repository and keep `docs/decisions.md` up to date.

- `users`: email, password hash, role, email verified at, TOTP secret (encrypted) and enrolled at, disabled, created at.
- `allowance_grants`: user, dollars (positive or negative), granted by, note, at. A user's allowance is the sum.
- `sessions`, `api_keys` (user, name, hash, created, last used, revoked), `email_tokens` (verification and reset), `rate_limits`.
- `settings_global`: key, JSON value, updated by, updated at. `audit_log`: who, what, target, before, after, at.
- `batches`: kind, name, owner, settings JSON, settings hash, schema version, simulator image digest, budget dollars, created at.
- `runs`: batch, seed number, blur length ℓ, kind, parent run and parent iteration (branches), source run and iteration (re-solves), status, end or stop reason, automatic restart count, created at.
- `segments`: run, machine, start iteration, started at, ended at, end reason.
- `machines`: Azure name and resource IDs, size, region, price per hour, margin, token hash, status, requested at, ready at, last heartbeat at, deleted at.
- `iterations`: run, number (primary key together), kind, accepted, reject reason, stage, f, J, V, C, predicted and actual ΔJ, r, the four hashes, generator state, metadata JSON, delta (bytea), created at.
- `files`: object key, run, iteration, kind (`snapshot`, `viewer`, `slice`, `export`, `analysis`, `resolve_field`), SHA-256, size, created at. Objects are immutable once written.
- `jobs`: kind, payload, status, attempts, run after, locked by, locked at, error.
- `spend_ledger`: as in section 9.
- `machine_logs`: machine, run, at, lines.
- `analyses`: batch, kind, result JSON, created at.

## 15. Testing

- **Simulator:** unit tests; analytic field checks (a uniformly magnetised cube with recoil permeability 1 against its closed-form field; a linear iron sphere in a uniform field, where the field inside is 3 / (μ_r + 2) of the outside H; one octant against a full model with no symmetry assumed; the asymptotic edge against a dipole's far field); an adjoint gradient check against finite differences; repeatability (the same seed twice on one thread gives identical hashes at every iteration); continuing from iteration k (stop at k, rebuild from storage, continue, and match the uninterrupted run's hashes, on one thread); growth keeps every cell's index and material; a machine-agent test against a fake API, including dropped connections, a stop and an eviction notice.
- **API:** pytest against a real Postgres (a CI service container) and an S3-compatible store (MinIO in CI). An end-to-end test in CI uses a fake compute provider that runs the simulator's container locally on a tiny problem, so the whole loop (create batch, start machine, iterations, live events, stop, continue, budget stop, eviction, snapshot rebuild) is exercised without Azure.
- **Web:** type checks, unit tests with Vitest, and Playwright tests against the API running in Docker Compose with seeded data.

## 16. Checks before real spending

Nothing in the software enforces these. David or Claude Code works through them with the website or the API and records the results in `mri-opt-sim/docs/checks.md`:

1. All tests in section 15 pass in GitHub Actions.
2. A coarse smoke run on one machine (Δx_sim 20 mm, a few dollars of budget) runs end to end: live iterations on the website, stop and continue, a simulated eviction (`az vm simulate-eviction`, run by David), a budget stop, money added, and continue.
3. The solver-accuracy check (spec 3.9): re-solve converged designs with cells split; |B| in the void changes by under 50 ppm. Before any 5 mm run exists, use a design from the coarse run split down to 5 mm and 2.5 mm cells, and repeat the check on the first real 5 mm design.
4. The air-margin check: re-solve a converged design with no flux of B through the edge, φ = 0 on it, a perfectly matched layer, and twice the margin; |B| in the void changes by under 50 ppm.
5. Benchmarks find the cheapest cost per iteration over threads per seed, seeds per machine, preconditioner (BDDC, multigrid, algebraic multigrid through PETSc) and machine size.
6. Then the first full single-seed run at 318.48 mT.

## 17. Conventions

- Python: `uv` with a committed lock file; `ruff` for linting and formatting; `mypy` on all source; `pytest`. Type hints everywhere. NumPy arrays with explicit dtypes.
- TypeScript: strict mode; ESLint; Prettier.
- Every repository has `README.md` (what it is, how to develop, how to test, how it's deployed), `CLAUDE.md` (pointers to these documents and the working rules), `LICENSE` (MIT), `docs/system.md` (this file), `docs/decisions.md`, `docs/questions.md`, and a CI workflow that runs on every push and pull request.
- Containers: pinned base images and pinned dependency versions; the image digest is what gets recorded, not the tag.
- Logs are structured JSON lines.
- Commit messages say what changed and why.
