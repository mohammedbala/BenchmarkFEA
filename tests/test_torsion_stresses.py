"""Stresses of an I-shape under torsion with restrained warping: COMPUTED QUANTITIES ONLY.

``benchfea.design.section.i_torsion_constants`` and ``benchfea.design.demands.torsional_stresses_i``
turn the bimoment and the two parts of the torque of the warping analysis into elastic stresses.  No
limit state uses them: AISC 360-22 H3.3 is not implemented, and nothing here is a design check, a
pass / fail statement or a credit in the tier-F registry (this file is not one of the
``tests/test_design_*.py`` files the registry is derived from).

* the formulas against arithmetic written out from mechanics by another route (each flange as a
  rectangular beam bending in its own plane), and the section constants against numerical integration;
* AISC Design Examples v16.0, Example H.6 (W10x49, pp. H-25 to H-33), in two ways, recorded as they come
  out under the one tolerance policy of the Design Examples tests (1 %):
  (i)  from mechanics end to end: the engine's warping analysis of the beam, then the stress formulas with
       the section constants the example prints.  Several printed values are NOT reproduced; they are
       expected failures (``xfail(strict)``) with the measured diagnosis.  The tolerance is not changed.
  (ii) from the example's own printed torsion functions (its chart readings): the stress formulas
       reproduce the ten printed torsional stresses.
* the section constants from the dimensions against the values the user's shapes database lists (skipped
  without the database; only relative differences are computed, no value of the database is stored);
* what the design module does with a member in torsion when the analysis has warping torsion.
"""
import copy
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from benchfea import design, shapes
from benchfea.design.demands import member_torsional_stresses, torsional_stresses_i
from benchfea.design.section import i_torsion_constants
from benchfea.model import build_model
from benchfea.solve import analyze

sys.path.insert(0, str(Path(__file__).parent))
from design_examples import REL_TOL, assert_printed          # noqa: E402
from warping_reference import beam                          # noqa: E402


# ============================================================================== the formulas, by hand
def test_section_constants_and_warping_stresses_by_flange_bending_arithmetic():
    """I-shape d = 300, bf = 150, tf = 10, tw = 7 mm.  ho = 300 - 10 = 290 mm.

    A bimoment B is carried by the two flanges bending in their own planes with moments +-M_f at the
    distance ho: B = M_f ho.  B = 1e9 N mm^2 -> M_f = 1e9 / 290 = 3,448,275.86 N mm.  Each flange is a
    rectangle tf x bf bending about its strong axis: section modulus tf bf^2 / 6 = 10 x 150^2 / 6 =
    37,500 mm^3, tip stress 3,448,275.86 / 37,500 = 91.954 N/mm^2.

    A warping torque Tw is the couple of the flange shears: V_f = Tw / ho.  Tw = 2e6 N mm ->
    V_f = 6,896.55 N; the largest shear stress of a rectangle is 1.5 V / (bf tf) = 1.5 x 6,896.55 / 1,500
    = 6.8966 N/mm^2, at the web junction.

    The constants: Wno = ho bf / 4 = 290 x 150 / 4 = 10,875 mm^2; Sw1 = ho bf^2 tf / 16 =
    290 x 22,500 x 10 / 16 = 4,078,125 mm^4; Cw = tf bf^3 ho^2 / 24 = 10 x 3,375,000 x 84,100 / 24 =
    118,265,625,000 mm^6.  With them sigma = B Wno / Cw = 1e9 x 10,875 / 1.18265625e11 = 91.954 and
    tau = Tw Sw1 / (Cw tf) = 2e6 x 4,078,125 / (1.18265625e11 x 10) = 6.8966: the same numbers."""
    c = i_torsion_constants(300.0, 150.0, 10.0)
    assert c == {"ho": 290.0, "Wno": 10875.0, "Sw1": 4078125.0, "Cw": 118265625000.0}
    J = (2 * 150.0 * 10.0 ** 3 + 290.0 * 7.0 ** 3) / 3.0
    s = torsional_stresses_i(1.0e9, 3.0e6, 2.0e6, J=J, Cw=c["Cw"], Wno=c["Wno"], Sw1=c["Sw1"], tf=10.0, tw=7.0)
    assert float(s["sigma_w"]) == pytest.approx((1.0e9 / 290.0) / 37500.0, rel=1e-14)
    assert float(s["sigma_w"]) == pytest.approx(91.954, abs=5e-4)
    assert float(s["tau_w"]) == pytest.approx(1.5 * (2.0e6 / 290.0) / 1500.0, rel=1e-14)
    assert float(s["tau_w"]) == pytest.approx(6.8966, abs=5e-5)
    # St. Venant: tau = T t / J in each rectangle; J = (2 x 150 x 10^3 + 290 x 7^3) / 3 = 133,156.67 mm^4
    assert J == pytest.approx(133156.67, abs=5e-3)
    assert float(s["tau_t_flange"]) == pytest.approx(3.0e6 * 10.0 / 133156.6667, rel=1e-9)      # 225.30 N/mm^2
    assert float(s["tau_t_web"]) == pytest.approx(3.0e6 * 7.0 / 133156.6667, rel=1e-9)         # 157.71 N/mm^2
    # signs do not matter (magnitudes are returned), arrays are taken element by element
    a = torsional_stresses_i([-1.0e9, 0.0], [3.0e6, -3.0e6], [0.0, -2.0e6], J=J, Cw=c["Cw"], Wno=c["Wno"],
                             Sw1=c["Sw1"], tf=10.0, tw=7.0)
    assert a["sigma_w"].tolist() == pytest.approx([91.954, 0.0], abs=5e-4)
    assert a["tau_w"].tolist() == pytest.approx([0.0, 6.8966], abs=5e-5)
    # the model's own section carries the same warping constant
    model = build_model(beam(1))
    assert model.sections["S"].Cw == pytest.approx(c["Cw"], rel=1e-14)


