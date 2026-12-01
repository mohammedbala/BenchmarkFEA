#!/usr/bin/env python3
"""DIAGNOSIS ONLY - not a verification step and not a way to make a problem pass.  Nothing is written.

The problems of this directory include shear deformation, an assumption accepted by the project owner
that the source does not state (build_problems.py, README.md).  This script measures what that assumption
and the other unstated items are worth, and what the second-order problems still miss.  It evaluates every
problem on these variants of its model:

  as stated   no shear deformation: only what the source states
  model       the model of the problem: shear deformation, A_sy = d t_w, G = 11,200 ksi (AISC 360-22
              Section E4), times the stiffness factor of the example
  G = E/2.6   the same with G = E / (2 (1 + 0.3)) = 11,154 ksi instead of 11,200 ksi
  unrounded   (ASD of C.1A and C.1B only) the model with the lateral load and the leaning-column load NOT
              rounded to three figures: 0.002 x 1.6 x 192 = 0.6144 kip and 60 ft x 2.56 kip/ft = 153.6 kips
              instead of the printed 0.614 kip and 154 kips

and then reports

* the range of the shear stiffness G A_sy (as a factor on the model's value) in which all 42 printed
  first-order numbers are reproduced at their printed precision;
* for the second-order problems: a check of the SOURCE'S OWN printed numbers against horizontal
  equilibrium on the displaced frame (no engine result is involved), the engine's second-order drift, a
  storey estimate of a P-Delta-only analysis, and what a P-Delta iteration stopped after n steps would
  give (an estimate from the engine's own first-order and second-order results).

Needs the user's AISC Shapes Database v16.0 (the problems name their shapes; docs/SHAPES_DATABASE.md).

Run:  python3 verification/problems/aisc-de/diagnosis_shear.py
"""
import json
import sys
from pathlib import Path

from benchfea.model import build_model
from benchfea.solve import analyze
from benchfea.verify.problems import database_absent, evaluate_targets, load_problem

ROOT = Path(__file__).resolve().parent
E, G_SPEC, G_NU03 = 29000.0, 11200.0, 29000.0 / 2.6
STOREY = 240.0                                           # in

# The printed second-order results of the source, per problem: drift (in.), base shears of columns B and C
# (kips, as printed), the divisor of the ASD presentation, and the loads of the analysis model (lateral
# load and leaning-column load in kips, as printed in the source's figure).
PRINTED_SECOND = {
    "c1a-second-order-lrfd": {"drift": "0.290", "HB": "5.52", "HC": "6.26", "div": 1.0, "N": 0.576, "PL": 144.0,
                              "first": "0.181"},
    "c1a-second-order-asd": {"drift": "0.321", "HB": "3.68", "HC": "4.18", "div": 1.6, "N": 0.614, "PL": 154.0,
                             "first": "0.193"},
    "c1b-second-order-lrfd": {"drift": "0.204", "HB": "5.56", "HC": "6.24", "div": 1.0, "N": 0.576, "PL": 144.0,
                              "first": "0.145"},
    "c1b-second-order-asd": {"drift": "0.223", "HB": "3.70", "HC": "4.16", "div": 1.6, "N": 0.614, "PL": 154.0,
                             "first": "0.155"},
}


def problems():
    return sorted(p.parent for p in ROOT.glob("*/problem.json"))


def evaluate(directory, *, shear=True, g=G_SPEC, unrounded=False, order=None):
    """Targets of the problem on a variant of its model.  ``g``: shear modulus of steel before the
    stiffness factor of the example (which is read from the model's E)."""
    spec = load_problem(directory)
    raw = json.loads(spec.model_path.read_text(encoding="utf-8"))
    mat = raw["materials"]["M"]
    mat["G"] = g * mat["E"] / E
    raw["analysis"]["shearDeformation"] = shear
    if order:
        raw["combinations"]["C"]["analysisType"] = order
    if unrounded:
        for load in raw["loadCases"]["L"]["loads"]:
            if load.get("Fx") == 0.614:
                load["Fx"] = 0.6144
            if load.get("Fy") == -154.0:
                load["Fy"] = -153.6
    model = build_model(raw)
    return evaluate_targets(spec, analyze(model).to_document(model))


