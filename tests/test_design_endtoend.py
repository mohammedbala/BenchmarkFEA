"""AISC Design Examples v16.0, Chapters D to H, END TO END with the member given by its standard shape name.

Every test builds an input document whose section is ``{"type": "standard", "shape": <designation>}``, lets
the model loader read the shape from the USER'S shapes database, analyses the member with the engine's
solver under the loads the example states and runs ``benchfea.design.check``.  The values the example
prints are compared under the single tolerance policy of the Design Examples tests
(``design_examples.assert_printed``, 1 % of a printed value; it is not changed here and not adjusted per
case).  See ``tests/design_examples/endtoend.py`` for the member model and
``aisc_design_examples_v16_endtoend.json`` for the records (example number, pages, inputs, printed values).

THESE TESTS NEED THE AISC SHAPES DATABASE v16.0, which is not part of the repository; without it every
test here is skipped with the reason (fixture ``shapes_db``).  The older tests of the same examples
(``test_design_*.py``, section properties as printed by the example) do not need it.

Conventions
* A strength the example took from a table of the AISC Manual (not opened) is used as a value printed BY
  THE DESIGN EXAMPLES for the stated member; where the example read the table at a rounded length the
  engine is evaluated at that length (as in the existing tests of Examples E.4A / E.4B).
* "Continuously braced": the input format has no such value (Lb must be positive); ``Lb = 1 in.`` is
  given.  Any Lb not larger than Lp gives the same strength.
* An example that gives only end shears: the span of the model is arbitrary and a uniform load producing
  that end shear is applied.
* A value that discriminates between two limit states by less than the tolerance is additionally required
  to agree to the three significant figures the example prints (``_same_3sf``); this is an extra
  condition on top of the policy, not a replacement.
"""
import math

import pytest

from benchfea.design.aisc360_22 import d_tension as dt, e_compression as ec, f_flexure as ff, g_shear as gs, \
    h_combined as hc
from design_examples.endtoend import FT, assert_printed, example, run

pytest.importorskip("benchfea.solve")
pytestmark = pytest.mark.usefixtures("shapes_db")

METHODS = ("LRFD", "ASD")
CONTINUOUS = {"Lb": 1.0}                     # see "Conventions"
DATABASE = "AISC Shapes Database v16.0 (user-supplied file)"


def _same_3sf(value, printed):
    """``value`` rounds to the printed three significant figures."""
    digits = 2 - int(math.floor(math.log10(abs(printed))))
    return round(value, digits) == pytest.approx(printed, rel=1e-12)


def _cap(r, c, printed, what, per_ft=False):
    assert c.status == "ok", f"{what}: {c.status} {c.reason}"
    assert_printed(r.capacity(c) / (FT if per_ft else 1.0), printed, what)


def _nom(r, c, printed, what, per_ft=False):
    assert_printed(r.nominal(c) / (FT if per_ft else 1.0), printed, what)


def _listed(r, c, name):
    """The input ``name`` of the check comes from the user's database (not from the example)."""
    value, source = r.input(c, name)
    assert DATABASE in source and "tabulated" in source, f"{name}: {source}"
    return value


def _uniform(x, method, key="w_major"):
    g = x["inputs"]
    return {key: g["wu_kip_per_ft" if method == "LRFD" else "wa_kip_per_ft"] / FT}


def _bracing(points):
    return {"bracing": {"topFlange": list(points), "bottomFlange": list(points)}}


def _governing(r, names):
    """The check with the smallest available strength among ``names`` that the engine produced."""
    checks = [c for c in r.member.checks if c.name in names and c.status == "ok"]
    assert checks
    return min(checks, key=lambda c: c.capacity)


MAJOR = (ff.NAME_Y["x"], ff.NAME_FLB["x"], ff.NAME_WLB["x"], ff.NAME_LTB)


# ============================================================================== Chapter D
@pytest.mark.parametrize("eid", ["D.1", "D.4", "D.5"])
def test_chapter_d_tension_members(eid):
    """Examples D.1 (W8x21, D-2..D-4), D.4 (HSS6x4x3/8, D-11..D-13), D.5 (HSS6.000x0.500, D-14..D-16):
    Eq. D2-1, D2-2, D3-1 and the L/r of the D1 User Note.  An and U come from the connection (inputs)."""
    x = example(eid)
    g, p = x["inputs"], x["printed"]
    out = {}
    for method, key in (("LRFD", "Pu"), ("ASD", "Pa")):
        out[method] = r = run(x["shape"], g["L_ft"] * FT, Fy=x["Fy"], Fu=x["Fu"], method=method,
                              loads={"axial": g[key]}, design={"An": g["An"], "U": g["U"]})
        assert r.demand(r.check(dt.NAME_YIELD)) == pytest.approx(g[key], rel=1e-9)
    lrfd, asd = out["LRFD"], out["ASD"]
    y, rup = lrfd.check(dt.NAME_YIELD), lrfd.check(dt.NAME_RUPTURE)
    _listed(lrfd, y, "Ag")
    _cap(lrfd, y, p["yield_phiPn"], f"{eid} yielding phi Pn")
    _cap(asd, asd.check(dt.NAME_YIELD), p["yield_Pn_over_Omega"], f"{eid} yielding Pn/Omega")
    assert_printed(lrfd.detail(rup, "Ae = An U"), p["Ae"], f"{eid} Ae")
    _nom(lrfd, rup, p["rupture_Pn"], f"{eid} rupture Pn")
    _cap(lrfd, rup, p["rupture_phiPn"], f"{eid} rupture phi Pn")
    _cap(asd, asd.check(dt.NAME_RUPTURE), p["rupture_Pn_over_Omega"], f"{eid} rupture Pn/Omega")
    sl = lrfd.check(dt.NAME_SLENDER)
    assert_printed(sl.demand, p["L_over_r"], f"{eid} L/r")
    assert sl.advisory and sl.passed and y.passed and rup.passed


# ============================================================================== Chapter E
def _column(x, method, length_ft, design=None, key=None):
    g = x["inputs"]
    load = g.get(key or ("Pu" if method == "LRFD" else "Pa"), 100.0)       # an example without loads: 100 kips
    return run(x["shape"], length_ft * FT, Fy=x["Fy"], method=method, loads={"axial": -load}, design=design)


def _classification(r, c, p, flange="flange", web="web"):
    for part, lam, lim in ((flange, "bf_2tf", "flange_lambda_r"), (web, "h_tw", "web_lambda_r")):
        assert_printed(r.detail(c, f"lambda {part}"), p[lam], f"lambda {part}")
        assert_printed(r.detail(c, f"lambda_r {part} ("), p[lim], f"lambda_r {part}")


def test_e1a_e1c_w14x132_pinned_column():
    """Examples E.1A (E-4, E-5: 893 / 594 kips, a Manual Table 4-1a value) and E.1C (E-8, E-9: 892 / 598 kips
    from interpolated Manual Table 4-14 stresses): W14x132, Lc = 30 ft about both axes, Eq. E3-2 / E3-4."""
    a, cx = example("E.1A"), example("E.1C")
    p = cx["printed"]
    for method, key in (("LRFD", "phiPn"), ("ASD", "Pn_over_Omega")):
        r = _column(cx, method, cx["inputs"]["L_ft"])
        c = r.check(ec.NAME_FB["y"])
        assert r.member.governing is not None and _governing(r, tuple(ec.NAME_FB.values())) is c
        assert r.detail(c, "Fn equation") == "E3-2" and "Eq. E3-2" in c.clause
        _cap(r, c, a["printed"][key], f"E.1A {method}")
        _cap(r, c, p[key], f"E.1C {method}")
        assert c.passed and r.demand(c) == pytest.approx(cx["inputs"]["Pu" if method == "LRFD" else "Pa"], rel=1e-9)
    _classification(r, c, p)
    assert r.detail(c, "class flange") == r.detail(c, "class web") == "nonslender"
    assert_printed(r.detail(c, "Lcy/ry"), p["Lcy_over_ry"], "E.1C Lcy/ry")
    _listed(r, c, "ry"), _listed(r, c, "Ag")


