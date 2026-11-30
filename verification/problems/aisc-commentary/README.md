# Published verification problems: AISC 360-22 Commentary C2.1 benchmark problems

Source: ANSI/AISC 360-22, *Specification for Structural Steel Buildings* (American Institute of Steel
Construction, August 1, 2022), Commentary to Section C2.1, benchmark problems for second-order analysis:
Case 1 (Fig. C-C2.2, simply supported beam-column, P-delta only) and Case 2 (Fig. C-C2.3, fixed-base cantilever,
P-Delta and P-delta), p. 16.1-337. Nothing of the source is reproduced here: the data that define the two problems
and the tabulated target numbers are given with their location, in this project's own words. The problems are
written by `build_problems.py`.

**These problems need the AISC Shapes Database v16.0**, which is not part of this repository
([docs/SHAPES_DATABASE.md](../../../docs/SHAPES_DATABASE.md)). Without it they are reported as *not run* —
neither passed nor failed.

## What the source gives, and what it does not

* Given: W14x48 (W360x72), major-axis bending, E = 29,000 ksi (200 000 MPa), length 28.0 ft (8.53 m); Case 1:
  0.200 kip/ft (2.92 kN/m) transverse load; Case 2: 1.0 kip (4.45 kN) at the top; four axial load levels per case;
  moment and deflection for each level, with shear deformation and (in brackets) without, in a US customary and
  an SI table, each printed to three significant figures.
* Acceptance criterion **stated by the source** (same page): moments within 3 %, deflections within 5 %. This is
  the tolerance of every target (policy rule 2: a tolerance stated by the source itself).
* NOT given: I_x, A, the shear area of the W14x48, and G.
* Support idealisation of Case 1 (pin at the bottom, lateral roller at the loaded top) is read from the sketch.

## Where the section properties come from

The source names the shape and prints no property. The models therefore name the shape too
(`"type": "standard"`, `W14X48` for the US table, the metric label `W360X72` of the same database row for the
SI table), and the engine takes the listed values from **the user's own copy of the AISC Shapes Database v16.0**
when a problem is run (reference R13 of [docs/REFERENCES.md](../../../docs/REFERENCES.md)).

* **No value of the database is in this directory.** The terms under which AISC distributes the database were not
  seen by this project and the file itself carries no licence, so permission to copy its values is not assumed
  ([docs/SHAPES_DATABASE.md](../../../docs/SHAPES_DATABASE.md), section 1). Each problem holds a
  `model.template.json` — an ordinary input file in which the section is only the name of the shape — instead of
  a `model.json`. The complete model exists at run time only.
* **Without the database** `benchfea verify` reports these 32 problems as `NOT RUN` (database absent): they are
  counted neither as passed nor as failed, and the command does not fail because of them.
* A and I_x: the listed values of the US customary block (the SI table's problems use the same values, converted
  with the exact inch; the separately rounded SI block of the database is not a source of numbers).
* **Shear area: not in the database and not stated by the Commentary.** The problems "with shear deformation" use
  the engine's labelled definition for a named I-shape, A_sy = d t_w (overall depth times web thickness), which
  the results file reports under `defaultsUsed`. Which shear area the Commentary used remains an open question
  (below).
* G: not stated by the Commentary for these problems; the Specification's value for steel is used, 11,200 ksi
  (77 200 MPa) (AISC 360-22, Section E4, definition of G).
* Plane problem: the out-of-plane DOFs (uy, rx, rz) of both nodes are held. Without that the listed minor-axis
  inertia would let the member of Case 1 buckle out of plane below the largest axial load of the table.

**History.** Until the database was supplied, I_x was *calibrated* on the Commentary's own P = 0 deflection of
Case 2 and the shear flexibility on the difference of the P = 0 deflections with and without shear deformation;
6 of the 64 targets were then reproduced by construction and were no evidence. Nothing is calibrated any more.
(`tests/test_second_order_aisc_benchmarks.py` keeps a calibrated variant, which runs without the database.)

## Problems and result

One problem per case, table, shear option and axial load level: 2 x 2 x 2 x 4 = 32 problems with two targets each
(64 tabulated numbers = every moment and deflection of both figures). US and SI tables are independently rounded
and are separate problems.

Result with the database properties (measured with `../check_local_v2b.py`; recomputed by
`tests/test_verify_shapes_problems.py` when the database is present): **all 64 targets are within the source's
tolerance**. The largest differences are 0.24 % on a moment (Case 1, SI table, P = 1330 kN, with shear
deformation; tolerance 3 %) and 0.40 % on a deflection (Case 1, SI table, P = 0, with shear deformation;
tolerance 5 %) — the size of the rounding of the printed values.

The P = 0 targets, none of them reproduced by construction any more (difference of the engine from the printed
value; the six marked * are the ones the earlier calibration reproduced by construction):

