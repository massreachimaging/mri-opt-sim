# Magnet optimiser specification

The Mass Reach Imaging design optimiser written out in full sentences, as of 28 November 2026 (fifth revision). The first version simulates one whole-body scanner at 318.48 mT, starting with a single run and adding runs in batches. [LATER, NOT IN V1: A 159.24 mT scanner follows later.] Every number that isn't a physical constant or a fixed method choice is a setting chosen on the website when a batch of runs is created; the numbers given here are the defaults, and the [settings section](#settings) lists which is which. Text marked [LATER, NOT IN V1: …] is out of scope for the first version: do not build it, but do not design anything that would block it. Notes such as D10 and A3 are listed at the end, under "Where I disagree" and "Ambiguous or undecided". New in this revision: the NGSolve solver and what that means for repeatability (3.1), the box growing without restarting the run (3.6), going, stopping and continuing from any iteration (3.6), and three new sections at the end on [how the software runs](#software), its settings, and the checks before real money is spent.

### How the five steps fit together

Step 1 prices everything except the magnet. Step 2 turns the business requirements into the shape and size of the simulation. Step 3 finds the cheapest iron-and-ferrite magnet per cubic metre of homogeneous volume at each field target. [LATER, NOT IN V1: Step 4 values diagnosing each disease, and step 5 uses that value to choose a field strength. Both are for internal use, when Mass Reach Imaging acts as the insurer or scan-service provider. For selling scanners, the plan is to offer a few field strengths (for example 159 mT and 318 mT) and let vets and hospitals choose.] Only step 3 needs finite-element solves.

## Step 1: electronics and fixed costs

1.  Step 1 produces a function C_elec(B₀) that takes the field target B₀ and returns the cost of the electronics needed to image at that field. The parts whose cost depends on field are the ones that work at the resonance frequency, which is 42.577 MHz per tesla × B₀: the transmit amplifier, the transmit/receive switch and the receive preamplifier. The radio-frequency transmit and receive coils are sized by the scanning void from step 2, so their cost is fixed for a given scanner. The console, the gradient amplifiers, the computer and the software are treated as costs that don't depend on field below about 1.44 T, the limit set by the console's sampling rate.

2.  Step 1 also totals every other fixed cost that is the same for every magnet design: the radio-frequency shielded enclosure, the insulated outdoor enclosure and its air-conditioning, the patient bed and immobilisation, and the passive shim tray with its neodymium pieces. These are added to C_elec(B₀), so that C_elec(B₀) stands for all costs other than the iron and ferrite.

3.  The gradient coils would grow slightly with a larger homogeneous volume, but that cost is small and is ignored. [LATER, NOT IN V1: Each component later gets its own cost curve, fitted from vendor quotes or measured build costs, against its key performance value, such as amplifier power.] For the first version, each cost is a frugal estimate, assuming as much as possible is built in-house from open-source designs. C_elec(B₀) has one entry, for 318.48 mT (13.56 MHz):

    - console (open-source MaRCoS on a Red Pitaya board, with its interface boards): \$600
    - radio-frequency power amplifier, 13.56 MHz, about 1 kW pulsed, home-built from a published Class E design: \$400
    - transmit/receive switch and receive preamplifier, home-built: \$100
    - transmit and receive coils (copper, capacitors, tuning parts): \$150
    - three gradient amplifiers from open-source designs, with power supplies: \$1,000
    - flat gradient coils, three axes on both pole faces (copper wire on cut sheet): \$400
    - reconstruction computer, second-hand: \$500
    - passive shim tray with its neodymium and iron pieces: \$700
    - radio-frequency shielded room: a used 40 ft high-cube shipping container plus floor sheet, door gaskets, filters and vents: \$3,000
    - insulation and a small air-conditioner: \$900
    - patient table: aluminium extrusions and a mattress: \$250

    The total, C_elec(318.48 mT) = \$8,000, is a placeholder to be replaced by real build costs.

## Step 2: the business requirements set the simulation's shape and size

1.  Who the scanner is for sets the shape and size of the simulation. For the first version that is a whole-body adult scanner. [LATER, NOT IN V1: Later versions repeat everything for cats, dogs, horses and human limbs, and each patient type gets its own page of graphs, never compared on the same page.]

2.  The simulation has a central void: the scanning volume that the patient passes through, including the bed, the coils and their clearance. It is a rectangular tunnel 55 cm tall, the gap between the pole faces, and 65 cm wide, running the full length of the box along the patient and open at both ends. The 55 cm height leaves a 40 cm patient clearance, matching the Chinese open permanent-magnet scanners, after about 7.5 cm of shim tray, gradient coil and radio-frequency coil on each pole face. The 65 cm width fits the shoulders of about 95% of US men and nearly all East Asian adults, with arms crossed over the body. Every cell in the void is forced to be air. The same void is where homogeneous volume is counted, so the region where material is forbidden and the region where the field is measured are one and the same.

3.  There is no business-set maximum on the magnet's size. The optimiser minimises cost, and material far from the void is expensive for little field, so the magnet's size limits itself. The simulation box grows only when material reaches its border, and the run carries on from where it was (3.6). A safety limit, 6 m on any side by default, exists only to catch runaway bugs; a run that hits it is flagged as an error, not as a design.

4.  The design uses the octet layout: the magnet is mirror-symmetric across three perpendicular planes through the centre of the void (front–back, left–right and top–bottom). Those planes cut the box into eight identical octants, so only one octant is simulated, which needs one eighth of the cells and solves roughly eight times faster. Every material choice in the simulated octant is copied to its seven mirror images automatically. Magnetisation directions are mirrored too: across the x = 0 plane the x component flips, across the y = 0 plane the y component flips, and across the z = 0 plane (between the top and bottom halves, with the main field along z) both the x and y components flip, so the top and bottom halves both push field the same way through the void. The cost of this choice is that only mirror-symmetric magnets can be found.

5.  Iron and ferrite may go anywhere outside the void and inside the box. No yoke shape, H-frame or C-frame, is assumed; whatever shape works best emerges from the optimiser.

## Step 3: the magnet optimiser

#### 3.1 What is fixed before any run