def test_e1b_e1d_w14x90_braced_at_midheight():
    """Example E.1D (E-10..E-12): W14x90, Lcx = 30 ft, Lcy = Lcz = 15 ft; Fe (Eq. E3-4), Fn (E3-2), Pn, 927 /
    617 kips, x-axis governing.  Example E.1B (E-6, E-7) prints for the SAME member the Manual Table 4-1a
    entry at a minor-axis length of 19 ft (903 / 601 kips; the example rounds 30/1.66 = 18.1 ft up): the
    engine is evaluated at that entry as well."""
    b, d = example("E.1B"), example("E.1D")
    g, p = d["inputs"], d["printed"]
    brace = {"bracing": {"minor": g["brace_minor_and_torsion_at"], "torsion": g["brace_minor_and_torsion_at"]}}
    for method, key in (("LRFD", "phiPn"), ("ASD", "Pn_over_Omega")):
        r = _column(d, method, g["L_ft"], brace)
        c = r.check(ec.NAME_FB["x"])
        assert _governing(r, tuple(ec.NAME_FB.values())) is c                 # "x-x buckling controls"
        _cap(r, c, p[key], f"E.1D {method}")
        # E.1B: the table entry
        t = _column(b, method, g["L_ft"], {"Ly": b["inputs"]["Lc_table_ft"] * FT, "Lz": b["inputs"]["Lc_table_ft"] * FT})
        ty = t.check(ec.NAME_FB["y"])
        assert _governing(t, tuple(ec.NAME_FB.values())) is ty
        _cap(t, ty, b["printed"][key], f"E.1B {method} at the table entry Lc = 19 ft")
        assert r.capacity(c) > t.capacity(ty)                                  # the table reading is conservative
    _classification(r, c, p)
    y = r.check(ec.NAME_FB["y"])
    assert_printed(r.detail(c, "Lcx/rx"), p["Lcx_over_rx"], "Lcx/rx")
    assert_printed(r.detail(y, "Lcy/ry"), p["Lcy_over_ry"], "Lcy/ry")
    assert_printed(r.detail(c, "Fe"), p["Fe"], "Fe")
    assert_printed(r.detail(c, "Fn"), p["Fn"], "Fn")
    _nom(r, c, p["Pn"], "Pn")
    rx, ry = _listed(r, c, "rx"), _listed(r, y, "ry")
    assert_printed(rx / ry, b["printed"]["rx_over_ry"], "E.1B rx/ry")
    assert_printed(g["L_ft"] / (rx / ry), b["printed"]["Lcy_eq_ft"], "E.1B equivalent Lcy")
    assert "not evaluated" in r.detail(c, "torsional buckling")               # Lcz = 15 ft: E4 is no limit state


@pytest.mark.parametrize("case", ["a", "b", "c"])
def test_e1e_w16x31_slender_web(case):
    """Example E.1E (E-13..E-19): W16x31, Lc = 5, 10, 15 ft: slender web, Eq. E7-1..E7-3, E7-5 for case a."""
    x = example("E.1E")
    p, q = x["printed"], x["printed"][case]
    L = x["inputs"]["cases"][case]
    out = {m: _column(x, m, L) for m in METHODS}
    r = out["LRFD"]
    c = r.check(ec.NAME_FB["y"])
    assert _governing(r, tuple(ec.NAME_FB.values())) is c
    _classification(r, c, p)
    assert r.detail(c, "class web") == "slender" and r.detail(c, "class flange") == "nonslender"
    assert_printed(r.detail(c, "Lcy/ry"), q["Lc_over_r"], "Lc/r")
    assert_printed(r.detail(c, "Fe"), q["Fe"], "Fe")
    assert_printed(r.detail(c, "Fn"), q["Fn"], "Fn")
    assert_printed(r.detail(c, "lambda_r sqrt(Fy/Fn) web"), q["gate"], "lambda_r sqrt(Fy/Fn)")
    assert_printed(r.detail(c, "Ae = Ag"), q["Ae"], "Ae")
    if case == "a":
        assert "E7-3" in c.clause and "E7-5" in c.clause
        assert_printed(r.detail(c, "Fel web"), q["Fel"], "Fel")
        assert_printed(r.detail(c, "be web"), q["he"], "he")
    else:
        assert "E7-3" not in c.clause                                          # the web is fully effective
    _nom(r, c, q["Pn"], "Pn")
    _cap(r, c, q["phiPn"], "phi Pn")
    _cap(out["ASD"], out["ASD"].check(ec.NAME_FB["y"]), q["Pn_over_Omega"], "Pn/Omega")


def test_e4a_e4b_w14x82_moment_frame_column():
    """Examples E.4A (E-30..E-33) and E.4B (E-34, E-35): W14x82, L = 14 ft.  K from the alignment chart is a
    design variable.  E.4B: Lcx = 2.0 x 14 = 28 ft, 861 / 573 kips (major axis; the y-axis is continuously
    supported in the example).  E.4A: the printed 940 / 626 kips are the Manual Table 4-1a entry at
    Lc = 9 ft about the y-axis, so the engine is compared at that length; at the actual Lcx = 21 ft the
    equation gives more (the example calls its reading conservative)."""
    a, b = example("E.4A"), example("E.4B")
    for method, key in (("LRFD", "phiPn"), ("ASD", "Pn_over_Omega")):
        r = _column(b, method, b["inputs"]["L_ft"], {"Kx": b["inputs"]["K"]})
        c = r.check(ec.NAME_FB["x"])
        assert_printed(r.detail(c, "Lcx = Kx Lx") / FT, b["printed"]["Lcx_ft"], "E.4B Lcx")
        _cap(r, c, b["printed"][key], f"E.4B {method}")
        t = _column(a, method, a["inputs"]["L_ft"], {"Ly": a["inputs"]["Lc_table_ft"] * FT, "Lz": a["inputs"]["Lc_table_ft"] * FT})
        ty = t.check(ec.NAME_FB["y"])
        _cap(t, ty, a["printed"][key], f"E.4A {method} at the table entry Lc = 9 ft")
        actual = _column(a, method, a["inputs"]["L_ft"], {"Kx": a["inputs"]["K_upper"]})
        cx = actual.check(ec.NAME_FB["x"])
        assert_printed(actual.detail(cx, "Lcx = Kx Lx") / FT, a["printed"]["Lcx_upper_ft"], "E.4A Lcx")
        assert actual.capacity(cx) > a["printed"][key] and actual.capacity(cx) > t.capacity(ty)


def test_e9_hss12x10_nonslender():
    """Example E.9 (E-59..E-61): HSS12x10x3/8, 20 ft, fixed base and pinned top (K = 0.8): Eq. E3-2, E3-4."""
    x = example("E.9")
    g, p = x["inputs"], x["printed"]
    out = {m: _column(x, m, g["L_ft"], {"Kx": g["K"], "Ky": g["K"], "Kz": g["K"]}) for m in METHODS}
    r = out["LRFD"]
    c = r.check(ec.NAME_FB["y"])
    assert _governing(r, tuple(ec.NAME_FB.values())) is c
    assert_printed(r.detail(c, "lambda wall (depth)"), p["h_t"], "h/t")
    assert_printed(r.detail(c, "lambda wall (width)"), p["b_t"], "b/t")
    assert_printed(r.detail(c, "lambda_r wall (depth)"), p["lambda_r"], "lambda_r")
    assert_printed(r.detail(c, "Lcy/ry"), p["Lcy_over_ry"], "Lcy/ry")
    assert_printed(r.detail(c, "Fe"), p["Fe"], "Fe")
    assert_printed(r.detail(c, "Fn"), p["Fn"], "Fn")
    _nom(r, c, p["Pn"], "Pn")
    _cap(r, c, p["phiPn"], "phi Pn")
    _cap(out["ASD"], out["ASD"].check(ec.NAME_FB["y"]), p["Pn_over_Omega"], "Pn/Omega")
    assert c.passed and out["ASD"].check(ec.NAME_FB["y"]).passed


@pytest.mark.parametrize("case", ["18", "24", "40"])
def test_e10_hss12x8_slender_walls(case):
    """Example E.10 (E-62..E-66): HSS12x8x3/16, Lc = 18, 24, 40 ft (pinned): effective widths of the slender
    walls, Eq. E7-1..E7-3, E7-5 with Table E7.1 case (b)."""
    x = example("E.10")
    p, q = x["printed"], x["printed"][case]
    out = {m: _column(x, m, x["inputs"]["cases"][case]) for m in METHODS}
    r = out["LRFD"]
    c = r.check(ec.NAME_FB["y"])
    assert _governing(r, tuple(ec.NAME_FB.values())) is c
    assert_printed(r.detail(c, "lambda wall (depth)"), p["h_t"], "h/t")
    assert_printed(r.detail(c, "lambda wall (width)"), p["b_t"], "b/t")
    assert_printed(r.detail(c, "lambda_r wall (depth)"), p["lambda_r"], "lambda_r")
    assert_printed(r.detail(c, "Fn"), q["Fn"], "Fn")
    assert_printed(r.detail(c, "lambda_r sqrt(Fy/Fn) wall (depth)"), q["gate"], "lambda_r sqrt(Fy/Fn)")
    for key, detail in (("Lc_over_r", "Lcy/ry"), ("Fe", "Fe"), ("Fel_wide", "Fel wall (depth)"), ("he", "be wall (depth)"),
                        ("Fel_narrow", "Fel wall (width)"), ("be", "be wall (width)"), ("Ae", "Ae = Ag")):
        if key in q:
            assert_printed(r.detail(c, detail), q[key], f"E.10 {case} ft: {key}")
    _nom(r, c, q["Pn"], "Pn")
    _cap(r, c, q["phiPn"], "phi Pn")
    _cap(out["ASD"], out["ASD"].check(ec.NAME_FB["y"]), q["Pn_over_Omega"], "Pn/Omega")


