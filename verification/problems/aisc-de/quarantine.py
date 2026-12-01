"""Quarantined problems of verification/problems/aisc-de and their written diagnosis.

The models include shear deformation (A_sy = d t_w, G = 11,200 ksi): an assumption accepted by the project
owner that the source does not state (build_problems.py).  On that model, at the unchanged tolerance of
half a unit in the last printed digit:

* five first-order problems reproduce all their printed targets and are active;
* ``c1b-first-order-asd`` misses ONE target, the drift, by 1.02 times its tolerance, and is quarantined;
* the four second-order problems miss 2 to 5 targets each and are quarantined; the cause is not established.

Nothing was changed in a model, a target or a tolerance to move a problem from one group to the other, and
no shear area or shear modulus was fitted.  The numbers below were measured with ../check_local_v2b.py and
diagnosis_shear.py; tests/test_verify_shapes_problems.py recomputes them when the shapes database is
present.
"""

_MODEL = (
    "Model: shapes W12x65 and W18x40 by name (A, Ix from the user's AISC Shapes Database v16.0), axial deformation "
    "of columns and beam, link and leaning column axially rigid, and shear deformation with A_sy = d t_w and "
    "G = 11,200 ksi (AISC 360-22 Section E4) times the stiffness factor of the example. The shear deformation is an "
    "assumption accepted by the project owner; the source does not state it (see ownerAcceptedAssumptions). ")

_C1B_FIRST_ASD = (
    _MODEL + "Result: 1 of 7 printed targets is missed, the drift: engine 0.154489 in, printed 0.155 in (0.33 % "
    "smaller; the tolerance, half a unit in the last printed digit, is 0.0005 in = 0.32 %, so the difference is 1.02 "
    "times the tolerance). The other six targets pass (largest 0.88 times the tolerance). Two alternatives, each as "
    "defensible as what is entered, were measured with diagnosis_shear.py and make this target pass; neither was "
    "adopted, because that would be choosing the model by the result: (a) G = E / 2.6 = 11,154 ksi (Poisson's ratio "
    "0.3) instead of the Specification's 11,200 ksi gives 0.154501 in (1.00 times the tolerance, passes); (b) the "
    "lateral load and the leaning-column load not rounded to three figures (0.002 x 1.6 x 192 = 0.6144 kip and 60 ft "
    "x 2.56 kip/ft = 153.6 kips instead of the printed 0.614 kip and 154 kips) give 0.154590 in (0.82 times the "
    "tolerance, passes). All 42 printed first-order numbers of Examples C.1A to C.1C are reproduced only for a shear "
    "stiffness G A_sy between 0.9915 and 0.9962 times the one entered here - a window 0.5 % wide; the value entered "
    "lies 0.4 % above it. The source states neither G, nor the shear area, nor whether its software used the "
    "rounded loads. Kept, evaluated and reported, never counted as passed.")

_SECOND = (
    _MODEL + "Result: {m} of 7 printed targets are missed. The second-order drift is {d1} in, {pct} % larger than the "
    "printed {dp} in ({tol} times the tolerance); the other missed targets (base shears, column moments, vertical reactions) differ by 0.07 % to 0.29 %. "
    "(Without shear deformation {n} of 7 are missed, drift {d0} than printed.) The ratio of second-order to "
    "first-order drift is {re} in the engine (exact stability functions: P-Delta and P-delta) and {rs} in the "
    "source: the source's software amplifies less than the engine's second-order theory for the same first-order "
    "stiffness. What the example states for its analysis is in the model and was checked against the text and the "
    "figures: the loads of the figure, the notional load, the stiffness factor ({k}), 1.6 times the ASD loads with "
    "reactions and moments divided by 1.6 and the drift not divided, P-Delta and P-delta. What was tried "
    "(diagnosis_shear.py): G = E / 2.6 and unrounded ASD loads change the drift by less than 0.03 %; a storey "
    "estimate of a P-Delta-only analysis gives {pd} in, which is not the printed drift either. {eq} A P-Delta "
    "iteration stopped after {it} steps, estimated from the engine's own first-order and second-order results, "
    "gives a drift of {dt} in, which rounds to the printed value, but still misses {mt} of the 7 targets; the "
    "number of steps that fits is 3 in Example C.1A and 2 in Example C.1B. This is a conjecture, not a finding. The "
    "cause is NOT established: the source says only that its software accounts for P-Delta and P-delta; its "
    "formulation, its convergence and the properties of the leaning column and link are not stated. Not usable as "
    "a target at the printed precision; kept, evaluated and reported, never counted as passed.")