def test_section_constants_by_numerical_integration_over_the_flanges():
    """Cw = int omega^2 dA, Sw1 = int_0^{bf/2} omega tf ds, Wno = omega at the tip, with the warping
    function omega = (ho/2) s on the flange mid-line (s from the web) -- midpoint rule, 20,000 strips."""
    d, bf, tf = 310.0, 165.0, 9.7
    ho = d - tf
    n = 20000
    ds = bf / n
    s = -bf / 2.0 + (np.arange(n) + 0.5) * ds
    omega = 0.5 * ho * s
    cw = 2.0 * float(np.sum(omega ** 2) * tf * ds)                    # two flanges
    half = s > 0.0
    sw1 = float(np.sum(omega[half]) * tf * ds)
    c = i_torsion_constants(d, bf, tf)
    assert c["Cw"] == pytest.approx(cw, rel=1e-8) and c["Sw1"] == pytest.approx(sw1, rel=1e-8)
    assert c["Wno"] == pytest.approx(0.5 * ho * bf / 2.0, rel=1e-14)
    # the flange shear couple: the shear flow at the junction per unit of E phi''' is Sw1, and the two
    # outstands of both flanges give the torque 2 x 2 x int (shear flow) lever ... = Cw:
    # int_0^{bf/2} [int_s^{bf/2} omega tf ds'] (ho/2) ds x 4 = Cw
    inner = np.cumsum((omega[half] * tf * ds)[::-1])[::-1]
    assert 4.0 * float(np.sum(inner) * ds) * ho / 2.0 == pytest.approx(cw, rel=2e-4)


# ============================================================================== AISC Design Example H.6
# Printed by the example (pp. H-25 to H-33): W10x49, span 15 ft, E = 29,000 ksi, G = 11,200 ksi,
# J = 1.39 in^4, Cw = 2,070 in^6, Sw1 = 33.0 in^4, Wno = 23.6 in^2, Qf = 12.8 in^3, Qw = 29.8 in^3,
# tf = 0.560 in, tw = 0.340 in, Ix = 272 in^4, Sx = 54.6 in^3; loads 2.5 kips dead + 7.5 kips live at
# midspan with 6 in eccentricity; ends flexurally pinned, twist prevented, warping free.
H6 = {"E": 29000.0, "G": 11200.0, "J": 1.39, "Cw": 2070.0, "Sw1": 33.0, "Wno": 23.6, "Qf": 12.8, "Qw": 29.8,
      "tf": 0.560, "tw": 0.340, "Ix": 272.0, "Sx": 54.6, "L": 180.0, "e": 6.0}