def test_e11_pipe10_std():
    """Example E.11 (E-67..E-69): Pipe 10 Std., 30 ft, braced at midheight in the y-direction: Lc/r = 97.8
    about the unbraced axis, Eq. E3-2, E3-4, Table B4.1a Case 9."""
    x = example("E.11")
    g, p = x["inputs"], x["printed"]
    out = {m: _column(x, m, g["L_ft"], {"bracing": {"minor": g["brace_minor_at"]}}) for m in METHODS}
    r = out["LRFD"]
    c = r.check(ec.NAME_FB["x"])
    assert _governing(r, tuple(ec.NAME_FB.values())) is c
    assert_printed(r.detail(c, "lambda wall"), p["D_t"], "D/t")
    assert_printed(r.detail(c, "lambda_r wall"), p["lambda_r"], "lambda_r")
    assert_printed(r.detail(c, "Lcx/rx"), p["Lc_over_r"], "Lc/r")
    assert_printed(r.detail(c, "Fe"), p["Fe"], "Fe")
    assert_printed(r.detail(c, "Fn"), p["Fn"], "Fn")
    _nom(r, c, p["Pn"], "Pn")
    _cap(r, c, p["phiPn"], "phi Pn")
    _cap(out["ASD"], out["ASD"].check(ec.NAME_FB["x"]), p["Pn_over_Omega"], "Pn/Omega")
    assert c.passed


# ============================================================================== Chapter F
def _beam(x, method, design, **kw):
    g = x["inputs"]
    return run(x["shape"], g["span_ft"] * FT, Fy=x["Fy"], method=method, loads=_uniform(x, method), design=design, **kw)


def _required_moment(r, c, x, method):
    assert_printed(r.demand(c) / FT, x["inputs"]["Mu_kipft" if method == "LRFD" else "Ma_kipft"], "required moment from the load")


def test_f1_1_w18x50_continuously_braced():
    """Examples F.1-1A (F-6, F-7: 379 / 252 kip-ft from Manual Table 3-2) and F.1-1B (F-8: Mn = Mp = Fy Zx,
    Eq. F2-1): W18x50, 35 ft, uniform load, continuously braced."""
    a, b = example("F.1-1A"), example("F.1-1B")
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        r = _beam(b, method, CONTINUOUS)
        c = r.check(ff.NAME_Y["x"])
        assert ff.NAME_LTB not in r.names() and "does not apply" in r.detail(c, "LTB")
        assert r.detail(c, "class flange") == r.detail(c, "class web") == "compact"      # "the section is compact"
        _required_moment(r, c, b, method)
        _cap(r, c, a["printed"][key], f"F.1-1A {method}", per_ft=True)
        _cap(r, c, b["printed"][key], f"F.1-1B {method}", per_ft=True)
        assert c.passed
    _nom(r, c, b["printed"]["Mn_kipin"], "Mn")
    _nom(r, c, b["printed"]["Mn_kipft"], "Mn", per_ft=True)
    _listed(r, c, "Zx")


def test_f1_2_w18x50_braced_at_third_points():
    """Example F.1-2B (F-10, F-11): inelastic LTB (Eq. F2-2) of the centre segment with Cb from the moment
    diagram, Lp (F2-5), Lr (F2-6) with the LISTED rts.  Example F.1-2A (F-9) reads the same strength from a
    Manual chart with Cb neglected (302 / 201 kip-ft, printed as approximate)."""
    a, b = example("F.1-2A"), example("F.1-2B")
    p = b["printed"]
    brace = _bracing(b["inputs"]["brace_at"])
    out = {m: _beam(b, m, brace) for m in METHODS}
    r = out["LRFD"]
    c = r.check(ff.NAME_LTB)
    assert "Eq. F2-2" in c.clause and "F2-7" not in c.clause                  # rts is the listed value
    assert_printed(_listed(r, c, "rts"), p["rts"], "listed rts")
    _required_moment(r, c, b, "LRFD")
    assert_printed(r.input(c, "Cb")[0], p["Cb_center"], "Cb, centre segment")
    assert_printed(r.input(c, "Lb")[0] / FT, p["Lb_ft"], "Lb")
    assert_printed(r.detail(c, "Lp"), p["Lp_in"], "Lp")
    assert_printed(r.detail(c, "Lr"), p["Lr_in"], "Lr")
    assert "Cb = 1.46" in r.detail(c, "all segments") and _same_3sf(1.46, p["Cb_end"])
    _nom(r, c, p["Mn_kipin"], "Mn")
    _nom(r, c, p["Mn_kipft"], "Mn", per_ft=True)
    _cap(r, c, p["phiMn_kipft"], "phi Mn", per_ft=True)
    _cap(out["ASD"], out["ASD"].check(ff.NAME_LTB), p["Mn_over_Omega_kipft"], "Mn/Omega", per_ft=True)
    _required_moment(out["ASD"], out["ASD"].check(ff.NAME_LTB), b, "ASD")
    assert c.passed and out["ASD"].check(ff.NAME_LTB).passed
    # F.1-2A: Cb = 1.0 as the example assumes
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        t = _beam(a, method, dict(brace, Cb=a["inputs"]["Cb"]))
        _cap(t, t.check(ff.NAME_LTB), a["printed"][key], f"F.1-2A {method}", per_ft=True)
        assert_printed(t.input(t.check(ff.NAME_LTB), "Lb")[0] / FT, a["printed"]["Lb_ft"], "Lb")


def test_f1_3_w18x50_braced_at_midspan():
    """Example F.1-3B (F-14, F-15): elastic LTB, Eq. F2-3 / F2-4 with the LISTED rts, Cb = 1.30 from the
    diagram.  Example F.1-3A (F-12, F-13): Manual chart value for Cb = 1.0 (222 / 148 kip-ft, approximate),
    times Cb = 1.30 (289 / 192 kip-ft)."""
    a, b = example("F.1-3A"), example("F.1-3B")
    p = b["printed"]
    brace = _bracing(b["inputs"]["brace_at"])
    out = {m: _beam(b, m, brace) for m in METHODS}
    r = out["LRFD"]
    c = r.check(ff.NAME_LTB)
    assert "Eq. F2-3, F2-4" in c.clause and "F2-7" not in c.clause
    assert_printed(_listed(r, c, "rts"), p["rts"], "listed rts")
    assert_printed(r.input(c, "Cb")[0], p["Cb"], "Cb")
    assert_printed(r.input(c, "Lb")[0] / FT, p["Lb_ft"], "Lb")
    assert_printed(r.detail(c, "Lp") / FT, p["Lp_ft"], "Lp")
    assert_printed(r.detail(c, "Lr") / FT, p["Lr_ft"], "Lr")
    assert_printed(r.detail(c, "Fcr"), p["Fcr"], "Fcr")
    _nom(r, c, p["Mn_kipin"], "Mn")
    _nom(r, c, p["Mn_kipft"], "Mn", per_ft=True)
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        _cap(out[method], out[method].check(ff.NAME_LTB), p[key], f"F.1-3B {method}", per_ft=True)
        _cap(out[method], out[method].check(ff.NAME_LTB), a["printed"][key], f"F.1-3A {method} with Cb", per_ft=True)
        t = _beam(a, method, dict(brace, Cb=1.0))
        _cap(t, t.check(ff.NAME_LTB), a["printed"]["Cb1_" + key], f"F.1-3A {method} for Cb = 1.0", per_ft=True)
    assert_printed(r.input(c, "Cb")[0], a["printed"]["Cb"], "F.1-3A Cb")


