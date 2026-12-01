# Published verification problems: AISC Design Examples v16.0, Examples C.1A, C.1B, C.1C (frame level)

Source: American Institute of Steel Construction, *Companion to the AISC Steel Construction Manual, Volume 1:
Design Examples*, Version 16.0, Examples C.1A (direct analysis method, pp. C-2 to C-6), C.1B (effective length
method, pp. C-7 to C-12) and C.1C (first-order analysis method, pp. C-13 to C-17). Nothing of the source is
reproduced here; the input data and the printed results are given with their location. The problems are written
by `build_problems.py`.

## The example

One-storey frame: two W12x65 columns (20 ft, pinned bases) and a W18x40 beam (30 ft, rigidly connected) stabilise
the gravity load of three further "leaning" columns, represented in the examples' analysis model by one pin-ended
leaning column linked to the frame (C.1A, C.1B; C.1C has no leaning column in the model). Loads: the maximum
gravity combination and a notional (C.1A, C.1B: 0.002 alpha Y_i) or additional (C.1C: 0.0042 Y_i) lateral load.
The examples print, in figures, the results of an analysis **by software**: drift, column moments at the beam,
base shears and vertical reactions; first order and second order; LRFD and ASD (ASD: analysed at 1.6 x the loads,
forces printed divided by 1.6, drift undivided).

**These problems need the AISC Shapes Database v16.0**, which is not part of this repository
([docs/SHAPES_DATABASE.md](../../../docs/SHAPES_DATABASE.md)): the two shapes are given by name, each problem
holds a `model.template.json` (an input file that names the shapes; no value of the database is stored here)
instead of a `model.json`, and the engine completes the model from the user's own copy of the database when the
problem is run. Without the database `benchfea verify` reports the problems as *not run* — neither passed nor
failed.

Ten problems: C.1A first and second order (0.8 x stiffness), C.1B first and second order (full stiffness), C.1C
first order; each LRFD and ASD; 7 targets each.

## The models include shear deformation: an assumption accepted by the project owner, not stated by the source

The source does not completely specify its analysis model:

