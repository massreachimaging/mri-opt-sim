# Open questions

Questions for David that the spec and the system document leave open or answer in two ways
(system document, section 2, rule 6). Each question has the options considered and, until David
answers, the provisional choice the code makes. When David answers, record the answer under the
question and update the code and `docs/decisions.md`.

Status key: **open** (waiting for David), **answered**.

---

## Q1 · Is the batch budget part of the settings document and its hash? — open (S1)

**Where it comes up.** System section 13.2 lists "Budget: dollars, no default, must be entered"
among the per-batch settings "in `run-config.schema.json`", and build-plan S1 asks for every
13.2 setting in that schema. But system section 6 describes a batch as having "a settings document
validated against `run-config.schema.json` …, the settings' SHA-256 hash, … and a budget in
dollars", that is, the budget beside the settings, and section 9 says the owner can raise the
budget later. If the budget were inside the hashed settings document, raising it would change the
settings hash of a batch whose runs already exist, and two batches that differ only in budget
would look like different settings.

**Options.**

1. Keep `budget_usd` in `run-config.schema.json` (so the website's form, built from the schema,
   shows it and it is required there) but leave it out of the settings hash. The API stores the
   budget in its own column and may change it.
2. Take `budget_usd` out of `run-config.schema.json` altogether; the API and website add it as a
   separate batch field, and the schema's defaults alone form a valid settings document.
3. Keep it in the document and in the hash, and have the API make a raised budget a new batch (or
   accept that the hash changes).

**Provisional choice.** Option 1: `budget_usd` is in the schema, required, and
`mriopt_sim.config.settings_hash` leaves it out (`HASH_EXCLUDED_FIELDS`). The same applies to
`budget_usd` in the re-solve options. Changing to option 2 is a small change to the schema and the
loader; option 3 would need no code change in the simulator but would move the problem to the API.

**Answer.** _pending_

## Q2 · What seeds the batch analysis: the batch ID or the seed numbers? — open (S1)

**Where it comes up.** Spec 3.1 (paragraph 7) says all randomness, including "the resampling in
3.8 and the starting layout of the map in 3.8", comes from generators "seeded from the run's seed
number". System section 12 says the batch analysis is "seeded from the batch ID so it repeats".
The resampling and the map are per batch, not per run, so a run's seed number does not pick out
one generator for them.

**Options.**

1. Seed the batch analysis from the batch ID (system section 12), and read the spec's sentence as
   covering the simulator's own randomness only (seed noise, directions, tie-breaks).
2. Seed it from the batch's first seed number (the smallest seed number in the batch), which ties
   the analysis to the spec's wording.
3. Seed it from a hash of the sorted seed numbers in the batch, so adding runs to a batch changes
   the analysis seed deliberately.

**Provisional choice.** Nothing in the simulator depends on this; the simulator's six streams
(`mriopt_sim.rng`) are all seeded from the run's seed number as the spec says. The API repository
needs the answer before it builds the analysis jobs; option 1 is the suggested one.

**Answer.** _pending_

## Q3 · Do seed numbers start at 0 or 1? — open (S1)

**Where it comes up.** System section 6: seed numbers are global, never reused, and default to the
next unused number. Spec 3.1 (paragraph 9) speaks of "seeds 1 to k". Nothing says what the very
first seed number is.

**Options.** (1) Start at 1, matching the spec's wording and what people expect to read on the
website. (2) Start at 0, matching iteration numbering.

**Provisional choice.** The schema allows `first_seed_number` ≥ 0 so either works; the API
chooses the first unused number. Suggested: start at 1.

**Answer.** _pending_

## Q4 · "10% of the box's length": the seeded region's length, or the box including the buffer? — open (S1)

**Where it comes up.** Spec 3.3 (paragraph 4): "a buffer of air is added on every outer face, 10%
of the box's length in that direction, rounded to whole cells." Read literally the box includes
the buffer being added, which is circular.

**Options.** (1) 10% of the seeded region's length in that direction (so a 2 m seeded length gets
a 20 cm buffer at each end and the box is 2.4 m long). (2) 10% of the final box length, solved for
the box (a 2 m seeded length gives a 2.5 m box with 25 cm buffers).

**Provisional choice.** Option 1, which is how the schema's description of `air_buffer_fraction`
reads. The grid code in S2 will follow it unless answered otherwise.

**Answer.** _pending_

## Q5 · How does the step size f shrink when it is odd? — open (S1, needed by S4)

**Where it comes up.** Spec 3.6: f doubles or halves (factor 2 by default) and never drops below
1. f is a count of cell changes, so f = 3 halved is 1.5.

**Options.** (1) Round down (3 → 1): shrinks fast after a poor prediction. (2) Round up (3 → 2).
(3) Keep f as a real number internally and apply ⌈f⌉ changes, so repeated growth and shrinkage
stay exactly reversible.

**Provisional choice.** None yet; the schema stores `step_size_factor` as a number so any of the
three can be implemented in S4. Suggested: option 3.

**Answer.** _pending_