@pytest.mark.parametrize("eid, brace_key", [("F.1-2B", "third points"), ("F.1-3B", "midspan")])
def test_f1_ltb_with_rts_computed_by_eq_f2_7_from_the_listed_iy_cw_sx(eid, brace_key, shapes_db):
    """Examples F.1-2B and F.1-3B once more, with r_ts COMPUTED BY THE ENGINE from Eq. F2-7 instead of taken
    as listed -- the way the engine works for every section that is not a named shape.

    The section is the same named shape; the input file repeats the listed warping constant as an
    ``overrides`` value (read from the user's database here, at run time).  The engine then treats the
    listed r_ts as no longer belonging to the section and evaluates r_ts = sqrt(sqrt(Iy Cw)/Sx) from the
    listed Iy, Cw, Sx.  The check cites Eq. F2-7, and its r_ts, Lr, Fcr and strengths are compared with the
    values the example prints (r_ts = 1.98 in. is printed in Example F.1-2B)."""
    from benchfea import shapes
    x = example(eid)
    p = x["printed"]
    cw = shapes.lookup(x["shape"], "in").Cw                                   # in.^6, the listed value
    out = {m: _beam(x, m, _bracing(x["inputs"]["brace_at"]), overrides={"Cw": cw}) for m in METHODS}
    r = out["LRFD"]
    c = r.check(ff.NAME_LTB)
    assert "F2-7" in c.clause and "rts" not in c.inputs
    assert any("listed rts" in w and "not used" in w for w in r.member.warnings)
    rts = r.detail(c, "rts (Eq. F2-7)")
    assert_printed(rts, p["rts"], "rts by Eq. F2-7")
    assert _same_3sf(rts, p["rts"])
    if eid == "F.1-2B":
        assert_printed(r.detail(c, "Lr"), p["Lr_in"], "Lr")
        assert_printed(r.detail(c, "Lp"), p["Lp_in"], "Lp")
    else:
        assert_printed(r.detail(c, "Lr") / FT, p["Lr_ft"], "Lr")
        assert_printed(r.detail(c, "Fcr"), p["Fcr"], "Fcr")
        assert _same_3sf(r.detail(c, "Fcr"), p["Fcr"])
    _nom(r, c, p["Mn_kipin"], "Mn")
    _cap(r, c, p["phiMn_kipft"], "phi Mn", per_ft=True)
    _cap(out["ASD"], out["ASD"].check(ff.NAME_LTB), p["Mn_over_Omega_kipft"], "Mn/Omega", per_ft=True)
    # the two routes (listed rts, Eq. F2-7) agree within the rounding of the listed rts
    listed = _beam(x, "LRFD", _bracing(x["inputs"]["brace_at"]))
    assert r.nominal(c) == pytest.approx(listed.nominal(listed.check(ff.NAME_LTB)), rel=5e-3)


@pytest.mark.parametrize("eid", ["F.1-2B", pytest.param("F.1-3B", marks=pytest.mark.xfail(strict=True, reason=(
    "Example F.1-3B with the engine's parametric section formulas: r_ts, Lr, Fcr (-0.98 %), Mn (-0.85 %) and "
    "phi Mn (-0.87 %) are inside the 1 % policy, Mn/Omega is not: 1.05 % below the printed 192 kip-ft.  Diagnosis: the thin-wall torsion constant of the parametric I-shape (fillets ignored) is "
    "smaller than the listed J, which lowers Fcr of Eq. F2-4 by about 1 %, and the example prints "
    "320 kip-ft / 1.67 = 191.6 as 192.  With the listed properties the same example passes "
    "(test_f1_3_w18x50_braced_at_midspan).  The tolerance is not adjusted.")))])
def test_f1_ltb_with_a_parametric_i_section_of_the_listed_dimensions(eid, shapes_db):
    """Examples F.1-2B and F.1-3B a third time, now with NO listed property at all: the section is a
    parametric ``{"type": "I"}`` with the listed dimensions d, bf, tf, tw of the shape and the fillet radius
    r = kdes - tf (read from the user's database here, at run time).  A, Zx, Sx, Iy, the thin-wall J and Cw,
    r_ts by Eq. F2-7 and ho = d - tf are then all computed by the engine's own section formulas -- exactly
    the situation of the generated benchmark models, which have no shape names.

    This is ONE shape (W18x50).  F.1-2B (inelastic LTB) is inside the 1 % policy of every printed value
    (Mn +0.5 %).  F.1-3B (elastic LTB, where the torsion constant matters most) is NOT in one of its values
    and is recorded as an expected failure with the diagnosis.  Neither is a statement about other
    proportions (docs/SHAPES_DATABASE.md section 6 gives the spread of the formulas over all W shapes)."""
    from benchfea import shapes
    from design_examples.endtoend import Run, model_data
    x = example(eid)
    p = x["printed"]
    dims = shapes.lookup(x["shape"], "in").dims
    out = {}
    for method in METHODS:
        data = model_data(x["shape"], x["inputs"]["span_ft"] * FT, Fy=x["Fy"], method=method, loads=_uniform(x, method),
                          design=_bracing(x["inputs"]["brace_at"]))
        data["sections"]["sec"] = {"type": "I", "d": dims["d"], "bf": dims["bf"], "tf": dims["tf"], "tw": dims["tw"],
                                   "r": dims["k"] - dims["tf"]}
        out[method] = Run(data)
    r = out["LRFD"]
    c = r.check(ff.NAME_LTB)
    assert "F2-7" in c.clause and "tabulated" not in " ".join(str(v[2]) for v in c.inputs.values())
    assert_printed(r.detail(c, "rts (Eq. F2-7)"), p["rts"], "rts by Eq. F2-7, parametric section")
    if eid == "F.1-2B":
        assert_printed(r.detail(c, "Lp"), p["Lp_in"], "Lp")
        assert_printed(r.detail(c, "Lr"), p["Lr_in"], "Lr")
    else:
        assert_printed(r.detail(c, "Lr") / FT, p["Lr_ft"], "Lr")
        assert_printed(r.detail(c, "Fcr"), p["Fcr"], "Fcr")
    _nom(r, c, p["Mn_kipin"], "Mn")
    _cap(r, c, p["phiMn_kipft"], "phi Mn", per_ft=True)
    _cap(out["ASD"], out["ASD"].check(ff.NAME_LTB), p["Mn_over_Omega_kipft"], "Mn/Omega", per_ft=True)


def _f3_loads(x, method):
    g = x["inputs"]
    w, pt = (("wu_kip_per_ft", "Pu_third_points") if method == "LRFD" else ("wa_kip_per_ft", "Pa_third_points"))
    return {"w_major": g[w] / FT, "points_major": [(1 / 3, g[pt]), (2 / 3, g[pt])]}


def test_f3_w21x48_noncompact_flange_and_deflection():
    """Examples F.3A (F-22, F-23: 398 / 265 kip-ft from Manual Table 3-2, deflection 2.64 in.) and F.3B (F-24,
    F-25: flange local buckling, Eq. F3-1): W21x48, 40 ft, uniform dead load and live loads at the third
    points, continuously braced.  The example states no deflection limit: L/240 is given only so that the
    engine reports the deflection; the limit is not compared."""
    a, b = example("F.3A"), example("F.3B")
    g, p = b["inputs"], b["printed"]
    service = {"w_major": g["service_w_kip_per_ft"] / FT,
               "points_major": [(1 / 3, g["service_P_third_points"]), (2 / 3, g["service_P_third_points"])]}
    design = dict(CONTINUOUS, deflectionLimits=[{"spanRatio": 240, "direction": "y"}])
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        r = run(b["shape"], g["span_ft"] * FT, Fy=b["Fy"], method=method, loads=_f3_loads(b, method), design=design,
                service=service)
        c = r.check(ff.NAME_FLB["x"])
        assert _governing(r, MAJOR) is c and "Eq. F3-1" in c.clause and ff.NAME_LTB not in r.names()
        _required_moment(r, c, b, method)
        _cap(r, c, p[key], f"F.3B {method}", per_ft=True)
        _cap(r, c, a["printed"][key], f"F.3A {method}", per_ft=True)
        assert _same_3sf(r.capacity(c) / FT, p[key])                           # yielding alone would give 401 / 267
        assert c.passed
    assert_printed(r.detail(c, "lambda flange"), p["bf_2tf"], "bf/2tf")
    assert_printed(r.detail(c, "lambda_p flange"), p["lambda_pf"], "lambda_pf")
    assert_printed(r.detail(c, "lambda_r flange"), p["lambda_rf"], "lambda_rf")
    assert r.detail(c, "class flange") == "noncompact" and r.detail(c, "class web") == "compact"
    assert_printed(r.detail(c, "Mp = Fy Zx"), p["Mp_kipin"], "Mp")
    _nom(r, c, p["Mn_kipin"], "Mn")
    _nom(r, c, p["Mn_kipft"], "Mn", per_ft=True)
    defl = [c for c in r.member.checks if c.name.startswith("deflection limit")]
    assert len(defl) == 1 and defl[0].status == "ok"
    assert_printed(r.demand(defl[0]), a["printed"]["deflection"], "F.3A deflection")