| item | given by the source? |
|---|---|
| geometry, loads, notional loads, stiffness factor | yes |
| the shapes: W12x65 columns, W18x40 beam | yes, by name |
| W12x65: Ag = 19.1 in^2, Ix = 533 in^4; W18x40: Ix = 612 in^4 | yes (C.1A-C) |
| E = 29,000 ksi | yes (used in the examples' evaluations) |
| area of the W18x40 | no; taken here from the shapes database at run time, by the name of the shape |
| properties of the leaning column and its link | no; axially rigid here |
| whether the software includes axial and shear deformation; shear areas; shear modulus | **no** |
| the software | no ("analysis software") |

With only what the source states (axial deformation, **no** shear deformation) no problem reproduces its printed
targets: the first-order drift is 1.8 % to 2.2 % smaller than printed and base shears and column moments are
0.15 % to 0.95 % larger (44 of the 70 targets missed). With shear deformation the first-order results come to the
printed numbers. **The project owner therefore decided to accept shear deformation in these frames.** What the
models hold:

* shear deformation of the two columns and the beam (Timoshenko members);
* shear area: the engine's labelled definition for a named I-shape, **A_sy = d t_w** (overall depth times web
  thickness, from the dimensions the user's database lists; the database lists no shear area);
* shear modulus: **G = 11,200 ksi**, the value AISC 360-22 states for steel (Section E4, under Eq. E4-7). In
  Example C.1A it is multiplied by 0.8 like E (AISC 360-22 Section C2.3(a): the factor 0.80 applies to all
  stiffnesses that contribute to the stability of the structure).

What this is and what it is not:

* It is a **modelling assumption**. The examples' text and figures were searched for a statement on the software,
  on shear deformation and on shear areas: there is none ("analysis software that accounts for both P-Delta and
  P-delta effects" is all). AISC 360-22 Section C2.1(a) requires that the analysis *consider* shear deformations,
  and its Commentary adds that "consider" is not "include" and that shear deformations of a low-rise moment frame
  can usually be neglected. So the Specification makes the assumption plausible; it does not make it a statement
  of the example.
* The assumption was accepted **because it reproduces the first-order results**. These problems are therefore
  **not an independent confirmation of the engine's shear deformation, nor of the shear-area definition d t_w**.
  What they add is: with that assumption the frame model (geometry, loads, load factors, stiffness factor,
  reactions, column moments) agrees with the source at its printed precision.
* Every problem carries the assumption in `ownerAcceptedAssumptions` of its `problem.json`; `benchfea verify` and
  `docs/VERIFICATION_REPORT.md` print it with the outcome, and the basis reads "published + owner-accepted
  assumption" in every table.

## Result

Tolerance unchanged: half a unit in the last printed digit of every number.

| problems | result on the model with shear deformation | status |
|---|---|---|
| `c1a-first-order-lrfd`, `c1a-first-order-asd`, `c1b-first-order-lrfd`, `c1c-first-order-lrfd`, `c1c-first-order-asd` | all 7 printed targets reproduced (largest difference 0.88 times the tolerance) | active |
| `c1b-first-order-asd` | 6 of 7 reproduced; the drift is 0.154489 in against the printed 0.155 in: 1.02 times the tolerance | quarantined |
| `c1a-second-order-lrfd`, `c1a-second-order-asd`, `c1b-second-order-lrfd`, `c1b-second-order-asd` | 2, 5, 5 and 4 of 7 missed; second-order drift 2.5 % to 3.9 % larger than printed | quarantined |

### How much the unstated choices matter (`diagnosis_shear.py`)

`python3 verification/problems/aisc-de/diagnosis_shear.py` evaluates every problem on variants of its model. It is
a diagnosis: it writes nothing and is not used to pass anything.

| problem | targets missed: as the source states (no shear deformation) | the model (G = 11,200 ksi) | G = E / 2.6 = 11,154 ksi | ASD loads not rounded |
|---|---|---|---|---|
| `c1a-first-order-lrfd` | 4 of 7 | 0 | 0 | – |
| `c1a-first-order-asd` | 5 | 0 | 0 | 0 |
| `c1b-first-order-lrfd` | 4 | 0 | 0 | – |
| `c1b-first-order-asd` | 5 | **1** | 0 | 0 |
| `c1c-first-order-lrfd` | 4 | 0 | 0 | – |
| `c1c-first-order-asd` | 5 | 0 | 0 | – |
| `c1a-second-order-lrfd` | 4 | 2 | 2 | – |
| `c1a-second-order-asd` | 4 | 5 | 5 | 5 |
| `c1b-second-order-lrfd` | 4 | 5 | 5 | – |
| `c1b-second-order-asd` | 5 | 4 | 4 | 4 |
| all 70 targets | 44 | 17 | 16 | |

* **G.** The Specification's 11,200 ksi and E / 2.6 = 11,154 ksi (Poisson's ratio 0.3, which a program may use)
  differ by 0.4 %; the drift changes by 0.01 % and the forces by less. That is enough to decide one target:
  the first-order drift of C.1B, ASD, is 0.154489 in with 11,200 ksi (missed by 0.000011 in) and 0.154501 in with
  E / 2.6 (passes at 1.00 times the tolerance). The Specification's value is used because the Specification states
  it; it was not chosen by the result, and the problem it leaves outside is quarantined.
* **Rounded loads (ASD of C.1A and C.1B).** The source computes the notional load as 0.002 x 1.6 x 192 kips and
  prints 0.614 kip (unrounded 0.6144), and the leaning-column load as 60.0 ft x 2.56 kip/ft and prints 154 kips
  (unrounded 153.6). The models enter the numbers of the source's figure. With the unrounded loads the drift of
  C.1B, ASD, first order, is 0.154590 in and passes. Which numbers the source's software was given is not stated.
* **Shear stiffness.** All 42 printed first-order numbers are reproduced only for a shear stiffness G A_sy between
  0.9915 and 0.9962 times the one in the models: a window 0.5 % wide, and the models lie 0.4 % above it (41 of 42
  reproduced). The printed numbers therefore fix the shear stiffness of the source's software closely *if* shear
  deformation is what separates the two; that it is close to G d t_w is an inference from the numbers.
* **Section properties** were not the gap: with the database's area of the W18x40 instead of an axially rigid beam
  the base shears move by less than 0.1 % and the drift by less than 1e-5 in.

### Second order: not reproduced, cause not established

With the shear deformation that brings the first-order results to the printed numbers, the second-order drift of
the engine is 2.5 % to 3.9 % larger than printed. The source's ratio of second-order to first-order drift is
smaller than the engine's for the same first-order stiffness:

| | printed first order (in) | printed second order (in) | printed ratio | engine first order (in) | engine second order (in) | engine ratio |
|---|---|---|---|---|---|---|
| C.1A LRFD | 0.181 | 0.290 | 1.602 | 0.18116 | 0.29709 | 1.640 |
| C.1A ASD | 0.193 | 0.321 | 1.663 | 0.19311 | 0.33118 | 1.715 |
| C.1B LRFD | 0.145 | 0.204 | 1.407 | 0.14493 | 0.21061 | 1.453 |
| C.1B ASD | 0.155 | 0.223 | 1.439 | 0.15449 | 0.23167 | 1.500 |

What the examples state for their second-order analysis was compared with the models, item by item, on the text
and on the rendered figures; nothing was found missing:

| stated by the example | in the model |
|---|---|
| loads of Fig. C.1A-2 / C.1B-2 (beam load, column loads, leaning-column load) | yes, as printed in the figure |
| notional load 0.002 alpha Y_i at the roof | yes |
| C.1A: 0.8 x nominal stiffness, tau_b = 1.0; C.1B: full nominal stiffness | yes (0.8 on E and on G; 1.0) |
| ASD: analysis at 1.6 x the ASD loads, reactions and moments divided by 1.6, drift not divided | yes |
| P-Delta and P-delta accounted for | yes: stability functions in every member; the engine's result does not change when the columns are subdivided |
| leaning column pinned at both ends, linked to the frame | yes (axially rigid bars; stiffness not stated) |

What was tried, without success:

* G = E / 2.6 and unrounded ASD loads change the second-order drift by less than 0.03 %.
* Without shear deformation the second-order drifts are closer (0.65 % smaller to 1.0 % larger than printed), but
  then the first-order results are 2 % off, and 4 or 5 targets of every problem are missed.
* A P-Delta-only analysis, estimated at storey level from the engine's first-order drift (drift / (1 - total
  vertical load x drift / (lateral load x height))), gives 0.2910, 0.3235, 0.2076 and 0.2280 in: not the printed
  0.290, 0.321, 0.204 and 0.223 in.