H6_LOAD = {"LRFD": 15.0, "ASD": 10.0}                       # Pu = 1.2 x 2.5 + 1.6 x 7.5; Pa = 2.5 + 7.5 kips
#: values printed in Tables H.6-1A / H.6-1B and in the text (ksi; rotation in rad)
H6_PRINTED = {
    "LRFD": {"sigma_w midspan": 28.0, "tau_w midspan": 1.28, "tau_w support": 0.563, "tau_t web support": 6.16,
             "tau_t flange support": 10.2, "f_n flange midspan": 40.4, "f_v flange support": 11.4,
             "f_v web support": 8.58},
    "ASD": {"sigma_w midspan": 18.7, "tau_w midspan": 0.853, "tau_w support": 0.375, "tau_t web support": 4.11,
            "tau_t flange support": 6.76, "f_n flange midspan": 26.9, "f_v flange support": 7.56,
            "f_v web support": 5.72, "rotation midspan (service)": 0.0624},
}
#: the example's chart readings (Design Guide 9, not opened): theta GJ / (T l) = 0.09 and theta'' GJ a / T =
#: 0.44 at midspan, theta' GJ / T = 0.28 at the support, theta''' GJ a^2 / T = 0.50 at midspan, 0.22 at the support
H6_CHART = {"theta mid": 0.09, "theta'' mid": 0.44, "theta' support": 0.28, "theta''' mid": 0.50,
            "theta''' support": 0.22}
#: measured with the engine (this file, test below): the exact values of the same coefficients
H6_DIAGNOSIS = ("AISC Design Examples v16.0, Example H.6 reads its torsion functions from charts of AISC Design "
                "Guide 9 (not opened) to two figures; the exact solution of the stated problem (the engine's "
                "warping member = the ODE oracle) gives theta GJ/(T l) = 0.0955 against the 0.09 read, theta'' GJ "
                "a/T = 0.4478 against 0.44, theta' GJ/T = 0.2775 against 0.28, theta''' GJ a^2/T = 0.5000 and "
                "0.2225 against 0.50 and 0.22. ")
#: end to end, the printed values that are NOT within 1 %: measured relative difference
H6_MISSES = {
    ("LRFD", "sigma_w midspan"): "+1.90 %", ("ASD", "sigma_w midspan"): "+1.72 %",
    ("LRFD", "f_n flange midspan"): "+1.22 %", ("ASD", "f_n flange midspan"): "+1.35 %",
    ("LRFD", "tau_t flange support"): "-1.34 %", ("LRFD", "f_v flange support"): "-1.20 %",
    ("LRFD", "tau_w support"): "+1.24 %", ("ASD", "tau_w support"): "+1.33 %",
    ("ASD", "rotation midspan (service)"): "+6.20 %",
}
#: ... and those that are within 1 % (measured): tau_w midspan +0.08 / +0.12 %, tau_t web -0.82 / -0.90 %,
#: f_v web -0.62 / -0.62 %, and for ASD tau_t flange -0.76 % and f_v flange -0.68 %


def h6_document():
    """Example H.6 as a model: the unit load case is 1 kip at midspan with a torque of 6 kip in about the
    member axis (the 6 in eccentricity); the combinations scale it to Pu = 15 and Pa = 10 kips.  A and Iy
    are not printed by the example and do not enter (statically determinate bending about the major axis,
    torsion with J and Cw); they are placeholders."""
    L = H6["L"]
    return {
        "formatVersion": "1.1.0", "units": {"force": "kip", "length": "in"}, "conventions": {"verticalAxis": "Z"},
        "nodes": {"a": {"x": 0.0, "y": 0.0, "z": 0.0}, "b": {"x": L, "y": 0.0, "z": 0.0}},
        "supports": {"a": {"dofs": {"ux": "fixed", "uy": "fixed", "uz": "fixed", "rx": "fixed"}},
                     "b": {"dofs": {"uy": "fixed", "uz": "fixed", "rx": "fixed"}}},
        "materials": {"M": {"E": H6["E"], "G": H6["G"]}},
        "sections": {"S": {"type": "properties", "A": 10.0, "Iy": 90.0, "Iz": H6["Ix"], "J": H6["J"],
                           "Cw": H6["Cw"]}},
        "members": {"m": {"i": "a", "j": "b", "section": "S", "material": "M"}},
        "loadCases": {"P": {"loads": [
            {"type": "memberPoint", "member": "m", "direction": "Z", "value": -1.0, "position": 0.5},
            {"type": "memberPoint", "member": "m", "kind": "moment", "direction": "x", "value": -H6["e"],
             "position": 0.5}]}},
        "combinations": {k: {"factors": {"P": v}} for k, v in H6_LOAD.items()},
        "analysis": {"shearDeformation": False, "resultStations": 3, "torsion": "warping"}}