def test_f4_w24x55_continuously_braced():
    """Example F.4 (F-26, F-27): W24x55, 30 ft, continuously braced: 503 / 334 kip-ft (Manual Table 3-2),
    yielding (Eq. F2-1)."""
    x = example("F.4")
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        r = _beam(x, method, CONTINUOUS)
        c = r.check(ff.NAME_Y["x"])
        assert _governing(r, MAJOR) is c
        assert r.detail(c, "class flange") == r.detail(c, "class web") == "compact"
        _required_moment(r, c, x, method)
        _cap(r, c, x["printed"][key], f"F.4 {method}", per_ft=True)
        assert c.passed


def test_f5_w12x58_minor_axis():
    """Example F.5 (F-28, F-29): W12x58 bent about its minor axis, 15 ft: Eq. F6-1 (Mp = Fy Zy <= 1.6 Fy Sy)."""
    x = example("F.5")
    p = x["printed"]
    out = {m: run(x["shape"], x["inputs"]["span_ft"] * FT, Fy=x["Fy"], method=m, loads=_uniform(x, m, "w_minor"))
           for m in METHODS}
    r = out["LRFD"]
    c = r.check(ff.NAME_Y["y"])
    assert ff.NAME_FLB["y"] not in r.names() and r.detail(c, "class flange") == "compact"
    assert_printed(r.detail(c, "Fy Zy"), p["Mn_kipin"], "Fy Zy")
    assert_printed(r.detail(c, "1.6 Fy Sy"), p["cap_kipin"], "1.6 Fy Sy")
    _nom(r, c, p["Mn_kipft"], "Mn", per_ft=True)
    _cap(r, c, p["phiMn_kipft"], "phi Mn", per_ft=True)
    _cap(out["ASD"], out["ASD"].check(ff.NAME_Y["y"]), p["Mn_over_Omega_kipft"], "Mn/Omega", per_ft=True)
    for m in METHODS:
        _required_moment(out[m], out[m].check(ff.NAME_Y["y"]), x, m)
        assert out[m].check(ff.NAME_Y["y"]).passed


def test_f6_square_hss_manual_table_value():
    """Example F.6 (F-30, F-31): HSS3-1/2x3-1/2x1/8, 7.5 ft, continuously braced: 7.20 / 4.79 kip-ft (Manual
    Table 3-13).  The governing major-axis strength of the engine is compared.  (The example's title says
    compact flanges; see the note of the record: with the listed b/t the engine applies Eq. F7-2, 0.5 %
    below Fy Z, and the printed value does not tell the two apart.)"""
    x = example("F.6")
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        r = _beam(x, method, CONTINUOUS)
        c = _governing(r, MAJOR)
        _required_moment(r, c, x, method)
        _cap(r, c, x["printed"][key], f"F.6 {method}", per_ft=True)
        _cap(r, r.check(ff.NAME_Y["x"]), x["printed"][key], f"F.6 {method} (yielding)", per_ft=True)
        assert c.passed and ff.NAME_LTB not in r.names()


def test_f7_hss10x6_noncompact_flange():
    """Examples F.7A (F-32, F-33: 59.7 / 39.7 kip-ft from Manual Table 3-12) and F.7B (F-34..F-36: flange
    local buckling Eq. F7-2; LTB by Eq. F7-8 with Lp, Lr of Eq. F7-10, F7-11 and Cb = 1.14, capped at Mp):
    HSS10x6x3/16, 21 ft, braced at the ends only."""
    a, b = example("F.7A"), example("F.7B")
    p = b["printed"]
    out = {m: _beam(b, m, {}) for m in METHODS}
    r = out["LRFD"]
    flb, ltb, y = r.check(ff.NAME_FLB["x"]), r.check(ff.NAME_LTB), r.check(ff.NAME_Y["x"])
    assert _governing(r, MAJOR) is flb and "Eq. F7-2" in flb.clause and "Eq. F7-8" in ltb.clause
    assert_printed(r.detail(flb, "lambda flange"), p["b_t"], "b/t")
    assert_printed(r.detail(flb, "lambda web"), p["h_t"], "h/t")
    assert_printed(r.detail(flb, "lambda_p flange"), p["flange_lambda_p"], "lambda_p flange")
    assert_printed(r.detail(flb, "lambda_r flange"), p["flange_lambda_r"], "lambda_r flange")
    assert_printed(r.detail(flb, "lambda_p web"), p["web_lambda_p"], "lambda_p web")
    assert r.detail(flb, "class flange") == "noncompact" and r.detail(flb, "class web") == "compact"
    _nom(r, y, p["Mp_kipin"], "Mp")
    _nom(r, flb, p["Mn_flb_kipin"], "Mn, flange local buckling")
    _nom(r, flb, p["Mn_kipft"], "Mn", per_ft=True)
    assert_printed(r.detail(ltb, "Lp"), p["Lp_in"], "Lp")
    assert_printed(r.detail(ltb, "Lr"), p["Lr_in"], "Lr")
    assert_printed(r.input(ltb, "Cb")[0], p["Cb"], "Cb")
    _nom(r, ltb, p["Mn_ltb_kipin"], "Mn, LTB (capped at Mp)")
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        c = out[method].check(ff.NAME_FLB["x"])
        _cap(out[method], c, p[key], f"F.7B {method}", per_ft=True)
        _cap(out[method], c, a["printed"][key], f"F.7A {method}", per_ft=True)
        _required_moment(out[method], c, a, method)
        assert c.passed


def _f8(method):
    x = example("F.8B")
    g = x["inputs"]
    design = dict(CONTINUOUS, deflectionLimits=[{"spanRatio": g["spanRatio"], "direction": "y"}])
    return x, _beam(x, method, design, service={"w_major": g["service_w_kip_per_ft"] / FT})


def test_f8b_hss8x8_slender_flange_and_f8a_deflection():
    """Example F.8B (F-39..F-41): HSS8x8x3/16, 21 ft: slender flange, effective width (Eq. F7-4) and effective
    section modulus, Eq. F7-3.  Example F.8A (F-37, F-38): live load deflection 1.04 in. against L/240 =
    1.05 in., analysed by the engine."""
    a = example("F.8A")
    out = {}
    for method in METHODS:
        x, out[method] = _f8(method)
    p = x["printed"]
    r = out["LRFD"]
    c = r.check(ff.NAME_FLB["x"])
    assert _governing(r, MAJOR) is c and "Eq. F7-3, F7-4" in c.clause
    assert r.detail(c, "class flange") == "slender"
    assert_printed(r.detail(c, "lambda flange"), p["b_t"], "b/t")
    assert_printed(r.detail(c, "b"), p["b"], "b")
    assert_printed(r.detail(c, "be"), p["be"], "be")
    assert_printed(r.detail(c, "Se"), p["Se"], "Se")
    _nom(r, c, p["Mn_kipin"], "Mn")
    _nom(r, c, p["Mn_kipft"], "Mn", per_ft=True)
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        cc = out[method].check(ff.NAME_FLB["x"])
        _cap(out[method], cc, p[key], f"F.8B {method}", per_ft=True)
        _required_moment(out[method], cc, x, method)
        assert cc.passed
    defl, = [c for c in r.member.checks if c.name.startswith("deflection limit")]
    assert_printed(r.capacity(defl), a["printed"]["delta_max"], "L/240")
    assert_printed(r.demand(defl), a["printed"]["delta"], "live load deflection")
    assert defl.passed


@pytest.mark.xfail(strict=True, reason=(
    "Example F.8A prints the Manual Table 3-13 strengths 46.3 / 30.8 kip-ft for the HSS8x8x3/16; Example F.8B "
    "computes 45.4 / 30.2 kip-ft for the same beam with a simplified effective section modulus (ineffective "
    "width removed from both flanges, no shift of the neutral axis) and states that its result is lower than "
    "the table value for that reason.  The engine uses the method of Example F.8B (AISC 360-22 F7.2(c) "
    "defines only the effective width): it is 2 % below the table value, outside the 1 % policy.  The Manual "
    "was not opened, so the table's method is not known here."))
@pytest.mark.parametrize("method, key", [("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")])
def test_f8a_manual_table_strength(method, key):
    a = example("F.8A")
    _, r = _f8(method)
    _cap(r, _governing(r, MAJOR), a["printed"][key], f"F.8A {method}", per_ft=True)


