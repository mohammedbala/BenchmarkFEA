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

## Status: all ten problems are QUARANTINED - the example is not usable at its printed precision

The source does not completely specify its analysis model:

| item | given by the source? |
|---|---|
| geometry, loads, notional loads, stiffness factor | yes |
| the shapes: W12x65 columns, W18x40 beam | yes, by name |
| W12x65: Ag = 19.1 in^2, Ix = 533 in^4; W18x40: Ix = 612 in^4 | yes (C.1A-C) |
| E = 29,000 ksi | yes (used in the examples' evaluations) |
| area of the W18x40 | no; taken here from the shapes database at run time, by the name of the shape |
| properties of the leaning column and its link | no |
| whether the software includes axial and shear deformation; shear areas | no |
| the software | no ("analysis software") |

**The model as the source states it** (what the problems hold): both shapes by name with the listed A and Ix;
axial deformation of columns and beam; link and leaning column axially rigid; **no shear deformation**. The beam
shortens slightly, so the drift target ("average of the drifts at B and C" in the source) is evaluated as the
axial displacement of the beam at midspan, which is that average.

Result (`../check_local_v2b.py`): no problem reproduces all its printed targets. The first-order drift is 1.8 % to
2.2 % smaller than printed, base shears and column moments are 0.15 % to 0.95 % larger; the vertical reactions are
reproduced. 4 or 5 of the 7 targets of every problem are missed (index below). The section properties were
therefore not the gap: with the database's area of the W18x40 instead of an axially rigid beam the base shears
move by less than 0.1 % and the drift by less than 1e-5 in.

### Diagnosis only: the same models with shear deformation

`python3 verification/problems/aisc-de/diagnosis_shear.py` evaluates every problem a second time **with** shear
deformation, using the engine's labelled shear area of a named I-shape, A_sy = d t_w, and G = E / 2.6. These
shear areas are **not in the shapes database and not stated by the source**; this run is a diagnosis of the
cause, it is not the model of any problem here and it is not used to pass anything.

| problem | targets missed, model as stated (no shear deformation) | targets missed with shear deformation (diagnosis) |
|---|---|---|
| `c1a-first-order-lrfd` | 4 of 7 | 0 of 7 |
| `c1a-first-order-asd` | 5 of 7 | 0 of 7 |
| `c1b-first-order-lrfd` | 4 of 7 | 0 of 7 |
| `c1b-first-order-asd` | 5 of 7 | 0 of 7 |
| `c1c-first-order-lrfd` | 4 of 7 | 0 of 7 |
| `c1c-first-order-asd` | 5 of 7 | 0 of 7 |
| `c1a-second-order-lrfd` | 4 of 7 | 2 of 7 |
| `c1a-second-order-asd` | 4 of 7 | 5 of 7 |
| `c1b-second-order-lrfd` | 4 of 7 | 5 of 7 |
| `c1b-second-order-asd` | 5 of 7 | 4 of 7 |

What this shows:

* **First order (6 problems, 42 printed numbers): with shear deformation and A_sy = d t_w every printed number is
  reproduced at its printed precision** (Example C.1B, LRFD: printed drift 0.145 in, base shears 5.64 and 6.21
  kips; as stated 0.1422 in, 5.667 and 6.243 kips; with shear deformation 0.1449 in, 5.637 and 6.213 kips). The
  source's software very probably includes shear deformation with shear areas close to d t_w. This is an
  inference from the numbers; the source does not say it.
* **Second order (4 problems): not reproduced either way.** With shear deformation the second-order drift is 2.5 %
  to 3.9 % larger than printed. The source's ratio of second-order to first-order drift is smaller than the
  engine's for the same first-order stiffness (C.1B LRFD: source 0.204 / 0.145 = 1.407, engine with shear
  deformation 0.2106 / 0.1449 = 1.453; C.1A LRFD: 1.602 against 1.640). The cause is **not established**: the
  source says only that its software accounts for P-Delta and P-delta; its formulation, its discretisation and
  the leaning column and link are not stated.

**Why the first-order problems stay quarantined although the diagnosis reproduces them:** a problem becomes
active only when every printed target passes on the model as the source states it. The source states neither
shear deformation nor a shear area; entering the engine's own shear-area definition because it makes the numbers
agree would be choosing the model by the result. The problems are kept, evaluated and reported, and never counted
as passed. Diagnosis per problem: `quarantine.py`; the numbers of this section are recomputed by
`tests/test_verify_shapes_problems.py` when the database is present.