@pytest.fixture(scope="module")
def h6_stations():
    model = build_model(h6_document())
    doc = analyze(model, strict=True).to_document(model)
    return {cid: doc["combinations"][cid]["members"]["m"] for cid in H6_LOAD}


def h6_engine_values(member):
    """The quantities of Tables H.6-1A/B from the engine's stations (kip, in): stations 0 = support,
    1 = just before midspan.  The flexural stresses use the example's own formulas (M / Sx,
    V Q / (I t)) with the engine's M and V; the sums are the example's (flange at midspan: warping +
    bending; flange at the support: St. Venant + warping + flexural shear; web at the support: St. Venant
    + flexural shear)."""
    st = member["stations"]
    s = torsional_stresses_i(st["B"], st["Tsv"], st["Tw"], J=H6["J"], Cw=H6["Cw"], Wno=H6["Wno"], Sw1=H6["Sw1"],
                             tf=H6["tf"], tw=H6["tw"])
    M, V = abs(st["Mz"][1]), abs(st["Vy"][0])
    out = {"sigma_w midspan": s["sigma_w"][1], "tau_w midspan": s["tau_w"][1], "tau_w support": s["tau_w"][0],
           "tau_t web support": s["tau_t_web"][0], "tau_t flange support": s["tau_t_flange"][0],
           "rotation midspan (service)": abs(st["rx"][1])}
    out["f_n flange midspan"] = out["sigma_w midspan"] + M / H6["Sx"]
    out["f_v flange support"] = (out["tau_t flange support"] + out["tau_w support"]
                                 + V * H6["Qf"] / (H6["Ix"] * H6["tf"]))
    out["f_v web support"] = out["tau_t web support"] + V * H6["Qw"] / (H6["Ix"] * H6["tw"])
    return {k: float(v) for k, v in out.items()}


def _h6_cases():
    out = []
    for method, printed in H6_PRINTED.items():
        for what in printed:
            miss = H6_MISSES.get((method, what))
            marks = [pytest.mark.xfail(strict=True, reason=(
                f"Example H.6, {method}, {what}: the engine's value from mechanics end to end differs from the "
                f"printed value by {miss} (policy 1 %). " + H6_DIAGNOSIS + "Tolerance unchanged; this comparison "
                "earns no tier-F credit."))] if miss else []
            out.append(pytest.param(method, what, marks=marks, id=f"{method}-{what}"))
    return out


@pytest.mark.parametrize("method, what", _h6_cases())
def test_design_example_h6_torsional_stresses_from_mechanics_end_to_end(h6_stations, method, what):
    """(i) The engine's warping analysis of the beam of Example H.6, then the stress formulas with the
    section constants the example prints; compared with the printed stress under the 1 % policy."""
    value = h6_engine_values(h6_stations[method])[what]
    assert_printed(value, H6_PRINTED[method][what], f"Example H.6 {method} {what}")