def test_f9_pipe8_x_strong():
    """Examples F.9A (F-42: 81.4 / 54.1 kip-ft from Manual Table 3-15) and F.9B (F-43, F-44: compact,
    Mn = Mp = Fy Z, Eq. F8-1): Pipe 8 x-Strong, 16 ft, braced at the ends only."""
    a, b = example("F.9A"), example("F.9B")
    p = b["printed"]
    for method, key in (("LRFD", "phiMn_kipft"), ("ASD", "Mn_over_Omega_kipft")):
        r = _beam(b, method, {})
        c = r.check(ff.NAME_Y_ROUND)
        assert ff.NAME_LB_ROUND not in r.names() and r.detail(c, "class wall") == "compact"
        _required_moment(r, c, b, method)
        _cap(r, c, p[key], f"F.9B {method}", per_ft=True)
        _cap(r, c, a["printed"][key], f"F.9A {method}", per_ft=True)
        assert c.passed
    assert_printed(r.detail(c, "lambda wall"), p["D_t"], "D/t")
    assert_printed(r.detail(c, "lambda_p wall"), p["lambda_p"], "lambda_p")
    assert_printed(r.detail(c, "0.45 E/Fy"), p["limit_F8"], "0.45 E/Fy")
    _nom(r, c, p["Mn_kipin"], "Mn")
    _nom(r, c, p["Mn_kipft"], "Mn", per_ft=True)


# ============================================================================== Chapter G
SPAN = 20.0 * FT                              # examples that give end shears only (see "Conventions")


def _shear_run(x, method, key, span=SPAN, design=None):
    v = x["inputs"]["Vu" if method == "LRFD" else "Va"]
    return run(x["shape"], span, Fy=x["Fy"], method=method, loads={key: 2.0 * v / span}, design=design), v


def test_g1_w24x62_major_axis_shear():
    """Examples G.1A (G-3: 306 / 204 kips from Manual Table 3-2) and G.1B (G-4: Eq. G2-1 with Cv1 = 1.0,
    phi = 1.00, Omega = 1.50, Section G2.1(a))."""
    a, b = example("G.1A"), example("G.1B")
    p = b["printed"]
    for method, key in (("LRFD", "phiVn"), ("ASD", "Vn_over_Omega")):
        r, v = _shear_run(b, method, "w_major", design=CONTINUOUS)
        c = r.check(gs.NAME_VY)
        assert "G2.1(a)" in c.clause and r.demand(c) == pytest.approx(v, rel=1e-9)
        _cap(r, c, p[key], f"G.1B {method}")
        _cap(r, c, a["printed"][key], f"G.1A {method}")
        assert c.factor == pytest.approx(p["phi" if method == "LRFD" else "Omega"]) and c.passed
    _nom(r, c, p["Vn"], "Vn")
    assert r.detail(c, "Cv1") == 1.0
    _listed(r, c, "h/tw")


def test_g4_hss6x4_shear():
    """Example G.4 (G-9, G-10): HSS6x4x3/8, 6-in. walls vertical: h, h/t, Aw = 2 h t, Eq. G4-1 with Cv2 = 1.0."""
    x = example("G.4")
    p = x["printed"]
    for method, key in (("LRFD", "phiVn"), ("ASD", "Vn_over_Omega")):
        r, v = _shear_run(x, method, "w_major", design=CONTINUOUS)
        c = r.check(gs.NAME_VY)
        assert r.demand(c) == pytest.approx(v, rel=1e-9)
        _cap(r, c, p[key], f"G.4 {method}")
        assert c.passed
    assert_printed(r.detail(c, "h"), p["h"], "h")
    assert_printed(r.detail(c, "h/t"), p["h_t"], "h/t")
    assert_printed(r.detail(c, "Aw"), p["Aw"], "Aw")
    _nom(r, c, p["Vn"], "Vn")
    assert r.detail(c, "Cv2") == 1.0


def test_g5_round_hss_shear():
    """Example G.5 (G-11, G-12): HSS16.000x0.375 spanning 32 ft under uniform load: Fcr of Eq. G5-2a (with
    Lv = half the span) and G5-2b, capped at 0.6 Fy; Eq. G5-1."""
    x = example("G.5")
    p = x["printed"]
    span = x["inputs"]["span_ft"] * FT
    for method, key in (("LRFD", "phiVn"), ("ASD", "Vn_over_Omega")):
        r, v = _shear_run(x, method, "w_major", span=span)
        c = r.check(gs.NAME_V)
        assert r.demand(c) == pytest.approx(v, rel=1e-9)
        _cap(r, c, p[key], f"G.5 {method}")
        assert c.passed
    assert_printed(r.detail(c, "D/t"), p["D_t"], "D/t")
    assert_printed(r.detail(c, "Lv"), p["Lv"], "Lv")
    assert_printed(r.detail(c, "Fcr (Eq. G5-2a)"), p["Fcr_a"], "Fcr (G5-2a)")
    assert_printed(r.detail(c, "Fcr (Eq. G5-2b)"), p["Fcr_b"], "Fcr (G5-2b)")
    fcr = [v for k, v in c.details.items() if k == "Fcr"]
    assert_printed(r.conv(fcr[0][0], fcr[0][1]), p["Fcr"], "Fcr")
    _nom(r, c, p["Vn"], "Vn")


def test_g6_w21x48_minor_axis_shear():
    """Example G.6 (G-13, G-14): W21x48 loaded in the weak direction: Eq. G6-1 with Cv2 = 1.0 (kv = 1.2)."""
    x = example("G.6")
    p = x["printed"]
    for method, key in (("LRFD", "phiVn"), ("ASD", "Vn_over_Omega")):
        r, v = _shear_run(x, method, "w_minor")
        c = r.check(gs.NAME_VZ)
        assert "Eq. G6-1" in c.clause and r.demand(c) == pytest.approx(v, rel=1e-9)
        _cap(r, c, p[key], f"G.6 {method}")
        assert c.passed
    assert_printed(r.detail(c, "bf/(2 tf)"), p["bf_2tf"], "bf/2tf")
    _nom(r, c, p["Vn"], "Vn")
    assert r.detail(c, "Cv2") == 1.0


# ============================================================================== Chapter H
@pytest.mark.parametrize("method", METHODS)
def test_h1b_w14x99_compression_and_biaxial_flexure(method):
    """Example H.1B (H-4, H-5): W14x99, Lc = Lb = 14 ft, Pr, Mrx, Mry given.  The example takes Pc, Mcx, Mcy
    from Manual Table 6-1; here the engine computes them: Pc by E3 (minor axis), Mcx by lateral-torsional
    buckling of a shape with NONCOMPACT flanges (F3.1 -> F2.2, Eq. F2-2 with Cb = 1 for the uniform moment),
    Mcy by flange local buckling about the minor axis (Eq. F6-2), then Eq. H1-1a.

    Mcx and Mcy are also required to agree to the three printed figures, because the neighbouring limit
    states (flange local buckling by Eq. F3-1, about 0.6 % higher; minor-axis yielding by Eq. F6-1, about
    0.7 % higher) are inside the 1 % policy of the printed 642 / 427 and 311 / 207 kip-ft."""
    x = example("H.1B")
    g, p = x["inputs"][method], x["printed"][method]
    r = run(x["shape"], x["inputs"]["L_ft"] * FT, Fy=x["Fy"], method=method,
            loads={"axial": -g["Pr"], "M_major": g["Mrx_kipft"] * FT, "M_minor": g["Mry_kipft"] * FT})
    pc = _governing(r, tuple(ec.NAME_FB.values()))
    assert pc.name == ec.NAME_FB["y"]
    _cap(r, pc, p["Pc"], "Pc")
    ltb = r.check(ff.NAME_LTB)
    assert _governing(r, MAJOR) is ltb and ltb.clause.startswith("AISC 360-22 F3.1; F2.2, Eq. F2-2")
    assert r.detail(ltb, "class flange") == "noncompact"
    assert r.input(ltb, "Cb")[0] == pytest.approx(1.0, abs=1e-9)
    assert r.demand(ltb) == pytest.approx(g["Mrx_kipft"] * FT, rel=1e-9)
    _cap(r, ltb, p["Mcx_kipft"], "Mcx", per_ft=True)
    assert _same_3sf(r.capacity(ltb) / FT, p["Mcx_kipft"])
    assert not _same_3sf(r.capacity(r.check(ff.NAME_FLB["x"])) / FT, p["Mcx_kipft"])
    flb = r.check(ff.NAME_FLB["y"])
    assert _governing(r, (ff.NAME_Y["y"], ff.NAME_FLB["y"])) is flb and "Eq. F6-2" in flb.clause
    assert r.demand(flb) == pytest.approx(g["Mry_kipft"] * FT, rel=1e-9)
    _cap(r, flb, p["Mcy_kipft"], "Mcy", per_ft=True)
    assert _same_3sf(r.capacity(flb) / FT, p["Mcy_kipft"])
    assert not _same_3sf(r.capacity(r.check(ff.NAME_Y["y"])) / FT, p["Mcy_kipft"])
    h = r.check(hc.NAME_H1["c"])
    assert "Eq. H1-1a" in h.clause
    assert_printed(r.detail(h, "Pr/Pc"), p["Pr_over_Pc"], "Pr/Pc")
    assert_printed(h.ratio, p["interaction"], "Eq. H1-1a")
    assert h.passed and r.member.passed