def drift_with_subdivided_columns(directory, parts=4):
    """(drift of the problem's model, drift with every frame column cut into ``parts`` members): the average
    of the horizontal displacements of the two beam ends.  The source remarks that software which does not
    account for P-delta needs subdivided columns; the engine's members carry P-delta themselves, so
    the two numbers must agree."""
    spec = load_problem(directory)
    out = []
    for cut in (False, True):
        raw = json.loads(spec.model_path.read_text(encoding="utf-8"))
        if cut:
            for col, (bottom, top) in (("colB", ("B0", "B1")), ("colC", ("C0", "C1"))):
                member = raw["members"].pop(col)
                x, names = raw["nodes"][bottom]["x"], [bottom]
                for k in range(1, parts):
                    name = f"{col}_{k}"
                    raw["nodes"][name] = {"x": x, "y": STOREY * k / parts, "z": 0.0}
                    raw["supports"][name] = {"dofs": {d: "fixed" for d in ("uz", "rx", "ry")}}
                    names.append(name)
                names.append(top)
                for k in range(parts):
                    raw["members"][f"{col}_m{k}"] = dict(member, i=names[k], j=names[k + 1])
        model = build_model(raw)
        disp = analyze(model).to_document(model)["combinations"]["C"]["displacements"]
        out.append(0.5 * (disp["B1"]["ux"] + disp["C1"]["ux"]))
    return tuple(out)


def missed(rows):
    return sum(not r.passed for r in rows)


def first_order_window(tol=2.0e-4):
    """(lowest, highest) factor on the model's shear stiffness G A_sy for which every printed target of the
    six first-order problems passes; found by bisection from a factor inside the range."""
    first = [d for d in problems() if "first-order" in d.name]

    def ok(f):
        return all(missed(evaluate(d, g=G_SPEC * f)) == 0 for d in first)

    inside = next((f for f in (0.995, 0.9955, 0.996, 0.994, 0.993) if ok(f)), None)
    if inside is None:
        return None
    out = []
    for outside in (0.9, 1.1):
        a, b = inside, outside
        while abs(b - a) > tol:
            m = 0.5 * (a + b)
            a, b = (m, b) if ok(m) else (a, m)
        out.append(a)
    return tuple(out)


def half_unit(text):
    return 0.5 * 10.0 ** -(len(text.split(".")[1]) if "." in text else 0)


def equilibrium_of_the_printed_numbers(pid):
    """Horizontal equilibrium of the whole frame on its displaced position, from the SOURCE'S printed
    numbers only: (base shear at C) - (base shear at B) = lateral load + P_L x drift / storey height,
    because the pin-ended leaning column carries P_L and leans by drift / height.  Returns the interval of
    the left side and of the right side, each from half a unit in the last printed digit."""
    p = PRINTED_SECOND[pid]
    d = (float(p["HC"]) - float(p["HB"])) * p["div"]
    e = (half_unit(p["HC"]) + half_unit(p["HB"])) * p["div"]
    r = [p["N"] + p["PL"] * (float(p["drift"]) + s * half_unit(p["drift"])) / STOREY for s in (-1.0, 1.0)]
    return (d - e, d + e), tuple(r)