| problem | moment | deflection |
|---|---|---|
| `case-1-us-without-shear-p0` | 0.09 % | +0.03 % |
| `case-1-us-with-shear-p0` | 0.09 % | −0.23 % * |
| `case-2-us-without-shear-p0` | 0.00 % | −0.02 % * |
| `case-2-us-with-shear-p0` | 0.00 % | +0.03 % * |
| `case-1-si-without-shear-p0` | 0.16 % | −0.08 % |
| `case-1-si-with-shear-p0` | 0.16 % | −0.40 % * |
| `case-2-si-without-shear-p0` | 0.11 % | −0.22 % * |
| `case-2-si-with-shear-p0` | 0.11 % | +0.05 % * |

What these problems do and do not show:

* They verify the second-order amplification, and — now — that the listed A and I_x of the shape give the
  Commentary's first-order values within its tolerance.
* The problems with shear deformation **do not test shear deformation**: the source's acceptance tolerance
  (3 % / 5 %) is wider than the whole effect of shear deformation in its tables (at most 1.3 % on a moment, 3.5 %
  on a deflection), so every with-shear target is also met by the same model without shear deformation (stated in
  each `limitsNote`; recomputed by `tests/test_verify_stations.py`). For the same reason they do not confirm the
  shear area d t_w, although with it the deflections agree with the printed ones to 0.4 % or better.
* The tolerance is the source's (3 % / 5 %), far wider than the differences found. No tolerance was changed.

**Quarantined: none.** All 32 problems are active. The 16 models WITHOUT shear deformation also pass tiers A and C
(the ODE oracle; OpenSeesPy and PyNite, within the error bound that tier C computes from three refinement levels
of each foreign solver; docs/CROSSCHECK.md 1.3). The models WITH shear deformation cannot be represented by the
foreign solvers in second order, so their model records are not cross-checked: their evidence is the targets
(tier B), the invariants and tier E only.

## How to read the index

`targets` / `missed` and the differences are those of `../check_local_v2b.py` (engine against the targets of
`problem.json`); "largest difference / tolerance" above 1 means a target is missed. `status` is the declared
status. "Verified" in this project means only: passed the tiers listed in `docs/VERIFICATION.md` at the
tolerances stated there. The other tiers (cross-check with foreign solvers, invariants, sensitivity) are run by
`benchfea verify verification/problems/aisc-commentary/<id>`.

Tolerance policy (docs/VERIFICATION.md, section 5), applied uniformly and checked by `../check_local_v2b.py`:
a published number carries half a unit in its last printed digit (floor 1e-6), or the acceptance tolerance the source itself states (here: 3 % / 5 %); a number computed here
carries 1e-6. A problem that misses, or on whose model another tier does not pass, is quarantined with a written
diagnosis (`quarantine.py`); nothing is loosened or dropped.

## Index