@pytest.mark.parametrize("method", METHODS)
def test_h3_w14x82_tension_and_biaxial_flexure(method):
    """Example H.3 (H-8..H-11): W14x82, 30 ft, tension and biaxial flexure from uniformly distributed loads:
    Eq. D2-1, F2-2 (Lp, Lr computed by the engine against the printed Manual values), F6-1, H1-1b.  Cb = 1.41
    is the example's value including the optional increase of H1.2, which the engine does not apply by
    itself (design variable); the Cb the engine derives from the diagram is compared with the printed 1.14."""
    x = example("H.3")
    g, p = x["inputs"], x["printed"]
    q, v = p[method], g[method]
    L = g["L_ft"] * FT
    loads = {"axial": v["Pr"], "w_major": 8.0 * v["Mrx_kipft"] * FT / L ** 2, "w_minor": 8.0 * v["Mry_kipft"] * FT / L ** 2}
    r = run(x["shape"], L, Fy=x["Fy"], Fu=x["Fu"], method=method, loads=loads, design={"Cb": g["Cb_used"]})
    free = run(x["shape"], L, Fy=x["Fy"], Fu=x["Fu"], method=method, loads=loads)
    assert_printed(free.input(free.check(ff.NAME_LTB), "Cb")[0], g["Cb_table"], "Cb from the diagram")
    t = r.check(dt.NAME_YIELD)
    _nom(r, t, p["Pn"], "Pn")
    _cap(r, t, q["Pc"], "Pc")
    assert _governing(r, (dt.NAME_YIELD, dt.NAME_RUPTURE)) is t
    ltb = r.check(ff.NAME_LTB)
    assert _governing(r, MAJOR) is ltb and "Eq. F2-2" in ltb.clause
    assert_printed(r.detail(ltb, "Lp") / FT, p["Lp_ft"], "Lp")
    assert_printed(r.detail(ltb, "Lr") / FT, p["Lr_ft"], "Lr")
    assert_printed(r.detail(ltb, "Mp = Fy Zx"), p["Mp_kipin"], "Mp")
    _nom(r, ltb, p["Mnx_kipin"], "Mnx")
    _nom(r, ltb, p["Mnx_kipft"], "Mnx", per_ft=True)
    _cap(r, ltb, q["Mcx_kipft"], "Mcx", per_ft=True)
    my = r.check(ff.NAME_Y["y"])
    _nom(r, my, p["Mny_kipin"], "Mny")
    _nom(r, my, p["Mny_kipft"], "Mny", per_ft=True)
    _cap(r, my, q["Mcy_kipft"], "Mcy", per_ft=True)
    assert_printed(r.demand(ltb) / FT, v["Mrx_kipft"], "Mrx from the load")
    assert_printed(r.demand(my) / FT, v["Mry_kipft"], "Mry from the load")
    h = r.check(hc.NAME_H1["t"])
    assert "Eq. H1-1b" in h.clause
    assert_printed(r.detail(h, "Pr/Pc"), q["Pr_over_Pc"], "Pr/Pc")
    assert_printed(h.ratio, q["interaction"], "Eq. H1-1b")
    assert h.passed


@pytest.mark.parametrize("method", METHODS)
def test_h4_w10x33_compression_and_biaxial_flexure_second_order(method):
    """Example H.4 (H-12..H-15): W10x33, 14 ft, compression and biaxial flexure from uniformly distributed
    loads, no sidesway.  The example amplifies the first-order moments by B1 (Appendix 8); the engine has no
    B1, so the member is analysed SECOND ORDER by the engine (at 1.6 times the loads for ASD, Spec. C2.1(d))
    and the engine's required moments are compared with the printed B1 M; then Pc (E3), Mcx (Eq. F2-2 with
    the printed Cb), Mcy (F6-1) and Eq. H1-1b."""
    x = example("H.4")
    g, p = x["inputs"], x["printed"]
    q, v = p[method], g[method]
    L = g["L_ft"] * FT
    loads = {"axial": -v["Pr"], "w_major": 8.0 * v["Mx1_kipft"] * FT / L ** 2, "w_minor": 8.0 * v["My1_kipft"] * FT / L ** 2}
    from design_examples.endtoend import Run, model_data
    data = model_data(x["shape"], L, Fy=x["Fy"], method=method, loads=loads, design={"Cb": g["Cb"]}, second_order=True)
    if method == "ASD":
        data["analysis"]["alpha"] = 1.6
    r = Run(data)
    first = run(x["shape"], L, Fy=x["Fy"], method=method, loads=loads, design={"Cb": g["Cb"]})
    ltb, my = r.check(ff.NAME_LTB), r.check(ff.NAME_Y["y"])
    for c, key, m1, b1 in ((ltb, "Mrx_kipft", "Mx1_kipft", "B1x"), (my, "Mry_kipft", "My1_kipft", "B1y")):
        assert_printed(first.demand(first.check(c.name)) / FT, v[m1], "first-order moment from the load")
        assert_printed(r.demand(c) / FT, q[key], f"second-order {key} against the printed B1 M")
        assert_printed(r.demand(c) / first.demand(first.check(c.name)), q[b1], f"amplification against the printed {b1}")
    pc = _governing(r, tuple(ec.NAME_FB.values()))
    assert pc.name == ec.NAME_FB["y"]
    _cap(r, pc, q["Pc"], "Pc")
    assert _governing(r, MAJOR) is ltb and "Eq. F2-2" in ltb.clause
    assert_printed(r.detail(ltb, "Lp") / FT, p["Lp_ft"], "Lp")
    assert_printed(r.detail(ltb, "Lr") / FT, p["Lr_ft"], "Lr")
    assert_printed(r.detail(ltb, "Mp = Fy Zx"), p["Mp_kipin"], "Mp")
    _nom(r, ltb, p["Mnx_kipin"], "Mnx")
    _nom(r, ltb, p["Mnx_kipft"], "Mnx", per_ft=True)
    _cap(r, ltb, q["Mcx_kipft"], "Mcx", per_ft=True)
    _nom(r, my, p["Mny_kipin"], "Mny")
    _nom(r, my, p["Mny_kipft"], "Mny", per_ft=True)
    _cap(r, my, q["Mcy_kipft"], "Mcy", per_ft=True)
    h = r.check(hc.NAME_H1["c"])
    assert "Eq. H1-1b" in h.clause
    assert_printed(r.detail(h, "Pr/Pc"), q["Pr_over_Pc"], "Pr/Pc")
    assert_printed(h.ratio, q["interaction"], "Eq. H1-1b")
    assert h.passed


@pytest.mark.parametrize("method,key,load", [("LRFD", "phiTn", "Tu_kipin"), ("ASD", "Tn_over_Omega", "Ta_kipin")])
def test_h5a_hss6x4_torsional_strength_with_the_listed_torsional_constant(method, key, load):
    """Example H.5A (H-16): HSS6x4x1/4: h/t = 22.8 <= 2.45 sqrt(E/Fy) = 59.0, Fcr = 30.0 ksi (Eq. H3-3),
    Tn = Fcr C = 303 kip-in. (Eq. H3-1), 273 / 181 kip-in., with h/t and the HSS torsional constant C as the
    user's database lists them.  The member carries a torsional moment at its end (the example has no load)."""
    x = example("H.5A")
    g, p = x["inputs"], x["printed"]
    r = run(x["shape"], g["L_ft"] * FT, Fy=x["Fy"], method=method, loads={"torque": g[load]})
    c = r.check(hc.NAME_T)
    assert c.status == "ok" and "H3.1(b), Eq. H3-1, H3-3" in c.clause and "C-H3-3" not in c.clause
    _listed(r, c, "C")
    assert_printed(_listed(r, c, "h/t"), p["h_t"], "H.5A h/t")
    assert_printed(r.detail(c, "2.45 sqrt(E/Fy)"), p["limit_2_45"], "H.5A 2.45 sqrt(E/Fy)")
    assert_printed(r.detail(c, "Fcr (Eq. H3-3)"), p["Fcr"], "H.5A Fcr")
    _nom(r, c, p["Tn"], "H.5A Tn")
    _cap(r, c, p[key], f"H.5A {method}")
    assert r.demand(c) == pytest.approx(g[load], rel=1e-9)             # the torsional moment applied
    # Tr/Tc = 0.24 > 0.2 (the support of Example H.5C): Eq. H3-6 with torsion alone = (Tr/Tc)^2
    h = r.check(hc.NAME_H3)
    assert h.ratio == pytest.approx((c.demand / c.capacity) ** 2, rel=1e-9) and hc.NAME_T_NEGLECT not in r.names()
    assert r.member.status in ("pass", "conditional")