Two observations, **neither of which establishes the cause**:

1. **The source's own second-order numbers, checked against statics (no engine result involved).** On the
   displaced frame the difference of the two base shears must equal the lateral load plus the horizontal force
   that the leaning column needs: leaning-column load x drift / storey height. With half a unit in the last
   printed digit of every number:

   | | printed base shear at C minus at B (kip) | required by the printed drift (kip) | |
   |---|---|---|---|
   | C.1A LRFD | 0.730 to 0.750 | 0.7497 to 0.7503 | consistent, at the edge |
   | C.1A ASD | 0.784 to 0.816 | 0.8197 to 0.8203 | short by at least 0.0037 |
   | C.1B LRFD | 0.670 to 0.690 | 0.6981 to 0.6987 | short by at least 0.0081 |
   | C.1B ASD | 0.720 to 0.752 | 0.7568 to 0.7574 | short by at least 0.0048 |

   In three of four cases the printed reactions belong to a smaller drift than the printed one. The margins are
   small (the printed precision of the base shears is 0.01 kip), but they all point the same way. The printed
   first-order results satisfy the corresponding check.
2. **A conjecture that fits the drifts.** If a P-Delta iteration is stopped before it has converged, the drift
   follows a truncated geometric series. Estimated from the engine's own first-order and second-order results
   (not by running such a program), stopping after 3 steps in C.1A and after 2 steps in C.1B gives 0.29020,
   0.32118, 0.20422 and 0.22310 in — each rounds to the printed drift. It is a fit with one free number per
   example, and the same estimate still misses 2, 2, 1 and 3 of the 7 targets. It is listed as a question, not
   used.

The four problems stay quarantined: kept, evaluated and reported, never counted as passed. Diagnosis per problem:
`quarantine.py`; the numbers of this file are recomputed by `tests/test_verify_shapes_problems.py` when the
database is present.

Remark (ASD, C.1A / C.1B): the leaning-column load is entered as printed in the figure, 154 kips (60.0 ft x 2.56
kip/ft is 153.6 kips).

## How to read the index