_EQ_NOT = (
    "The source's own printed numbers were checked against horizontal equilibrium of the displaced frame (no engine "
    "result involved): base shear at C minus base shear at B must equal the lateral load plus the leaning-column "
    "load times drift / storey height. Printed: {a} kip; required by the printed drift: {b} kip - the printed "
    "reactions are short by at least {c} kip, as if they belonged to a smaller drift than the printed one.")
_EQ_OK = (
    "The source's own printed numbers were checked against horizontal equilibrium of the displaced frame (no engine "
    "result involved): base shear at C minus base shear at B must equal the lateral load plus the leaning-column "
    "load times drift / storey height. Printed: {a} kip; required by the printed drift: {b} kip - consistent, at "
    "the edge of the rounding (the other three second-order cases of Examples C.1A and C.1B are not consistent).")
_ASD = (" ASD: the leaning-column load is entered as printed in the source's figure (154 kips; 60.0 ft x 2.56 kip/ft "
        "is 153.6 kips).")

_SECOND_NUMBERS = {
    "c1a-second-order-lrfd": dict(
        m=2, d1="0.29709", pct="2.45", dp="0.290", tol="14.2", n=4, d0="0.65 % smaller",
        re="0.29709 / 0.18116 = 1.640", rs="0.290 / 0.181 = 1.602", k="0.8 on E and G", pd="0.2910",
        eq=_EQ_OK.format(a="0.730 to 0.750", b="0.7497 to 0.7503"), it=3, dt="0.29020", mt=2),
    "c1a-second-order-asd": dict(
        m=5, d1="0.33118", pct="3.17", dp="0.321", tol="20.4", n=4, d0="0.08 % smaller",
        re="0.33118 / 0.19311 = 1.715", rs="0.321 / 0.193 = 1.663", k="0.8 on E and G", pd="0.3235",
        eq=_EQ_NOT.format(a="0.784 to 0.816", b="0.8197 to 0.8203", c="0.0037"), it=3, dt="0.32118", mt=2),
    "c1b-second-order-lrfd": dict(
        m=5, d1="0.21061", pct="3.24", dp="0.204", tol="13.2", n=4, d0="0.45 % larger",
        re="0.21061 / 0.14493 = 1.453", rs="0.204 / 0.145 = 1.407", k="1.0", pd="0.2076",
        eq=_EQ_NOT.format(a="0.670 to 0.690", b="0.6981 to 0.6987", c="0.0081"), it=2, dt="0.20422", mt=1),
    "c1b-second-order-asd": dict(
        m=4, d1="0.23167", pct="3.89", dp="0.223", tol="17.3", n=5, d0="1.0 % larger",
        re="0.23167 / 0.15449 = 1.500", rs="0.223 / 0.155 = 1.439", k="1.0", pd="0.2280",
        eq=_EQ_NOT.format(a="0.720 to 0.752", b="0.7568 to 0.7574", c="0.0048"), it=2, dt="0.22310", mt=3),
}

QUARANTINE = {"c1b-first-order-asd": _C1B_FIRST_ASD + _ASD}
QUARANTINE.update({pid: _SECOND.format(**v) + (_ASD if pid.endswith("asd") else "")
                   for pid, v in _SECOND_NUMBERS.items()})