Remark (ASD, C.1A / C.1B): the leaning-column load is entered as printed in the figure, 154 kips (60.0 ft x 2.56
kip/ft is 153.6 kips).

## How to read the index

`targets` / `missed` and the differences are those of `../check_local_v2b.py` (engine against the targets of
`problem.json`); "largest difference / tolerance" above 1 means a target is missed. `status` is the declared
status. "Verified" in this project means only: passed the tiers listed in `docs/VERIFICATION.md` at the
tolerances stated there. The other tiers (cross-check with foreign solvers, invariants, sensitivity) are run by
`benchfea verify verification/problems/aisc-de/<id>`.

Tolerance policy (docs/VERIFICATION.md, section 5), applied uniformly and checked by `../check_local_v2b.py`:
a published number carries half a unit in its last printed digit (floor 1e-6); a number computed here
carries 1e-6. A problem that misses, or on whose model another tier does not pass, is quarantined with a written
diagnosis (`quarantine.py`); nothing is loosened or dropped.

## Index

| problem | source location | what it verifies | basis | targets | missed | largest rel. difference | largest difference / tolerance | status |
|---|---|---|---|---|---|---|---|---|
| `c1a-first-order-asd` | Example C.1A, Fig. C.1A-3, ASD column | AISC Design Example C1.A: first-order frame results, ASD | published | 7 | 5 | 1.9e-02 | 8.83 | quarantined |
| `c1a-first-order-lrfd` | Example C.1A, Fig. C.1A-3, LRFD column | AISC Design Example C1.A: first-order frame results, LRFD | published | 7 | 4 | 1.8e-02 | 6.66 | quarantined |
| `c1a-second-order-asd` | Example C.1A, Fig. C.1A-4, ASD column | AISC Design Example C1.A: second-order frame results, ASD | published | 7 | 4 | 6.5e-03 | 11.00 | quarantined |
| `c1a-second-order-lrfd` | Example C.1A, Fig. C.1A-4, LRFD column | AISC Design Example C1.A: second-order frame results, LRFD | published | 7 | 4 | 6.5e-03 | 7.58 | quarantined |
| `c1b-first-order-asd` | Example C.1B, Fig. C.1B-3, ASD column | AISC Design Example C1.B: first-order frame results, ASD | published | 7 | 5 | 2.2e-02 | 8.83 | quarantined |
| `c1b-first-order-lrfd` | Example C.1B, Fig. C.1B-3, LRFD column | AISC Design Example C1.B: first-order frame results, LRFD | published | 7 | 4 | 2.0e-02 | 6.66 | quarantined |
| `c1b-second-order-asd` | Example C.1B, Fig. C-1B-4 (as captioned), ASD column | AISC Design Example C1.B: second-order frame results, ASD | published | 7 | 5 | 1.0e-02 | 11.61 | quarantined |
| `c1b-second-order-lrfd` | Example C.1B, Fig. C-1B-4 (as captioned), LRFD column | AISC Design Example C1.B: second-order frame results, LRFD | published | 7 | 4 | 6.5e-03 | 7.94 | quarantined |
| `c1c-first-order-asd` | Example C.1C, Fig. C.1C-3, ASD column | AISC Design Example C1.C: first-order frame results, ASD | published | 7 | 5 | 2.0e-02 | 8.83 | quarantined |
| `c1c-first-order-lrfd` | Example C.1C, Fig. C.1C-3, LRFD column | AISC Design Example C1.C: first-order frame results, LRFD | published | 7 | 4 | 1.8e-02 | 10.73 | quarantined |

## Open questions

1. Does the software of Examples C.1A-C include shear deformation, and with which shear areas? The numbers say
   yes, with areas close to d t_w (diagnosis above); the source does not say. If the project owner accepts that
   reading, the six first-order problems could be rebuilt with shear deformation and would pass at the printed
   precision; that is a decision about the model, not made here.
2. Why is the second-order amplification of the source's software smaller than that of the second-order theory
   of the engine (exact stability functions, P-Delta and P-delta) for the same first-order stiffness? Not
   established.
3. Leaning column and link of the examples' analysis model: axially rigid, or with which properties?