def test_design_example_h6_engine_reproduces_the_statics_and_the_exact_torsion_functions(h6_stations):
    """What the end-to-end run rests on, and the diagnosis of its misses: the engine's M, V and T are the
    example's (Mu = 675 kip in, Vu = 7.50 kips, Tu = 90.0 kip in, half of it to each support), and its
    torsion functions are those of the exact solution, which differ from the chart readings."""
    st = h6_stations["LRFD"]["stations"]
    assert abs(st["Mz"][1]) == pytest.approx(675.0, rel=1e-12) and abs(st["Vy"][0]) == pytest.approx(7.5, rel=1e-12)
    assert abs(st["T"][0]) == pytest.approx(45.0, rel=1e-12)
    T, L, GJ = 90.0, H6["L"], H6["G"] * H6["J"]
    a = math.sqrt(H6["E"] * H6["Cw"] / GJ)
    assert a == pytest.approx(62.1, abs=0.05) and L / a == pytest.approx(2.90, abs=0.005)       # printed 62.1, 2.90
    exact = {"theta mid": abs(st["rx"][1]) * GJ / (T * L), "theta' support": abs(st["psi"][0]) * GJ / T,
             "theta'' mid": abs(st["B"][1]) / (H6["E"] * H6["Cw"]) * GJ * a / T,
             "theta''' mid": abs(st["Tw"][1]) / T, "theta''' support": abs(st["Tw"][0]) / T}
    # closed form of this case (twist held, warping free, torque at midspan; derived in
    # tests/test_oracle_torsion.py): theta(L/2) GJ/(T L) = 1/4 - tanh(kL/2)/(2kL), theta'(0) GJ/T =
    # (1 - 1/cosh(kL/2))/2, theta''(L/2) GJ a/T = tanh(kL/2)/2, theta''' GJ a^2/T = 1/2 and 1/(2 cosh(kL/2))
    z = L / a
    closed = {"theta mid": 0.25 - math.tanh(z / 2) / (2 * z), "theta' support": 0.5 * (1 - 1 / math.cosh(z / 2)),
              "theta'' mid": 0.5 * math.tanh(z / 2), "theta''' mid": 0.5, "theta''' support": 0.5 / math.cosh(z / 2)}
    for k in exact:
        assert exact[k] == pytest.approx(closed[k], rel=1e-10), k
    assert [round(exact[k], 4) for k in ("theta mid", "theta'' mid", "theta' support", "theta''' mid",
                                         "theta''' support")] == [0.0955, 0.4478, 0.2775, 0.5, 0.2225]
    # the chart readings are these values to two figures -- except 0.09 (exact 0.0955 would read 0.10) and
    # 0.44 (exact 0.4478 would read 0.45)
    assert {k: round(v, 2) for k, v in exact.items()} == {**H6_CHART, "theta mid": 0.1, "theta'' mid": 0.45}


@pytest.mark.parametrize("method", ["LRFD", "ASD"])
def test_design_example_h6_torsional_stresses_from_the_printed_torsion_functions(method):
    """(ii) The example's own chart readings give, with a^2 = E Cw / (G J): B = E Cw theta'' = 0.44 T a at
    midspan, Tw = E Cw theta''' = 0.50 T at midspan and 0.22 T at the support, Tsv = G J theta' = 0.28 T
    at the support.  The stress formulas with the printed section constants then reproduce the ten
    printed torsional stresses of Tables H.6-1A and H.6-1B within the 1 % policy."""
    T = H6_LOAD[method] * H6["e"]
    a = math.sqrt(H6["E"] * H6["Cw"] / (H6["G"] * H6["J"]))
    kw = dict(J=H6["J"], Cw=H6["Cw"], Wno=H6["Wno"], Sw1=H6["Sw1"], tf=H6["tf"], tw=H6["tw"])
    mid = torsional_stresses_i(H6_CHART["theta'' mid"] * T * a, 0.0, H6_CHART["theta''' mid"] * T, **kw)
    sup = torsional_stresses_i(0.0, H6_CHART["theta' support"] * T, H6_CHART["theta''' support"] * T, **kw)
    p = H6_PRINTED[method]
    worst = 0.0
    for value, what in ((mid["sigma_w"], "sigma_w midspan"), (mid["tau_w"], "tau_w midspan"),
                        (sup["tau_w"], "tau_w support"), (sup["tau_t_web"], "tau_t web support"),
                        (sup["tau_t_flange"], "tau_t flange support")):
        assert_printed(float(value), p[what], f"Example H.6 {method} {what} from the printed functions")
        worst = max(worst, abs(float(value) / p[what] - 1.0))
    assert worst < 0.005                                 # measured: 0.47 % (LRFD flange), 0.21 % (ASD)
    assert REL_TOL == 0.01