@pytest.mark.parametrize("method,key", [("LRFD", "phiTn"), ("ASD", "Tn_over_Omega")])
def test_h5b_hss5_000x0_250_torsional_strength_with_the_listed_torsional_constant(method, key):
    """Example H.5B (H-18, H-19): HSS5.000x0.250, 14 ft: Eq. H3-2a = 133 ksi and Eq. H3-2b = 175 ksi exceed
    0.6 Fy = 30.0 ksi; Tn = 239 kip-in., 215 / 143 kip-in., with D/t, OD and C as the database lists them."""
    x = example("H.5B")
    g, p = x["inputs"], x["printed"]
    r = run(x["shape"], g["L_ft"] * FT, Fy=x["Fy"], method=method, loads={"torque": g["T_kipin"]})
    c = r.check(hc.NAME_T)
    assert c.status == "ok" and "H3.1(a), Eq. H3-1 with Fcr = 0.6 Fy" in c.clause and "C-H3-1" not in c.clause
    _listed(r, c, "C")
    assert_printed(_listed(r, c, "D/t"), p["D_t"], "H.5B D/t")
    assert_printed(r.detail(c, "Fcr (Eq. H3-2a)"), p["Fcr_H3_2a"], "H.5B Eq. H3-2a")
    assert_printed(r.detail(c, "Fcr (Eq. H3-2b)"), p["Fcr_H3_2b"], "H.5B Eq. H3-2b")
    assert_printed(r.detail(c, "Fcr"), p["Fcr"], "H.5B Fcr")
    _nom(r, c, p["Tn"], "H.5B Tn")
    _cap(r, c, p[key], f"H.5B {method}")
    # Tr = 25 kip-in. is below 0.2 Tc (43.0 / 28.6 kip-in.): the H3.2 record, no Eq. H3-6 check
    n = r.check(hc.NAME_T_NEGLECT)
    assert n.advisory and n.passed and n.capacity == pytest.approx(0.2 * c.capacity, rel=1e-12)
    assert hc.NAME_H3 not in r.names() and r.member.status in ("pass", "conditional")


def test_h5c_hss6x4_shear_and_flexural_strengths():
    """Example H.5C (H-20..H-23): HSS6x4x1/4, 8 ft: the available shear (G4) and flexural (F7, Lb < Lp)
    strengths the example uses in its torsion interaction.  The input format has no distributed torsional
    member load, so the load is applied without its eccentricity; the interaction of the example (H3.2,
    Eq. H3-6) is reproduced from its force diagrams in tests/test_design_combined.py."""
    x = example("H.5C")
    g, p = x["inputs"], x["printed"]
    out = {m: _beam(x, m, {}) for m in METHODS}
    r = out["LRFD"]
    s, y = r.check(gs.NAME_VY), r.check(ff.NAME_Y["x"])
    assert_printed(r.demand(s), g["Vu"], "Vu from the load")
    assert_printed(out["ASD"].demand(out["ASD"].check(gs.NAME_VY)), g["Va"], "Va from the load")
    assert_printed(r.detail(s, "h"), p["h"], "h")
    assert_printed(r.detail(s, "h/t"), p["h_t"], "h/t")
    assert_printed(r.detail(s, "Aw"), p["Aw"], "Aw")
    assert_printed(r.detail(s, "1.10 sqrt(kv E/Fy)"), p["shear_limit"], "1.10 sqrt(kv E/Fy)")
    _nom(r, s, p["Vn"], "Vn")
    _cap(r, s, p["phiVn"], "phi Vn")
    _cap(out["ASD"], out["ASD"].check(gs.NAME_VY), p["Vn_over_Omega"], "Vn/Omega")
    assert _governing(r, MAJOR) is y and ff.NAME_LTB not in r.names()
    assert_printed(r.detail(y, "lambda flange"), p["b_t"], "b/t")
    assert_printed(r.detail(y, "lambda_p flange"), p["lambda_p_flange"], "lambda_p flange")
    assert_printed(r.detail(y, "lambda_p web"), p["lambda_p_web"], "lambda_p web")
    assert_printed(r.detail(y, "Lp"), p["Lp_in"], "Lp")
    _nom(r, y, p["Mp_kipin"], "Mp")
    _cap(r, y, p["phiMn_kipin"], "phi Mn")
    _cap(out["ASD"], out["ASD"].check(ff.NAME_Y["x"]), p["Mn_over_Omega_kipin"], "Mn/Omega")
    assert not any(c.name.startswith("torsion") and c.status == "ok" and c.ratio for c in r.member.checks)


# ============================================================================== Part III (shear by G2.1(b))
def test_part3_roof_beam_w16x26_flexure_and_shear_by_g2_1b():
    """Part III, roof beams at the east and west ends (III-13, III-14): W16x26, 22.5 ft, uniform load, full
    lateral support: 166 / 110 kip-ft and 106 / 70.5 kips (Manual Table 6-1).  The W16x26 is one of the
    shapes excluded from Section G2.1(a): its shear strength is that of G2.1(b), Cv1 = 1.0 by Eq. G2-3 with
    phi = 0.90 and Omega = 1.67 -- with the factors of G2.1(a) it would be 11 % more."""
    x = example("III.RB.W16x26")
    g, p = x["inputs"], x["printed"]
    for method, mkey, vkey, rkey in (("LRFD", "phiMn_kipft", "phiVn", "Ru"), ("ASD", "Mn_over_Omega_kipft", "Vn_over_Omega", "Ra")):
        r = _beam(x, method, CONTINUOUS)
        m = r.check(ff.NAME_Y["x"])
        assert _governing(r, MAJOR) is m
        _required_moment(r, m, x, method)
        _cap(r, m, p[mkey], f"W16x26 {method} flexure", per_ft=True)
        s = r.check(gs.NAME_VY)
        assert "G2.1(b)" in s.clause and "G2-3" in s.clause and r.detail(s, "Cv1") == 1.0
        assert s.factor == pytest.approx(0.90 if method == "LRFD" else 1.67)
        assert_printed(r.demand(s), g[rkey], "end reaction from the load")
        _cap(r, s, p[vkey], f"W16x26 {method} shear")
        assert _same_3sf(r.capacity(s), p[vkey]) and s.passed and m.passed
    assert _listed(r, s, "h/tw") > 2.24 * math.sqrt(29000.0 / 50.0)


@pytest.mark.parametrize("method", METHODS)
def test_part3_moment_frame_beam_w24x55(method):
    """Part III, moment frame roof beam (III-96, III-97): W24x55.  Printed Manual Table 6-1 values: flexure
    at Lb = 0 (503 / 334 kip-ft), at Lb = 10 ft for Cb = 1.0 (386 / 257 kip-ft: Eq. F2-2), with the printed
    Cb the plastic moment governs again; shear strength 252 / 167 kips (G2.1(b), Eq. G2-3).  The model is
    one unbraced segment of 10 ft under a uniform moment (see the record)."""
    x = example("III.MF.Beam.W24x55")
    g, p = x["inputs"][method], x["printed"][method]
    L = x["inputs"]["Lb_ft"] * FT
    loads = {"M_major": g["Mr_kipft"] * FT}
    one = run(x["shape"], L, Fy=x["Fy"], method=method, loads=loads, design={"Cb": 1.0})
    ltb = one.check(ff.NAME_LTB)
    assert _governing(one, MAJOR) is ltb and "Eq. F2-2" in ltb.clause
    assert one.input(ltb, "Lb")[0] == pytest.approx(L)
    _cap(one, ltb, p["Cb1_Mc_kipft"], "Mc at Lb = 10 ft, Cb = 1.0", per_ft=True)
    _cap(one, one.check(ff.NAME_Y["x"]), p["Lb0_Mc_kipft"], "Mc at Lb = 0", per_ft=True)
    r = run(x["shape"], L, Fy=x["Fy"], method=method, loads=loads, design={"Cb": g["Cb"]})
    c = _governing(r, MAJOR)
    _cap(r, c, p["Mc_kipft"], "Mc with the printed Cb", per_ft=True)
    assert r.capacity(c) == pytest.approx(r.capacity(r.check(ff.NAME_Y["x"])))       # capped at the plastic moment
    assert r.demand(c) == pytest.approx(g["Mr_kipft"] * FT, rel=1e-9) and c.passed
    s = r.check(gs.NAME_VY)
    assert "G2.1(b)" in s.clause and "G2-3" in s.clause
    _cap(r, s, p["Vc"], "shear strength")
    assert _same_3sf(r.capacity(s), p["Vc"])
