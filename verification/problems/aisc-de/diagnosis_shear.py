#!/usr/bin/env python3
"""DIAGNOSIS ONLY - not a verification step and not a way to make a problem pass.

Evaluates every problem of this directory twice: on the model as the source states it (no shear
deformation; this is what problem.json and ``benchfea verify`` use) and on the same model WITH shear
deformation, using the engine's labelled shear areas of a named I-shape (A_sy = d t_w, not in the shapes
database and not stated by the source; G = E / 2.6 from the model's nu = 0.3).  The second column is what
quarantine.py and README.md quote as the diagnosis of the cause.  Nothing is written.

Needs the user's AISC Shapes Database v16.0 (the problems name their shapes; docs/SHAPES_DATABASE.md).

Run:  python3 verification/problems/aisc-de/diagnosis_shear.py
"""
import json
import sys
from pathlib import Path

from benchfea.model import build_model
from benchfea.solve import analyze
from benchfea.verify.problems import database_absent, evaluate_targets, load_problem

root = Path(__file__).resolve().parent
if database_absent():
    sys.exit(database_absent())
tot = miss = 0
for d in sorted(p.parent for p in root.glob("*/problem.json")):
    spec = load_problem(d)
    out = []
    for shear in (False, True):
        raw = json.loads(spec.model_path.read_text())
        raw["analysis"]["shearDeformation"] = shear
        m = build_model(raw)
        out.append(evaluate_targets(spec, analyze(m).to_document(m)))
    print(d.name)
    for a, b in zip(*out):
        print(f"   {a.label[:52]:52s} printed {a.expected:9.4g}  no shear {a.actual:10.5g} ({(a.actual/a.expected-1)*100:+.2f} %, {a.relative / a.tolerance['rel']:5.2f} tol) {'ok  ' if a.passed else 'MISS'}"
              f" | shear {b.actual:10.5g} ({(b.actual/b.expected-1)*100:+.2f} %, {b.relative / b.tolerance['rel']:5.2f} tol) {'ok' if b.passed else 'MISS'}")
        tot += 1
        miss += not b.passed
    print("   missed without shear:", sum(not x.passed for x in out[0]), " with shear:", sum(not x.passed for x in out[1]))
print("with shear: missed", miss, "of", tot)