def test_design_example_h6_is_not_in_the_tier_f_registry():
    """These reproductions are evidence prepared for a decision that is with the project owner
    (docs/OPEN_QUESTIONS.md); they earn nothing in the registry, which has no item of Section H3.3."""
    from benchfea.verify.tier_f import coverage_registry
    text = repr(coverage_registry())
    assert not any(key in text for key in ("H3-7", "H3-8", "H3-9", "Sec. H3.3", "H.6"))


# ============================================================================== the shapes database
def test_constants_from_dimensions_against_the_listed_values_of_the_shapes_database(shapes_db):
    """Wno and Sw1 from d, bf, tf against the columns ``Wno`` and ``Sw1`` of the user's shapes database,
    for every W, M, S and HP row.  Only relative differences are formed; no listed value is stored here.

    A distribution, not a verification tolerance (docs/SHAPES_DATABASE.md): measured with the v16.0
    database, Wno within 0.7 % for all four types; Sw1 within 1.1 % for W shapes, 1.9 % for M, 0.6 %
    for S and 1.2 % for HP.  The bounds asserted are these measured maxima rounded up, so that a change of
    the formulas shows."""
    header, rows, _ = shapes.read_sheet(Path(shapes_db))
    col = {name: header.index(name) for name in ("Type", "d", "bf", "tf", "Wno", "Sw1")}     # the US block

    def number(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    worst, count = {}, {}
    for row in rows:
        kind = row[col["Type"]]
        if kind not in shapes.I_TYPES:
            continue
        d, bf, tf, wno, sw1 = (number(row[col[k]]) for k in ("d", "bf", "tf", "Wno", "Sw1"))
        if None in (d, bf, tf, wno, sw1):
            continue
        c = i_torsion_constants(d, bf, tf)
        w = worst.setdefault(kind, [0.0, 0.0])
        w[0], w[1] = max(w[0], abs(c["Wno"] / wno - 1.0)), max(w[1], abs(c["Sw1"] / sw1 - 1.0))
        count[kind] = count.get(kind, 0) + 1
    assert set(worst) == set(shapes.I_TYPES) and count["W"] > 250
    for kind, (dw, ds) in worst.items():
        assert dw < 0.008, (kind, dw)
        assert ds < {"W": 0.011, "M": 0.020, "S": 0.006, "HP": 0.013}[kind], (kind, ds)


def test_design_example_h6_constants_of_the_named_shape_from_its_dimensions(shapes_db):
    """W10x49 by name: Wno and Sw1 from the listed dimensions against the values the example prints
    (23.6 in^2 and 33.0 in^4), and the stresses of the design member computed by
    ``member_torsional_stresses`` against the printed-constant route.  Needs the user's database."""
    doc = h6_document()
    doc["sections"]["S"] = {"type": "standard", "shape": "W10X49"}
    model = build_model(doc)
    res = analyze(model, strict=True)
    out = member_torsional_stresses(model, res.combinations["LRFD"], "m")
    to_in = model.units.from_internal
    wno, sw1 = to_in(out["constants"]["Wno"], "length^2"), to_in(out["constants"]["Sw1"], "length^4")
    assert wno == pytest.approx(H6["Wno"], rel=0.005) and sw1 == pytest.approx(H6["Sw1"], rel=0.005)
    ksi = to_in(1.0, "force/length^2")
    # same analysis with listed J, Cw; the constants from the dimensions move the stresses by under 0.5 %
    assert out["sigma_w"].max() * ksi == pytest.approx(28.53, rel=0.005)


# ============================================================================== the design module
def _design_doc(**kw):
    doc = beam(2, loads=[{"type": "nodal", "node": "N1", "Mx": 2.0e6, "Fz": -2.0e4}], **kw)
    doc["design"] = {"members": {"B": {"members": ["M0", "M1"]}}}
    return doc


def test_design_records_of_a_member_in_torsion_are_the_same_with_uniform_and_with_warping_torsion():
    """An I-member with torsion keeps its H3.3-not-implemented record whichever torsion theory the
    analysis used.  With warping torsion the record says so and lists the computed stresses; it is
    still ``notChecked``, cites no equation of H3.3 and makes the member not pass."""
    out = {}
    for theory in ("uniform", "warping"):
        model = build_model(_design_doc(torsion=theory))
        res = analyze(model, strict=True)
        out[theory] = (model, res, design.check(model, res).members["B"])
    for theory, (model, res, member) in out.items():
        c = next(c for c in member.checks if c.name == "torsion")
        assert c.status == "notChecked" and c.clause == "AISC 360-22 H3.3 (not implemented)"
        assert c.ratio is None and c.capacity is None and c.passed is None
        assert member.passed is False and member.status == "incomplete"
        assert "OUTSIDE THE IMPLEMENTED SCOPE" in c.reason and "none of the three limit states is checked" in c.reason
        assert ("uniform St. Venant torsion only" in c.reason) == (theory == "uniform")
        assert ("warping torsion" in c.reason) == (theory == "warping")
        computed = [k for k in (c.details or {}) if "computed, not checked" in k]
        assert len(computed) == (4 if theory == "warping" else 0)
    # the stresses listed are those of the stress functions at the stations
    model, res, member = out["warping"]
    c = next(c for c in member.checks if c.name == "torsion")
    st = member_torsional_stresses(model, res.combinations["C"], "B")
    key = "warping normal stress at the flange tips, largest over the stations (computed, not checked)"
    assert c.details[key][0] == pytest.approx(float(st["sigma_w"].max()), rel=1e-14) and st["sigma_w"].max() > 1.0
    # ... and no other check of the member changed its kind: same names, same statuses
    names = [sorted((c.name, c.status) for c in m.checks) for _, _, m in out.values()]
    assert names[0] == names[1]


def test_design_member_with_a_bimoment_but_no_net_torque_is_not_checked():
    """Three collinear members, torque at the first joint, twist held at the left support and at the
    SECOND joint: the last member carries no torque, but warping is continuous into it, so it has a
    bimoment and equal and opposite St. Venant and warping torques.  The screening rule looks at the
    larger of the torsional moment and the St. Venant torque, so the member is ``notChecked``; a rule on
    the torsional moment alone would have left it without any torsion record."""
    doc = beam(3, loads=[{"type": "nodal", "node": "N1", "Mx": 2.0e6}],
               supports={"N0": {"type": "fixed"}, "N2": {"type": "fixed"}, "N3": {"dofs": {"uy": "fixed", "uz": "fixed"}}})
    doc["design"] = {"members": {"last": {"members": ["M2"]}}}
    model = build_model(doc)
    res = analyze(model, strict=True)
    mr = res.combinations["C"].members["M2"]
    scale = float(np.abs(res.combinations["C"].members["M0"].forces[:, 3]).max())
    assert float(np.abs(mr.forces[:, 3]).max()) < 1e-9 * scale                    # no net torque
    assert float(np.abs(mr.torsion.Tsv).max()) > 1e-3 * scale                    # but torsion in the member
    assert np.allclose(mr.torsion.Tsv, -mr.torsion.Tw, atol=1e-9 * scale)
    member = design.check(model, res).members["last"]
    c = next(c for c in member.checks if c.name == "torsion")
    assert c.status == "notChecked" and member.passed is False and c.demand > 1e-3 * scale
    assert c.inputs["T"][2].endswith("St. Venant part of the torque)")
    assert c.details["torsional moment T"][0] < 1e-9 * scale
    # with uniform torsion the same member has no torsion at all and no torsion record
    d2 = copy.deepcopy(doc)
    d2["analysis"]["torsion"] = "uniform"
    m2 = build_model(d2)
    member2 = design.check(m2, analyze(m2, strict=True)).members["last"]
    assert not [c for c in member2.checks if c.name.startswith("torsion")]


def test_stress_functions_return_none_without_a_warping_record():
    model = build_model(_design_doc(torsion="uniform"))
    res = analyze(model, strict=True)
    assert member_torsional_stresses(model, res.combinations["C"], "B") is None
    demands = design.member_demands(model, res, "B")
    assert "torsion" not in demands["C"].extra and "torsionStresses" not in demands["C"].extra