| problem | source location | what it verifies | basis | targets | missed | largest rel. difference | largest difference / tolerance | status |
|---|---|---|---|---|---|---|---|---|
| `case-1-si-with-shear-p0` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 0, unbracketed values | AISC benchmark Case 1 (P-delta only), SI table, with shear deformation, P = 0 | published | 2 | 0 | 4.0e-03 | 0.08 | active |
| `case-1-si-with-shear-p1330` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 1330, unbracketed values | AISC benchmark Case 1 (P-delta only), SI table, with shear deformation, P = 1330 | published | 2 | 0 | 2.8e-03 | 0.08 | active |
| `case-1-si-with-shear-p2000` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 2000, unbracketed values | AISC benchmark Case 1 (P-delta only), SI table, with shear deformation, P = 2000 | published | 2 | 0 | 4.7e-04 | 0.02 | active |
| `case-1-si-with-shear-p667` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 667, unbracketed values | AISC benchmark Case 1 (P-delta only), SI table, with shear deformation, P = 667 | published | 2 | 0 | 1.5e-03 | 0.05 | active |
| `case-1-si-without-shear-p0` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 0, values in brackets | AISC benchmark Case 1 (P-delta only), SI table, without shear deformation, P = 0 | published | 2 | 0 | 1.6e-03 | 0.05 | active |
| `case-1-si-without-shear-p1330` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 1330, values in brackets | AISC benchmark Case 1 (P-delta only), SI table, without shear deformation, P = 1330 | published | 2 | 0 | 3.3e-03 | 0.07 | active |
| `case-1-si-without-shear-p2000` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 2000, values in brackets | AISC benchmark Case 1 (P-delta only), SI table, without shear deformation, P = 2000 | published | 2 | 0 | 1.5e-03 | 0.05 | active |
| `case-1-si-without-shear-p667` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), SI table, column P = 667, values in brackets | AISC benchmark Case 1 (P-delta only), SI table, without shear deformation, P = 667 | published | 2 | 0 | 1.5e-03 | 0.05 | active |
| `case-1-us-with-shear-p0` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 0, unbracketed values | AISC benchmark Case 1 (P-delta only), US table, with shear deformation, P = 0 | published | 2 | 0 | 2.3e-03 | 0.05 | active |
| `case-1-us-with-shear-p150` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 150, unbracketed values | AISC benchmark Case 1 (P-delta only), US table, with shear deformation, P = 150 | published | 2 | 0 | 2.0e-03 | 0.04 | active |
| `case-1-us-with-shear-p300` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 300, unbracketed values | AISC benchmark Case 1 (P-delta only), US table, with shear deformation, P = 300 | published | 2 | 0 | 2.6e-04 | 0.01 | active |
| `case-1-us-with-shear-p450` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 450, unbracketed values | AISC benchmark Case 1 (P-delta only), US table, with shear deformation, P = 450 | published | 2 | 0 | 3.4e-03 | 0.07 | active |
| `case-1-us-without-shear-p0` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 0, values in brackets | AISC benchmark Case 1 (P-delta only), US table, without shear deformation, P = 0 | published | 2 | 0 | 8.5e-04 | 0.03 | active |
| `case-1-us-without-shear-p150` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 150, values in brackets | AISC benchmark Case 1 (P-delta only), US table, without shear deformation, P = 150 | published | 2 | 0 | 2.7e-03 | 0.05 | active |
| `case-1-us-without-shear-p300` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 300, values in brackets | AISC benchmark Case 1 (P-delta only), US table, without shear deformation, P = 300 | published | 2 | 0 | 1.7e-03 | 0.06 | active |
| `case-1-us-without-shear-p450` | Commentary Section C2.1, Fig. C-C2.2 (benchmark problem Case 1), US customary table, column P = 450, values in brackets | AISC benchmark Case 1 (P-delta only), US table, without shear deformation, P = 450 | published | 2 | 0 | 1.9e-03 | 0.04 | active |
| `case-2-si-with-shear-p0` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 0, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), SI table, with shear deformation, P = 0 | published | 2 | 0 | 1.1e-03 | 0.04 | active |
| `case-2-si-with-shear-p445` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 445, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), SI table, with shear deformation, P = 445 | published | 2 | 0 | 1.8e-03 | 0.04 | active |
| `case-2-si-with-shear-p667` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 667, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), SI table, with shear deformation, P = 667 | published | 2 | 0 | 2.6e-03 | 0.05 | active |
| `case-2-si-with-shear-p890` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 890, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), SI table, with shear deformation, P = 890 | published | 2 | 0 | 1.2e-03 | 0.02 | active |
| `case-2-si-without-shear-p0` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 0, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), SI table, without shear deformation, P = 0 | published | 2 | 0 | 2.2e-03 | 0.04 | active |
| `case-2-si-without-shear-p445` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 445, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), SI table, without shear deformation, P = 445 | published | 2 | 0 | 1.9e-03 | 0.04 | active |
| `case-2-si-without-shear-p667` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 667, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), SI table, without shear deformation, P = 667 | published | 2 | 0 | 3.5e-03 | 0.07 | active |
| `case-2-si-without-shear-p890` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), SI table, column P = 890, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), SI table, without shear deformation, P = 890 | published | 2 | 0 | 7.9e-04 | 0.02 | active |
| `case-2-us-with-shear-p0` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 0, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), US table, with shear deformation, P = 0 | published | 2 | 0 | 2.7e-04 | 0.01 | active |
| `case-2-us-with-shear-p100` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 100, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), US table, with shear deformation, P = 100 | published | 2 | 0 | 2.5e-03 | 0.05 | active |
| `case-2-us-with-shear-p150` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 150, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), US table, with shear deformation, P = 150 | published | 2 | 0 | 1.4e-03 | 0.05 | active |
| `case-2-us-with-shear-p200` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 200, unbracketed values | AISC benchmark Case 2 (P-Delta and P-delta), US table, with shear deformation, P = 200 | published | 2 | 0 | 3.6e-03 | 0.07 | active |
| `case-2-us-without-shear-p0` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 0, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), US table, without shear deformation, P = 0 | published | 2 | 0 | 1.6e-04 | 0.00 | active |
| `case-2-us-without-shear-p100` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 100, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), US table, without shear deformation, P = 100 | published | 2 | 0 | 5.1e-04 | 0.01 | active |
| `case-2-us-without-shear-p150` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 150, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), US table, without shear deformation, P = 150 | published | 2 | 0 | 1.1e-03 | 0.04 | active |
| `case-2-us-without-shear-p200` | Commentary Section C2.1, Fig. C-C2.3 (benchmark problem Case 2), US customary table, column P = 200, values in brackets | AISC benchmark Case 2 (P-Delta and P-delta), US table, without shear deformation, P = 200 | published | 2 | 0 | 1.9e-03 | 0.04 | active |

## Open questions

1. Which shear area (which definition) and which G did the Commentary use for the W14x48? Not stated. The
   engine's d t_w and G = 11,200 ksi give all with-shear values within 0.4 %, which the Commentary's tolerance
   cannot distinguish from other common definitions.
2. Which A and I_x did the Commentary use (which edition of the shape tables)? The listed values of the Shapes
   Database v16.0 reproduce its P = 0 values within 0.22 % (0.40 % with shear deformation); for the US table every
   P = 0 value is within half a unit of its last printed digit, for the independently rounded SI table not
   all are. Not stated by the source.
3. Is the Commentary's reference solution closed-form or computed, and with which shear formulation?