1.  The box is divided into cubic simulation cells with an edge length Δx_sim of 5 mm. Each cell is 100% air, 100% iron or 100% ferrite. The 5 mm value is provisional until the study in 3.9. [LATER, NOT IN V1: Later, iron cells may be partly filled by leaving gaps between laminations, and neodymium-iron-boron may be added as a fourth material.] The finite-element mesh is aligned with these cells, so changing a cell's material never needs remeshing; only growing the box does.

2.  Every solve uses NGSolve, an established open-source finite-element library, rather than solver code written for this project, because others will trust a common library more and it is likely to be faster. There are no electric currents in the model, so the field is solved as a magnetic scalar potential φ, with H = −∇φ: the magnetic field H points straight downhill on φ, and the solver finds the φ that makes the flux of B out of every small region zero. The elements are first-order by default. Iron's B–H curve bends, so each solve is a series of Newton steps, each one a straight-line approximation solved by the conjugate-gradient method with a preconditioner, BDDC by default, that speeds up its convergence.

3.  The temperature is uniform and constant. For the first version the ferrite is grade Y30H-1 (also called C8), with typical datasheet values B_r = 400 mT, normal coercivity H_cb = 275 kA/m and intrinsic coercivity H_cj = 290 kA/m. Its recoil permeability follows from those as μ_rec = B_r ÷ (μ₀ H_cb) ≈ 1.16. Until the supplier's intrinsic demagnetisation curves are in hand, the demagnetisation limit is taken as H_lim = H_cj = 290 kA/m, and a cell pushed past it is assumed to lose all of its remanence, a cautious placeholder (see note A10). The steel follows a published B–H curve for AISI 1010 low-carbon steel, with no lamination model. [LATER, NOT IN V1: Later versions use the measured B–H curve of the steel you buy, model the laminations as anisotropic, model uneven temperature and model eddy currents from the gradient coils.]

4.  Iron and ferrite are priced per unit volume. The first version uses estimates: steel at about \$1.20/kg × 7,870 kg/m³ ≈ \$9,500 per cubic metre, and Y30H-1 ferrite at about \$4/kg × 4,900 kg/m³ ≈ \$20,000 per cubic metre (see note A25). Cutting, assembly, shimming labour and other labour costs are excluded.

5.  The optimiser's own constants are settings: the trust-region thresholds, 0.25 and 0.75 by default, and the factor by which the step size grows or shrinks when they are crossed, 2 by default, [LATER, NOT IN V1: and, later, the Good–Turing stopping cutoff of 10%]. They are explained where they are used, in 3.6 and 3.7. The solver's settings, meaning its tolerances, iteration limits, preconditioner, element order and boundary conditions, are saved with every run.