`targets` / `missed` and the differences are those of `../check_local_v2b.py` (engine against the targets of
`problem.json`); "largest difference / tolerance" above 1 means a target is missed. `status` is the declared
status. "Verified" in this project means only: passed the tiers listed in `docs/VERIFICATION.md` at the
tolerances stated there. The other tiers (invariants, sensitivity) are run by
`benchfea verify verification/problems/aisc-de/<id>`. The two foreign solvers of the cross-check cannot represent
shear deformation of these members, so no model of this directory is cross-checked: an active problem passes tiers
B, D and E.

Tolerance policy (docs/VERIFICATION.md, section 5), applied uniformly and checked by `../check_local_v2b.py`:
a published number carries half a unit in its last printed digit (floor 1e-6); a number computed here
carries 1e-6. A problem that misses, or on whose model another tier does not pass, is quarantined with a written
diagnosis (`quarantine.py`); nothing is loosened or dropped.

## Index

| problem | source location | what it verifies | basis | targets | missed | largest rel. difference | largest difference / tolerance | status |
|---|---|---|---|---|---|---|---|---|
| `c1a-first-order-asd` | Example C.1A, Fig. C.1A-3, ASD column | AISC Design Example C1.A: first-order frame results, ASD | published + owner-accepted assumption | 7 | 0 | 9.3e-04 | 0.88 | active |
| `c1a-first-order-lrfd` | Example C.1A, Fig. C.1A-3, LRFD column | AISC Design Example C1.A: first-order frame results, LRFD | published + owner-accepted assumption | 7 | 0 | 2.3e-03 | 0.64 | active |
| `c1a-second-order-asd` | Example C.1A, Fig. C.1A-4, ASD column | AISC Design Example C1.A: second-order frame results, ASD | published + owner-accepted assumption | 7 | 5 | 3.2e-02 | 20.36 | quarantined |
| `c1a-second-order-lrfd` | Example C.1A, Fig. C.1A-4, LRFD column | AISC Design Example C1.A: second-order frame results, LRFD | published + owner-accepted assumption | 7 | 2 | 2.4e-02 | 14.19 | quarantined |
| `c1b-first-order-asd` | Example C.1B, Fig. C.1B-3, ASD column | AISC Design Example C1.B: first-order frame results, ASD | published + owner-accepted assumption | 7 | 1 | 3.3e-03 | 1.02 | quarantined |
| `c1b-first-order-lrfd` | Example C.1B, Fig. C.1B-3, LRFD column | AISC Design Example C1.B: first-order frame results, LRFD | published + owner-accepted assumption | 7 | 0 | 2.3e-03 | 0.64 | active |
| `c1b-second-order-asd` | Example C.1B, Fig. C-1B-4 (as captioned), ASD column | AISC Design Example C1.B: second-order frame results, ASD | published + owner-accepted assumption | 7 | 4 | 3.9e-02 | 17.34 | quarantined |
| `c1b-second-order-lrfd` | Example C.1B, Fig. C-1B-4 (as captioned), LRFD column | AISC Design Example C1.B: second-order frame results, LRFD | published + owner-accepted assumption | 7 | 5 | 3.2e-02 | 13.21 | quarantined |
| `c1c-first-order-asd` | Example C.1C, Fig. C.1C-3, ASD column | AISC Design Example C1.C: first-order frame results, ASD | published + owner-accepted assumption | 7 | 0 | 9.9e-04 | 0.90 | active |
| `c1c-first-order-lrfd` | Example C.1C, Fig. C.1C-3, LRFD column | AISC Design Example C1.C: first-order frame results, LRFD | published + owner-accepted assumption | 7 | 0 | 3.7e-03 | 0.90 | active |

## Open questions

1. Does the software of Examples C.1A-C include shear deformation, and with which shear areas and shear modulus?
   The source does not say. The project owner accepted shear deformation with A_sy = d t_w for these frames; the
   question to AISC stays open (docs/OPEN_QUESTIONS.md, Q83).
2. G = 11,200 ksi (stated by AISC 360-22) or E / 2.6 (Poisson's ratio 0.3)? ASD loads as printed (0.614 kip,
   154 kips) or unrounded (0.6144 kip, 153.6 kips)? Each choice decides one target of `c1b-first-order-asd` by
   0.000011 in. Not chosen by the result; the problem is quarantined.
3. Why is the second-order amplification of the source's software smaller than that of the second-order theory
   of the engine (exact stability functions, P-Delta and P-delta) for the same first-order stiffness? Are the
   printed second-order results those of an iteration that was not carried to convergence? Not established.
4. Leaning column and link of the examples' analysis model: axially rigid, or with which properties?
