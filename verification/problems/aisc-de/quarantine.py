"""Quarantined problems of verification/problems/aisc-de and their written diagnosis.

All ten problems are quarantined: the source's analysis model is not completely specified (results of
unnamed software; the treatment of shear deformation and the shear areas are not given), and the model
as the source states it does not reproduce the printed results at their printed precision.  Nothing was
changed in a model, a target or a tolerance, and no shear area was fitted.

The section properties are no longer the gap: the two shapes are given by name and their listed values
come from the user's AISC Shapes Database v16.0 at run time.  The numbers below were measured with
../check_local_v2b.py (the model as stated: no shear deformation) and with diagnosis_shear.py (the same
models with shear deformation and the engine's labelled shear areas A_sy = d t_w of the named shapes -
a diagnosis, not a model of this library).
"""

_STATED = (
    "Model as the source states it: shapes W12x65 and W18x40 by name (A, Ix from the user's AISC Shapes Database "
    "v16.0), axial deformation of columns and beam, link and leaning column axially rigid, NO shear deformation "
    "(the source does not say that its software includes it and gives no shear area). ")
_FIRST = (
    _STATED + "Result: {n} of 7 printed targets are missed. The model is systematically stiffer than the source's "
    "software: over the six first-order problems the drift is 1.8 % to 2.2 % smaller than printed and the base "
    "shears and column moments are 0.15 % to 0.95 % larger; the vertical reactions are reproduced. Diagnosis of the "
    "cause (diagnosis_shear.py; NOT a model of this library, and not used to pass anything): the same model with "
    "shear deformation, using the engine's labelled shear area of a named I-shape (A_sy = d t_w, which is neither "
    "in the shapes database nor stated by the source) and G = E / 2.6, reproduces ALL 7 printed targets of this "
    "problem at their printed precision - and all 42 targets of the six first-order problems. The source's "
    "software therefore very probably includes shear deformation with shear areas close to d t_w. That is an "
    "inference from the numbers, not a statement of the source: the shear areas and the treatment of shear "
    "deformation remain unstated, so the problem stays quarantined; it is evaluated and reported and never counted "
    "as passed.")
_SECOND = (
    _STATED + "Result: {n} of 7 printed targets are missed (second-order drift {d0} than printed; base shears and "
    "column moments 0.27 % to 0.70 % larger). Diagnosis (diagnosis_shear.py; NOT a model of this library): with shear "
    "deformation and the engine's labelled shear areas (A_sy = d t_w of the named shapes; G = E / 2.6) - the model "
    "that reproduces every first-order target of these examples - this second-order problem still misses {m} of 7 "
    "targets: the drift becomes {d1} than printed. The ratio of second-order to first-order drift is {re} in the "
    "engine (with shear deformation; exact stability functions, P-Delta and P-delta, axially rigid leaning column) "
    "and {rs} in the source. The source's software therefore amplifies less than the engine's second-order theory "
    "for the same first-order stiffness. The cause is NOT established: the source says only that its software "
    "accounts for P-Delta and P-delta; its formulation, its discretisation and the properties of the leaning "
    "column and link are not stated. Not usable as a target at the printed precision; kept, evaluated and "
    "reported, never counted as passed.")
_ASD = (" ASD: the leaning-column load is entered as printed in the source's figure (154 kips; 60.0 ft x 2.56 kip/ft "
        "is 153.6 kips).")

_FIRST_MISSED = {"c1a-first-order-lrfd": 4, "c1a-first-order-asd": 5, "c1b-first-order-lrfd": 4,
                 "c1b-first-order-asd": 5, "c1c-first-order-lrfd": 4, "c1c-first-order-asd": 5}
# problem -> (missed as stated, drift as stated, missed with shear, drift with shear, ratio engine, ratio source)
_SECOND_NUMBERS = {
    "c1a-second-order-lrfd": (4, "0.65 % smaller", 2, "2.5 % larger", "0.29713 / 0.18117 = 1.640",
                              "0.290 / 0.181 = 1.602"),
    "c1a-second-order-asd": (4, "0.08 % smaller", 5, "3.2 % larger", "0.33123 / 0.19313 = 1.715",
                             "0.321 / 0.193 = 1.663"),
    "c1b-second-order-lrfd": (4, "0.45 % larger", 5, "3.3 % larger", "0.21063 / 0.14494 = 1.453",
                              "0.204 / 0.145 = 1.407"),
    "c1b-second-order-asd": (5, "1.0 % larger", 4, "3.9 % larger", "0.23170 / 0.15450 = 1.500",
                             "0.223 / 0.155 = 1.439"),
}

QUARANTINE = {pid: _FIRST.format(n=n) + (_ASD if pid.endswith("asd") and not pid.startswith("c1c") else "")
              for pid, n in _FIRST_MISSED.items()}
QUARANTINE.update({pid: _SECOND.format(n=n, d0=d0, m=m, d1=d1, re=re, rs=rs) + (_ASD if pid.endswith("asd") else "")
                   for pid, (n, d0, m, d1, re, rs) in _SECOND_NUMBERS.items()})