6.  On the three mirror planes the boundary conditions are exact, because the octet symmetry makes them true: no flux of B crosses the left–right and front–back planes, and the magnetic potential φ is zero on the mid-plane between the poles, which the field crosses straight through. Beyond the box there is a margin of air with no design cells, by default one box-width beyond each outer face, whose mesh coarsens outward from Δx_sim. The margin moves outward with the box when it grows. A one-off check against other edge conditions confirms the margin is large enough (see [checks before real spending](#checks)). On its outer edge, the field is assumed to fall off as a bar magnet's does far away, imposed as ∂φ/∂r = −2φ/r, where r is the distance from the centre of the void. This asymptotic (Robin) condition is a one-line change to the boundary term, costs nothing extra per solve, and is much more accurate at a given margin than forcing either no flux of B through the edge or φ = 0 there.

7.  Runs repeat to the solver's precision, not bit for bit. All randomness comes from pseudo-random generators seeded from the run's seed number: the seed's noise, the ferrite directions, the tie-breaks in 3.5, the resampling in 3.8 and the starting layout of the map in 3.8. So the same seed number, inputs and code always start from the same design and make the same random choices.

8.  NGSolve splits each solve across threads and lets idle threads take over unfinished work, so the order in which numbers are added can change from one run to the next, and the last few digits of the field can differ. Usually this changes nothing. But when two candidate changes are predicted to improve J by almost exactly the same amount, a last-digit difference can swap their order, and two runs of the same seed then follow different paths. That is the price of using an established solver, and it is accepted.

9.  To keep such differences rare and easy to find, the thread count is fixed for each run, solves stop on tolerance or iteration limits, never on time limits, and anything iterated from an unordered collection is sorted first. Results within a batch are always analysed in seed-number order, never in the order the parallel jobs finish. [LATER, NOT IN V1: The later Good–Turing stopping rule in 3.7 counts seed k only once seeds 1 to k have all finished, so the stopping point doesn't depend on which job finishes first.]

10. The code and all its libraries run in a pinned container image. Every run records the image's digest, the code version, the NGSolve version, the thread count, and the CPU model and instruction set (for example AVX2 or AVX-512), because different instruction sets and library versions round the last digits differently.

11. At the start of each run, the inputs are hashed with SHA-256 (Secure Hash Algorithm, 256-bit). At every iteration, three more SHA-256 hashes are logged with the iteration number: one of the design (every cell's material and every ferrite cell's direction, as exact bytes), one of the solved field after the demagnetisation correction (its exact floating-point bits), together with the list of cells whose B_r was lowered, and one of the pseudo-random generator's state. If two runs of the same seed diverge, the first iteration where any hash differs shows exactly where, and which hash differs shows why: the same design with a different field means the solver's rounding; the same field followed by a different design means the ranking or the tie-break. A run continued from a saved iteration (3.6) is checked the same way against the run it continues.

#### 3.2 The field targets and what "homogeneous" means

1.  The optimiser runs separately for each field target B₀. The first version has one: 318.48 mT, the centre of the 13.56 MHz ISM (industrial, scientific and medical) band. [LATER, NOT IN V1: Later, 159.24 mT, the centre of the 6.78 MHz band, is run the same way, followed by a few more field values either side of each band to show how cost changes with field.] Runs are independent, so they can run in parallel.

2.  B₀ is the field the whole scanning void would ideally have. A sample point in the void is homogeneous if the field strength \|B\| there is within ±500 ppm of B₀, a 1000 ppm full width. That width is the error the passive shims are estimated to correct, down to about 10 ppm, an estimate not yet tested on hardware. A random seed starts with almost none of the void homogeneous, and the optimiser's job is to make as much of it homogeneous as possible, as cheaply as possible.

#### 3.3 Seeds

1.  Each run starts from many random starting designs, called seeds. The seed is the main random part of the optimiser; the only other is breaking exact ties in 3.5. Both use pseudo-random generators seeded from the run's seed number, so they repeat (3.1).

2.  The first version uses one seed method. Each seed draws one blur length ℓ from a log-uniform distribution between Δx_sim and the starting box's longest diagonal, so every factor of two in ℓ is equally likely. [LATER, NOT IN V1: Later, Thompson sampling may concentrate ℓ where the fit in 3.8 says the best blur length lies.] [LATER, NOT IN V1: Other seed methods are added later to test how sensitive the end result is to the way the starting designs are randomised: adding fields blurred at several lengths per seed (multi-scale), painting random spheres ("dead leaves") with one ℓ per seed or one ℓ per sphere, starting from all air, all iron or all ferrite, starting from existing designs such as H-frames and hand-designed H and C yokes, and skewing the material shares at random.]

3.  To build a seed, every cell of the seeded region gets three independent bell-curve random numbers, one each for air, iron and ferrite. The octant's numbers are mirrored into all eight octants first, so the seed is smooth across the mirror planes. Each of the three fields is then blurred: every cell's value becomes a weighted average of its neighbours' values, where a neighbour at distance r has weight exp(−r² / 2ℓ²), so close neighbours count most and those beyond about 2ℓ barely count. Each blurred field is rescaled to a spread of 1, and every cell takes the material whose value is highest. Each material therefore gets about a third of the cells, with no fractions chosen by hand.

4.  By default, the seeded region of the starting box is 105 cm wide × 95 cm tall × 2 m long. The scanning void is set to air, and a buffer of air is added on every outer face, 10% of the box's length in that direction, rounded to whole cells.

5.  Every group of ferrite cells that touch face to face is given one random magnetisation direction, made by normalising three bell-curve random numbers, and mirrored by the rules in step 2. After seeding, each ferrite cell's direction can change independently, in any direction. No restriction is placed on directions; if optimised designs keep needing directions that are hard to magnetise in place, that becomes a reason to work out how to magnetise them.

6.  Seeds need no demagnetisation repair. Ferrite that a seed places where it would demagnetise is handled by every forward solve, as described in 3.4, and the optimiser removes it if it isn't worth its price.

#### 3.4 The score

1.  Every forward solve allows for demagnetisation in one correction step. First, the field is solved with every ferrite cell at its full remanence B_r. Then each ferrite cell is checked: if the part of H opposing its magnetisation, h_e = −H_e · m̂\_e, is greater than H_lim, the cell has been pushed past its knee. Past the knee, real ferrite permanently loses part of its magnetisation. When the reverse H is removed, it recovers only along a new line parallel to its original one but starting lower, so its remanence drops. How far it drops depends on how far h_e exceeds H_lim and how steeply the datasheet curve falls beyond the knee (see note A10). Each failed cell's B_r is lowered to that reduced value, and the field is solved once more, starting from the first solution so that it converges quickly. The second field is the one that is scored. If no cell fails, the second solve is skipped.

2.  The reduction is not carried into the next iteration. Every iteration starts again with all ferrite at full B_r, because only the final design is built, and it is magnetised in place after assembly; what matters is whether that design, freshly magnetised, demagnetises itself. A cell that is still pushed past its knee is simply corrected again.

3.  The correction is not repeated until it settles. Lowering a cell's magnetisation also lowers the reverse field it puts on itself, so one step usually overstates the loss slightly, which only strengthens the optimiser's push to remove failing ferrite. After the second solve, the number of ferrite cells still past their knee, and by how much, is logged with every iteration, to show whether one step is enough.

4.  Because demagnetised ferrite now does less in the simulation, as it would in the built magnet, there is no rule rejecting designs with demagnetised cells. The optimiser stops paying for such cells because they no longer earn their cost.

5.  After every forward solve, \|B\| is sampled at the centre of every simulation cell in the scanning void, so the sample spacing equals Δx_sim. The homogeneous volume V is the volume, in cubic metres for the whole machine, of the largest region of homogeneous points connected face to face. It has to be one connected region because the imaging gradients encode one continuous volume.

6.  If V is zero, the run is in stage one. The score J is δ₁, the smallest gap between B₀ and the field at any sample point, whether that point's field is above or below B₀. Stage one makes no assumption about where in the void the first homogeneous point will appear, and it ignores cost.

7.  Once V is greater than zero, the run is in stage two, and the score is the dollars per cubic metre of homogeneous volume:

        J = (C + C_elec(B₀)) / V

    C is the iron volume times its price per unit volume plus the ferrite volume times its price per unit volume, for the whole machine. A run never goes back to stage one, because any step that would empty the homogeneous volume scores worse and is rejected. The design at the moment the run first enters stage two is saved as its switch-point design, which 3.8 uses to check that stage one isn't steering every seed to the same place.

8.  The ratio needs no hand-set weight between cost and volume. Including C_elec(B₀) matters: a fixed cost spread over more volume lowers the ratio, which steers the optimiser away from tiny magnets that are cheap per cubic metre but useless.

#### 3.5 The inner loop

1.  The step size f, the number of cell changes in one step, starts at 1.

2.  Each pass of the inner loop starts with one adjoint solve, made on the corrected field from 3.4 with the lowered B_r values held fixed: a single extra linear solve that tells the optimiser, for every design cell at once, how a change in that cell would change the field where the score reads it. In stage one, the score reads the field at the closest sample point, so the adjoint source sits there. In stage two, V grows or shrinks only where its edge moves, so the adjoint source sits on the edge surface of the homogeneous region. If the field error at the edge drops by δe, the edge moves outward by δe divided by how steeply the error rises there, so the predicted change in volume is δV = −∮ (δe / \|∇e\|) dS, integrated over the edge surface. Where the error is almost flat across the edge, dividing by \|∇e\| would predict an enormous movement, so each patch of the edge is predicted to move at most one sample spacing (one Δx_sim), the smallest movement the sample grid can resolve (see note A26). The trust region corrects any remaining overconfidence. A listener spread over the whole void was considered and rejected: it measures total error rather than V, is dominated by points that will never be homogeneous, and would need a hand-set weight to trade ppm against dollars.

3.  For every design cell, the optimiser predicts how much J would change if the cell switched to each other state: air, iron, ferrite pointing along the direction the adjoint favours (−P_e / \|P_e\|, where P_e is the sum over the cell of the adjoint field's gradient), or, for a ferrite cell, re-pointed to that direction. The adjoint supplies only the field side of the prediction, the volume change ΔV. These volume predictions use the ON/OFF method, which assumes the field inside a cell stays the same when it flips. That assumption fails badly for iron: a cell that becomes iron magnetises and pushes back against the field inside it, so only about 3 ÷ (μ_r + 2) of the outside H remains inside, where μ_r is the iron's relative permeability. ON/OFF would therefore overstate what new iron does by about (μ_r + 2) ÷ 3, roughly 330 times at μ_r = 1000. To correct this, every predicted effect of a cell turning into iron, from air or from ferrite, is multiplied by 3 ÷ (μ_r + 2). Here μ_r is read from the steel's B–H curve at the field in the cell before the flip, so iron headed for saturation gets a smaller correction. Removing iron needs no correction, because the magnetisation being removed is the one the solve already computed. The factor treats each cube as if it were a sphere and ignores how saturation changes as the iron magnetises, so it is approximate; the trust region catches what is left. [LATER, NOT IN V1: Later, the topological derivative replaces it, which correctly accounts for saturating iron.] The cost side needs no solve: ΔC is the price difference between the two materials times the cell's volume, times eight for the mirror copies. In stage two the two are combined:

        ΔJ = ΔC / V − (C_total / V²) × ΔV,   where C_total = C + C_elec(B₀)

    This is how material price enters the ranking. If ferrite costs three times as much as iron per cubic metre, turning an air cell into ferrite has a ΔC three times larger, so it must buy about three times as much volume as an air-to-iron change to rank equally. A cell is removed when the money it saves per cubic metre lost is more than the machine's current average cost per cubic metre, and added only when it buys volume more cheaply than that average. In stage one, J is the field gap alone, so cost doesn't enter the ranking.

4.  Each cell keeps only its best predicted change. The cells whose best change is predicted to improve J are ranked best first, with exact ties broken by a pseudo-random generator seeded from the run's seed number. If no cell is predicted to improve J, the inner loop ends.

#### 3.6 The step loop (trust region)

1.  The optimiser applies the top f changes, in all eight mirror copies, to make a trial design, and runs one forward solve to score it, with the demagnetisation correction from 3.4.

2.  The trial is rejected if the Newton solve didn't converge, or if its score isn't better than the current score. Every trial, accepted or not, is saved as one iteration and sent to the server as soon as it is scored. Its design is stored as the list of cells it changed from its parent, so that any trial can be rebuilt, together with metadata describing it:

    - the iteration number, the stage, f, the predicted and actual change in J, the gain ratio r, J, V, whether the trial was accepted, and if not, why;
    - the number and fraction of air, iron and ferrite cells, the iron and ferrite volumes for the whole machine, and the material cost C;
    - the number of ferrite cells pushed past their knee, as a count and as a fraction of all ferrite, the largest amount by which h_e exceeded H_lim, the total remanence lost in the correction step, and the number of cells still past their knee after the second solve;
    - the distance from each outer wall of the box to the closest iron cell and to the closest ferrite cell, and how far material reaches into the air buffer;
    - the box size and the number of times it has grown;
    - the smallest, largest and mean \|B\| in the scanning void and its spread in ppm, δ₁ while in stage one, and the number of separate homogeneous regions;
    - the shape of the main homogeneous region, through three measures: its depth curve (each homogeneous point's distance to the nearest point that isn't homogeneous, summarised as how much of V lies at least 1 mm, 5 mm, 10 mm and so on deep), the largest sphere that fits inside it (the deepest point on that curve), and the number of 1 cm cubes (2 × 2 × 2 sample points) that are homogeneous throughout, standing in for imaging voxels until Δx_imaging is chosen. These show whether V is a solid region or mostly thin sheets and fins;
    - the number of separate iron pieces and ferrite groups, and how far ferrite directions stray from ±z;
    - the Newton iterations, the linear-solver iterations and the solve time; and
    - the hashes from 3.1.

    Solve time varies with machine load, so it is recorded for information only and is left out of the hashes.

    Each iteration also saves everything needed to carry on from it: the step size f, the stage, J and V, the generator's state, the box size, whether and when the switch-point design was saved, and the current design. The design is stored as its change from the previous iteration, with a full copy (a snapshot) every 25 iterations by default, whenever the box grows, and at the end of the run, so any iteration can be rebuilt from the nearest earlier snapshot. Each snapshot also stores \|B\| at every sample point in the void, for viewing.

3.  If the trial is accepted, the optimiser computes the gain ratio r: the actual change in J divided by the predicted change. The trial becomes the current design. If it is the first design with homogeneous volume, the run moves to stage two and saves the switch-point design. If r is above 0.75, the prediction was good, so f doubles. If r is below 0.25, the prediction was poor, so f halves (but not below 1). Otherwise f stays the same. The next pass of the inner loop then begins.

4.  If the trial is rejected, f halves and the optimiser retries from the same design. A rejected trial costs only one forward solve. If f is already 1 and the trial still fails, no small change improves the design, and the run has reached a local optimum.

5.  If an accepted design has iron or ferrite in the outermost layer of cells on any outer face, it has grown through the buffer. The box then grows on that face, and only on the faces the material touched, by 1% of the box's length in that direction by default, rounded up to at least one whole cell. The new cells are air, and the air margin moves outward with the face. The mesh is rebuilt, the current design is solved and scored again in the larger box, and the run carries on from there with the same step size. It is never restarted from its seed. The growth is saved as its own iteration, with a snapshot. Cells are numbered outward from the mirror planes, which never move, so every existing cell keeps its number when the box grows. A run whose box reaches the safety limit, 6 m on any side by default, stops and is flagged as an error. A run that ends without leaving stage one is recorded as "never reached the band".

6.  A run has two controls: go and stop. There is no pause. Stopping a run keeps every iteration it has saved. Any saved iteration of any run can be continued. Continuing from a run's last iteration carries the same run on; continuing from an earlier iteration starts a new run that branches from it and leaves the original untouched. A continued run restores the saved f, stage, generator state and box exactly, solves the design again, and goes on as if it had never stopped. A run stopped by a budget limit is continued the same way once more money is added.

#### 3.7 Deciding how many seeds to run

1.  Seeds are run in batches, and you decide by hand whether to continue. Before the first batch, the checks in [checks before real spending](#checks) are worked through by hand. The first batch is a single seed at 318.48 mT. It measures the real compute cost of a run, which replaces the estimates, and lets you check that the design looks physically reasonable. If both look right, a batch of 5 seeds follows, then the analysis in 3.8, then a batch of 10, and so on. After each batch you look at the results and decide whether further searching of the design space seems likely to be worthwhile.

2.  Each optimum is compared with every earlier optimum using earth mover's distance, which measures how far material would have to move to turn one design into the other. It is computed separately for iron and for ferrite, without rescaling the designs to equal amounts (see note A3). The two are then added, each weighted by its material's price per cubic metre, giving one number in dollars × metres: how much material money would have to move, and how far. Because the weights are the prices already in the cost model, this needs no new constant. The iron and ferrite parts are also logged separately, to show which material differs.

3.  Ferrite direction is kept out of that distance and reported as a second number. Computing the distance also works out which ferrite in one design corresponds to which ferrite in the other. For each matched pair, the angle between their magnetisation directions is taken, and these angles are averaged over all matched ferrite, weighted by amount. Each pair of designs therefore has two numbers: how far apart the material sits, in dollars × metres, and how differently the ferrite points, in degrees. The distances are kept as a table and mapped in 3.8, with no threshold.

4.  [LATER, NOT IN V1: Later, an automatic stopping rule replaces the manual decision. After n seeds, the Good–Turing estimate of the chance that the next seed finds an optimum not seen before is P_new = (number of optima found exactly once) ÷ n. When n is at least 10 and P_new is below 10%, the optimiser stops trying seeds for this method and moves on to the next method. Counting optima "found exactly once" needs a rule for when two optima are the same, which isn't yet chosen.]

#### 3.8 After each batch of seeds for one field target

1.  The switch-point designs are compared with earth mover's distance. If they are much closer to each other than the final designs are, stage one is pushing every seed toward the same design, which would defeat the point of random seeds.

2.  Once a batch has enough runs, the final J of every run is fitted against u = ln ℓ with a quadratic, J = a + b·u + c·u². A t-statistic t = c / SE(c), where SE(c) is the standard error of c, above about 2 means there is a real best blur length, at ℓ\* = exp(−b / 2c). Refitting the curve to 1,000 resampled sets of the finished runs gives a 95% interval for ℓ\* and the probability that ℓ\* lies in any chosen range; the resampling reuses existing results and needs no new solves. The fit uses the best 20% of runs at each ℓ, a hand-set fraction. A Mann–Whitney test compares runs inside the range with runs outside it, without assuming a curve shape.

3.  The pairwise earth mover's distances are drawn as a map, for example a force-directed graph in which each design is a node, each pair is joined by a spring whose rest length is their distance, and the nodes settle into equilibrium after a shake, with springs drawn bent where the layout can't give them their full length. Similar designs land close together and different families of designs land far apart. Nodes are coloured by J.

4.  Seeds that end in different local optima give different combinations of cost and homogeneous volume at the same field. Every seed's optimum is plotted as a point of total cost against V. The result for this field target is the lower edge of that cloud, interpolated between its points: the lowest cost found for each homogeneous volume. Each point stores B₀, V, its cost and its design. Across field targets, these lower edges form the lower-bound surface of cost over field and volume; in the first version, with one field target, it is one curve.

5.  [LATER, NOT IN V1: Later, the cost surface around each lowest-cost point is mapped. For each ratio increase of 1%, 5%, 10% and 20%, J is held at that multiple of the optimum while V is first maximised and then minimised, giving a larger-volume and a smaller-volume design on the same cost-per-volume line.]

6.  [LATER, NOT IN V1: Later, the seed methods are compared with a Mann–Whitney test on final J (or a Kruskal–Wallis test for three or more methods), with at least five runs per method, plus earth mover's distance between the methods' optima.]

#### 3.9 Choosing the simulation cell size Δx_sim

1.  The 5 mm value of Δx_sim is tested before the main runs rely on it, in two parts.

2.  Solver accuracy. This needs no optimisation, only re-solves, which are launched from the website as a re-solve job. A few converged 5 mm designs are split into smaller cells of the same material (each 5 mm cell becomes 8 cells of 2.5 mm, or 64 of 1.25 mm, so the design is unchanged), and only the forward solve is rerun. The change in \|B\| must be under 50 ppm everywhere in the scanning void, a tenth of the ±500 ppm half-width; otherwise V counted on the 5 mm grid can't be trusted.

3.  Design resolution. Several seeds are each re-optimised at Δx_sim of 10, 5, 2.5 and, if affordable, 1.25 mm. So that "the same seed" means the same starting pattern at every cell size, each seed's noise is drawn and blurred on the 1.25 mm grid and then averaged into each coarser cell before materials are chosen, and the study uses only blur lengths ℓ of at least 10 mm, the coarsest cell size.

4.  The resulting designs are compared by geometry. Every optimum is mapped onto the 1.25 mm grid, and earth mover's distance is computed between optima of the same seed at different cell sizes (the variance due to resolution) and between optima of different seeds at the same cell size (the variance due to the seed). If changing the cell size moves the design much less than changing the seed does, the coarser cell size is fine enough; if the two are similar, the cell size is shaping the design as much as the seed is.

5.  J is also plotted against Δx_sim next to compute time per run. The cell count grows as Δx_sim⁻³ and the solve time roughly as Δx_sim⁻³ to Δx_sim⁻⁴, so each halving costs about 8 to 16 times more. The chosen Δx_sim is the 80:20 point: the largest cell size where halving it would improve J only a little for that extra compute, and where the resolution variance is small compared with the seed variance.

#### 3.10 Studies of the optimiser itself

[LATER, NOT IN V1: Later, the whole of step 3 is repeated with other trust-region thresholds, with deliberately perturbed seeds and inputs (a chaos test: change 1 cell, 10 cells, or 0.1%, 1% or 10% of a seed, or vary the inputs, Δx_sim and the box size), and with a one-cell air buffer in place of 10%. Each study compares final designs and costs across its settings.]

## [LATER, NOT IN V1: Step 4: the value of diagnosing each disease]

1.  [LATER, NOT IN V1: Step 4 builds a table of how much it is worth to an insurer to diagnose each disease at each stage of progression. For each disease and stage, it needs how often that stage occurs in the insured population, and the saving from catching it then rather than at the stage it would otherwise be found.]

2.  [LATER, NOT IN V1: The table is built by number-crunching claims and trial data: cancer costs by stage from SEER-Medicare (the Surveillance, Epidemiology, and End Results registry linked to Medicare claims) and NCI's (the National Cancer Institute's) published phase-of-care tables, costs for all conditions from MEPS (the Medical Expenditure Panel Survey) and Medicare claims, the stage shift that earlier detection actually produces from the NLST (National Lung Screening Trial) and PLCO (Prostate, Lung, Colorectal and Ovarian) screening trials, and, for the vet scanner, Agria pet-insurance data. Later still, it is refitted from the claims Mass Reach Imaging collects in operation.] (see note D10)

3.  [LATER, NOT IN V1: Each disease also needs the imaging it takes to see: the lesion size, which sets the imaging voxel size Δx_imaging, the pair of tissues to be told apart, and the CNR (contrast-to-noise ratio) needed to detect the lesion reliably, set by the Rose criterion with a threshold you choose for human or AI readers.]

## [LATER, NOT IN V1: Step 5: choosing a field strength (internal use)]

1.  [LATER, NOT IN V1: For each point on the lower-bound surface, step 5 finds the imaging settings that give the most value from that magnet. The scanning void from step 2 sets which anatomy fits. The homogeneous volume sets how much of it can be imaged in one position; anything larger is imaged in several stations by moving the bed. The field sets how fast signal builds up. For each scan time t, and each pulse-sequence setting (repetition time TR, echo time TE, flip angle, echo-train length), it computes the CNR for the tissue pair:]

        CNR = K(B₀) × Δx_imaging³ × √t

        K(B₀) = (γB₀) × [ρ γ² ħ² B₀ / (4 k_B T_body)] × (B₁/I) × ΔS_seq
                ÷ √(4 k_B (T_coil R_coil + T_body R_body) × F)

    [LATER, NOT IN V1: In words: the signal grows with how fast the protons precess (γB₀, with γ = 2.675 × 10⁸ rad/s/T), how many of them line up with the field (proton density ρ, the reduced Planck constant ħ, Boltzmann's constant k_B and body temperature T_body), how well the coil picks them up per amp (B₁/I), and how different the two tissues look in this sequence (ΔS_seq, from each tissue's T1 and T2 at B₀). The noise is the thermal noise of the coil and the patient: their temperatures, their resistances (split using literature values of the coil's loaded and unloaded quality factor Q) and the preamplifier noise factor F.]

2.  [LATER, NOT IN V1: Before computing CNR, the receive bandwidth is chosen so that field errors don't blur the image. The scanner works out where signal came from by its frequency, so a point whose field is slightly off appears in the wrong place. The leftover field error after shimming (about 10 ppm) and the frequency difference between fat and water (3.5 ppm) together must shift signal by no more than a set fraction of an imaging voxel. That sets the smallest allowed bandwidth per voxel; a wider bandwidth lets in more noise, so the smallest allowed is used. A setting is skipped if the gradient amplifiers can't drive the readout gradient that bandwidth needs at the chosen Δx_imaging, or can't reach the chosen echo time.]

3.  [LATER, NOT IN V1: Each combination is valued with step 4. The best combination gives the value of that point, value(B₀, V). This inner search is over tables only, so it can try every combination on a grid. Step 5 then picks the field target with the highest value(B₀, V) minus the cost of the magnet, the electronics and the fixed costs, and plots cost and homogeneous volume against field. While the value is a placeholder, Δx_imaging is held fixed, because with a placeholder value a free voxel size would always win by growing. With real disease data, each disease chooses the voxel size that suits its lesion, and the optimiser plots machine cost against the share of addressable disease burden to find where returns diminish.]

## After the design is chosen

[LATER, NOT IN V1: Later, the fluid iron and ferrite boundaries are converted into shapes that can be manufactured and re-simulated, the converted design is tested against temperature changes, and a painting tool lets you hand-paint iron and ferrite onto the optimum to try to beat it.] Then the design is built.

## How the software runs

1.  The code is open source under the MIT licence, in three repositories in the massreachimaging GitHub organisation. **mri-opt-sim** is the simulator: Python with NGSolve, packaged as a container image, and run only on cloud machines. **mri-opt-api** is the server: a FastAPI application with a Postgres database, plus a worker process built from the same code that starts and stops cloud machines and runs the analysis. **mri-opt-web** is the website, written in React. Nothing is run on a personal computer.

2.  The website and server run on one Hetzner Cloud server in Germany, managed with Coolify, at optimiser.massreachimaging.com. Large files, such as snapshots and 3D viewer files, are kept in a private Hetzner Object Storage bucket. Everything goes through the server: cloud machines send each iteration to it and fetch saved designs from it, and browsers read everything from it. No cloud machine or browser holds storage keys.

3.  Runs execute on Azure spot machines: spare capacity sold at a deep discount, which Azure can take back at 30 seconds' notice. The worker starts a machine from a prepared disk image with the simulator already loaded. Each machine runs two seeds by default. It sends every iteration to the server as soon as it is scored, keeps a copy on its own disk until the server confirms receipt, and reports in every 30 seconds. The machine is deleted the moment its runs end or are stopped. If Azure takes a machine back, its runs continue automatically on a new machine from their last saved iteration, up to 5 times by default. An hourly sweep deletes any machine that no longer belongs to a live run.

4.  Heavy analysis, meaning comparisons between designs, the fits and maps in 3.8 and the files for the 3D viewer, runs on the worker, not on the cloud machines, which only optimise and re-solve.

5.  All results are public. Anyone can watch every batch, run and iteration as it computes, without an account. Creating and controlling runs needs an account with runner rights.

6.  Money is metered as each machine's running seconds × its spot price, read from Azure's public price list when the machine starts, plus a 10% margin by default. Three limits apply: each batch's budget, set when the batch is created and raisable later; each runner's allowance, which only an admin can set or top up; and a monthly cap on all spending, set by an admin. Spending is checked every time a machine reports in. When any limit is reached, the affected runs stop and keep everything they have saved; adding money and pressing continue carries them on. Azure's own budget email is a backstop.

7.  Anyone can sign up, with email verification. New accounts can only view; an admin grants runner rights and an allowance. Runners and admins must use an authenticator-app code to log in. Admin actions need a code entered within the last 10 minutes and can never be done with an API key. Claude Code gets its own runner account with an API key and an allowance: it can create, stop and continue runs within that allowance, but can't raise it. It also gets read-only access to the database.

8.  Claude Code writes the code, the setup scripts and the setup guides. You run anything that creates accounts, keys or paid resources, and Claude Code never holds Azure or Hetzner admin credentials.

## Settings

A few things are fixed in the code because they are physical constants or define the method itself. Everything else is set on the website, either for each batch when it is created or as an admin setting, and saved with every run. The defaults below are the values used throughout this specification.

#### Fixed in the code

| What                                                         | Value                                                                                   |
|--------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| Permeability of free space μ₀                                | 4π × 10⁻⁷ H/m                                                                           |
| Proton gyromagnetic ratio γ̄, used only to report frequencies | 42.577 MHz/T                                                                            |
| Symmetry                                                     | octet: three mirror planes (step 2)                                                     |
| Mirror-plane conditions                                      | no flux of B through the left–right and front–back planes; φ = 0 on the mid-plane (3.1) |
| Outer edge condition for optimisation                        | asymptotic, ∂φ/∂r = −2φ/r (3.1); re-solve checks may use others                         |
| Cells                                                        | each 100% air, iron or ferrite (3.1)                                                    |
| Sampling                                                     | \|B\| at every simulation-cell centre in the void (3.4)                                 |
| Connectivity of homogeneous points                           | face to face, 6 neighbours (3.4)                                                        |
| Score                                                        | J = δ₁ in stage one; J = (C + C_elec) / V in stage two (3.4)                            |
| Ranking                                                      | ΔJ = ΔC / V − (C_total / V²) × ΔV (3.5)                                                 |
| Iron correction                                              | new-iron predictions × 3 / (μ_r + 2) (3.5)                                              |
| Demagnetisation                                              | one correction step per solve; full B_r again at every iteration (3.4)                  |
| Run control                                                  | go or stop; every iteration saved; continue from any iteration (3.6)                    |
| Security                                                     | admin actions need a fresh authenticator code and never accept an API key               |

#### Set for each batch (defaults)

| Group               | Setting and default                                                                                                                                                                                            |
|---------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Field               | field target B₀ 318.48 mT; homogeneity band ±500 ppm                                                                                                                                                           |
| Geometry            | seeded region 105 × 95 × 200 cm (width × height × length); void 65 × 55 cm (width × height); air buffer 10%; growth step 1%, at least one cell; safety limit 6 m; air margin one box-width                     |
| Grid and seeds      | Δx_sim 5 mm; grid the seed noise is drawn on, Δx_sim (1.25 mm for the study in 3.9); blur-length range ℓ from Δx_sim to the starting box's diagonal; number of seeds 1; first seed number, the next unused one |
| Optimiser           | trust-region thresholds 0.25 and 0.75; step-size factor 2; starting f 1; iteration limit, none                                                                                                                 |
| Materials           | steel B–H curve AISI 1010 (a measured curve can be uploaded); ferrite B_r 400 mT, H_cb 275 kA/m, H_cj 290 kA/m; H_lim = H_cj; a failed cell keeps 0% of its remanence                                          |
| Costs               | steel \$1.20/kg at 7,870 kg/m³; ferrite \$4/kg at 4,900 kg/m³; C_elec \$8,000, itemised as in step 1                                                                                                           |
| Solver              | Newton and linear-solver tolerances 10⁻⁸ relative; at most 20 Newton steps; preconditioner BDDC; element order 1                                                                                               |
| Compute             | machine size Standard_F16als_v7; region, the cheapest allowed spot region; 8 threads per seed; 2 seeds per machine                                                                                             |
| Saving and metadata | snapshot every 25 iterations; depth-curve depths 1, 5, 10 and 20 mm; cube size for the fully homogeneous count 1 cm                                                                                            |
| Budget              | batch budget in dollars, no default: it must be entered                                                                                                                                                        |

#### Admin settings (defaults)

| Group           | Setting and default                                                                                                                                                                 |
|-----------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Spending        | monthly cap on all spending, no default; each runner's allowance, no default; spot-price margin +10%                                                                                |
| Run handling    | continue automatically after Azure takes a machine back, on; at most 5 automatic restarts per run; report-in interval 30 s; a machine silent for 3 minutes is treated as taken back |
| Accounts        | sign-up open; new accounts can only view                                                                                                                                            |
| Cell-size study | field-change limit 50 ppm (3.9)                                                                                                                                                     |

## Checks before real spending

Nothing in the software forces these checks or blocks a run until they pass. You or Claude Code work through them, using the website or the server's API, and record the results.

1.  The automated tests pass in GitHub Actions: analytic field checks (a uniformly magnetised cube, an iron sphere in a uniform field, and one octant against the full model), the adjoint gradient check against finite differences, repeatability (the same seed run twice on one thread gives identical hashes), and continuing from iteration k (a run stopped at iteration k and continued matches the run that was never stopped).

2.  A coarse smoke run on one cloud machine, for example with Δx_sim of 20 mm and a few dollars of budget, runs end to end: it streams iterations to the website, stops and continues, survives a simulated spot eviction (Azure can simulate one), and stops at its budget, then carries on after money is added.

3.  The solver-accuracy check in 3.9 passes: the field in the void changes by less than 50 ppm when the cells are split. Before any 5 mm run exists, a design from the smoke run is split into 5 mm cells and into 2.5 mm cells and the two are compared; the check is repeated on the first real 5 mm design.

4.  The air margin is large enough: one converged design is re-solved with no flux of B through the outer edge, with φ = 0 on it, with NGSolve's perfectly matched layer, and with twice the margin. The field in the void should change by less than the same 50 ppm.

5.  Short benchmarks find the cheapest settings per iteration: threads per seed, seeds per machine, preconditioner (BDDC, multigrid, or algebraic multigrid through PETSc) and machine size.

6.  Only then does the first full single-seed run at 318.48 mT start.

### Assumptions built in

- The patient lies still for the whole scan, and the field doesn't drift during it.
- Passive shimming takes the field from 1000 ppm down to about 10 ppm. This is estimated, not measured.
- The magnet is mirror-symmetric across three planes (the octet layout). Choosing the closest point in stage one avoids assuming the homogeneous region starts at the centre, but only symmetric magnets can be found.
- Ferrite follows a straight recoil line above its demagnetisation knee; past it, one correction step per forward solve lowers its remanence, and the design is treated as freshly magnetised at every iteration.
- Iron follows the published B–H curve for AISI 1010 steel, with no laminations, temperature is uniform, and there are no eddy currents.
- Labour, cutting and assembly are free, and running costs are ignored.
- The radio-frequency coils are sized by the scanning void, and the gradient coils' extra cost for a larger homogeneous volume is negligible.
- Every cubic metre of homogeneous volume is worth the same, wherever it sits in the scanning void.
- Runs repeat to the solver's precision, not bit for bit (3.1).

## Where I disagree

1.  **D10 · Cost by stage isn't the saving from earlier detection**

    The claims datasets give what each stage costs, but the stage IV cost minus the stage I cost overstates the saving. Cancers caught early are disproportionately slow-growing, some screen-detected cancers would never have caused harm, survivors keep costing money for longer, and scanning creates false-positive follow-ups. Use the claims data for the cost of each stage, but the screening trials, or established screening models, for how far earlier detection actually shifts stage.

## Ambiguous or undecided

1.  **A3 · Earth mover's distance with unequal totals**

    The standard distance can only turn one design into another if both contain the same amount of material. Rescaling the designs to equal amounts and letting the box walls supply or absorb material have both been rejected, so how to compare designs with different amounts of iron or ferrite is still open. Exact earth mover's distance on millions of cells is also too slow; averaging onto a coarser grid (for example 2 cm cells) or using sliced Wasserstein distance (with its random projection directions drawn from a seeded generator) would make it practical. Proposed placeholder until this is decided: partial transport, which moves only the smaller total and reports the leftover amount, in dollars, as a third number beside the distance and the angle.

2.  **A10 · Material data**

    Placeholder materials for the first version are AISI 1010 steel and Y30H-1 ferrite at typical datasheet values. Still needed: the B–H curve of the steel actually bought (full-hard roofing steel will likely have lower permeability than 1010 at moderate fields; measure it with a stacked-ring test), and the supplier's intrinsic demagnetisation curves for the chosen ferrite at the operating temperature, which replace the H_lim = H_cj, lose-everything placeholder.

3.  **A25 · Material prices (new)**

    The steel and ferrite prices in 3.1 are estimates, not quotes. Bulk quotes for Y30H-1 blocks or unmagnetised tiles, and for the sheet steel you'll buy, would replace them. Since J is cost per cubic metre, the ratio of the two prices shapes the design, not just its total cost.

4.  **A26 · Applying the one-spacing cap in one adjoint solve (new)**

    3.5 caps each edge patch's predicted movement at one sample spacing. One adjoint solve gives a prediction that is a straight-line sum over the edge, so a cap that depends on the size of each candidate change can't be applied inside it. Proposed: apply the cap as a floor on the steepness. Wherever the field error changes by less than the band's half-width (500 ppm × B₀) across one sample spacing, it is treated as if it changed by exactly that much, so a change in error equal to the half-width moves that patch by at most one spacing. The weight then stays fixed for every candidate, and one adjoint solve still serves all of them.

Settled so far: A1 (one field target first, 318.48 mT, with 159.24 mT later); A4 (homogeneous points connect face to face only, 6 neighbours); A5 (the shape of the homogeneous region is logged as metadata only: depth curve, largest inscribed sphere and fully homogeneous 1 cm cubes); A6 (ℓ starts at Δx_sim); A7 (the outer edge uses the asymptotic condition ∂φ/∂r = −2φ/r; the box grows 1% on each touched face and the run carries on; safety limit 6 m; air margin one box-width; all settings); A8 (the keep-out zone and the region where volume is counted are the same void); A9 (f starts at 1); A11 (folded into D12); A12 (ℓ is drawn log-uniformly; Thompson sampling is out of scope); A13 (runs repeat to the solver's precision, since NGSolve is used; see 3.1); A14 (multi-scale seeds out of scope); A15 (what CNR depends on: out of scope with step 5); A16 (electronics and fixed costs are included in J, set at \$8,000 for the first version); A17 (replaced by the cell-size study in 3.9); A18 (the buffer is 10% of the box's length in each direction, rounded to whole cells); A19 (\|B\| is sampled at every simulation-cell centre); A20 (coil costs fixed by the void; gradient growth ignored); A21 (whole-body first); A22 (steps 4 and 5 out of scope); A23 (the void is 55 cm tall × 65 cm wide, open along the patient; the starting box is 2 m long); A24 (solver accuracy limit: under 50 ppm anywhere in the void); D1 (stage two's adjoint listener sits on the edge of the homogeneous region, weighted by 1 ÷ steepness, with each edge patch capped at one sample spacing); D2 (the air buffer stays at 10%); D4 (ferrite directions stay unrestricted); D6 (predictions for cells turning into iron are multiplied by 3 ÷ (μ_r + 2)); D7 (a run ends when the single top-ranked change fails at f = 1; no extra candidates are tried); D9 (surface mapping only raises the cost per cubic metre, and both maximises and minimises V at each level); D11 (demagnetisation is modelled by one correction step per forward solve, so the repair and rejection rules are gone); D12 (automatic Good–Turing stopping is out of scope; seeds run in batches of 1, 5, 10 and so on, reviewed by hand).