def truncated_iteration(pid, steps):
    """Estimate of what a P-Delta iteration stopped after ``steps`` steps would give, from the engine's own
    first-order results r1 and converged second-order results r2 of the problem's model: the drift follows
    the geometric series d1 (1 + x + ... + x^steps) with x = 1 - d1 / d2, and a force follows the drift of
    the step before (the fictitious sway forces of a step are computed from the previous displacements).
    An ESTIMATE, not a run of such a program."""
    d = ROOT / pid
    r1, r2 = evaluate(d, order="firstOrder"), evaluate(d, order="secondOrder")
    d1, d2 = r1[0].actual, r2[0].actual
    x = 1.0 - d1 / d2
    s_n, s_before = sum(x ** i for i in range(steps + 1)), sum(x ** i for i in range(steps))
    values = [d1 * s_n] + [a.actual + (b.actual - a.actual) * d1 * s_before / d2 for a, b in zip(r1[1:], r2[1:])]
    n_missed = 0
    for v, b in zip(values, r2):
        tol = b.tolerance
        n_missed += not (abs(v - b.expected) <= (tol["abs"] if "abs" in tol else tol["rel"] * abs(b.expected)))
    return values, n_missed


def main():
    if database_absent():
        sys.exit(database_absent())
    total = {"stated": 0, "model": 0, "nu": 0}
    for d in problems():
        variants = {"stated": evaluate(d, shear=False), "model": evaluate(d), "nu": evaluate(d, g=G_NU03)}
        print(d.name)
        for a, b, c in zip(*variants.values()):
            def cell(r):
                return (f"{r.actual:10.6g} ({(r.actual / r.expected - 1) * 100:+.2f} %, "
                        f"{r.relative / r.tolerance['rel']:5.2f} tol) {'ok  ' if r.passed else 'MISS'}")
            print(f"   {a.label[:44]:44s} printed {a.expected:9.4g} | as stated {cell(a)} | model {cell(b)} "
                  f"| G = E/2.6 {cell(c)}")
        line = "   missed: " + ", ".join(f"{k} {missed(v)}" for k, v in
                                         zip(("as stated", "model", "G = E/2.6"), variants.values()))
        if d.name.endswith("asd") and not d.name.startswith("c1c"):
            line += f", model with unrounded ASD loads {missed(evaluate(d, unrounded=True))}"
        print(line)
        for k, v in variants.items():
            total[k] += missed(v)
    print(f"missed of 70: as stated {total['stated']}, model {total['model']}, G = E/2.6 {total['nu']}")
    w = first_order_window()
    print("all 42 first-order targets pass for a shear stiffness G A_sy of "
          + ("no factor near 1" if w is None else f"{w[0]:.4f} to {w[1]:.4f}")
          + f" times the model's (G = E/2.6 is the factor {G_NU03 / G_SPEC:.4f})")
    print("second order:")
    for pid, p in PRINTED_SECOND.items():
        (lo, hi), (rlo, rhi) = equilibrium_of_the_printed_numbers(pid)
        r1 = evaluate(ROOT / pid, order="firstOrder")[0].actual
        r2 = evaluate(ROOT / pid)[0].actual
        n_story = (2 * 36.0 + 2.40 * 30.0 if p["div"] == 1.0 else 2 * 38.4 + 2.56 * 30.0) + p["PL"]
        pdelta = r1 / (1.0 - n_story * r1 / (p["N"] * STOREY))
        print(f"   {pid}: printed drift {p['drift']}, printed ratio to first order "
              f"{float(p['drift']) / float(p['first']):.3f}; engine {r2:.5f} (ratio {r2 / r1:.3f}); "
              f"storey estimate of P-Delta only {pdelta:.4f}")
        print(f"      printed base shears: C - B = {lo:.3f} to {hi:.3f} kip; equilibrium with the printed drift needs "
              f"{rlo:.4f} to {rhi:.4f} kip -> " + ("consistent" if rlo <= hi and rhi >= lo else
                                                   f"NOT consistent (short by {rlo - hi:.4f} kip)"))
        whole, cut = drift_with_subdivided_columns(ROOT / pid)
        print(f"      engine drift with each column cut into 4 members: {cut:.6f} (one member per column: {whole:.6f})")
        for n in (1, 2, 3, 4):
            values, nm = truncated_iteration(pid, n)
            print(f"      iteration stopped after {n} step(s): drift {values[0]:.5f}, targets missed {nm} of 7")


if __name__ == "__main__":
    main()
