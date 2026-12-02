"""AISC 360-22 Chapter H: H1.1 / H1.2 interaction (Eq. H1-1a, H1-1b); H3.1 torsional
strength of round and rectangular HSS (Eq. H3-1 to H3-5), H3.2 threshold and
interaction (Eq. H3-6); torsion in non-HSS members (H3.3 is not implemented: the
engine's screening rule); and the formulas of Appendix 8, Section 8.1.2
(Eq. A-8-3 to A-8-5).

Tier F: (a) hand calculations from the Specification (pp. 16.1-82, 16.1-83,
16.1-85 to 16.1-87, 16.1-284, 16.1-285; Commentary pp. 16.1-414, 16.1-415) as
explicit arithmetic; (b) AISC Design Examples v16.0 H.1B, H.3, H.4, H.5A, H.5B,
H.5C (tests/design_examples/part2; the ONE tolerance policy).
"""
import math

import numpy as np
import pytest

from benchfea import design
from benchfea.design import DesignContext, DesignSection, Demand
from benchfea.design.aisc360_22 import d_tension, e_compression, f_flexure as ff, g_shear as gs, h_combined as hc
from design_examples.part2 import FT, assert_printed, example

E, G, FY, FU = 200000.0, 77200.0, 345.0, 450.0
PI = math.pi
HC, HT = hc.NAME_H1["c"], hc.NAME_H1["t"]


def _sec(**kw):
    """Rolled I (made-up numbers): nonslender in compression (flange 7 <= 13.48, web 30 <= 35.87, Table B4.1a)
    and compact in flexure; A = 9000, rx = 160, ry = 40 -> Ix = 2.304e8, Iy = 1.44e7."""
    base = dict(A=9000.0, rx=160.0, ry=40.0, Zx=1.2e6, Sx=1.05e6, Zy=2.4e5, Sy=1.4e5, J=5.0e5, Cw=7.0e11, rts=48.0,
                ho=380.0, flange_ratio=7.0, web_ratio=30.0, tf=14.0, tw=9.0)
    base.update(kw)
    return DesignSection.i_shape("rolled", **base)


def _ctx(sec=None, method="LRFD", **kw):
    base = dict(member="BC", section=sec if sec is not None else _sec(), method=method, E=E, G=G, Fy=FY, Fu=FU,
                L=6000.0, Lx=6000.0, Ly=6000.0, Lz=6000.0, Lb=0.0)
    base.update(kw)
    return DesignContext(**base)


def _d(Pc=0.0, Pt=0.0, Mrx=0.0, Mry=0.0, Tr=0.0, **extra):
    return Demand("U1", Pc=Pc, Pt=Pt, extra={"Mrx": Mrx, "Mry": Mry, "Tr": Tr, **extra})


def _stations(x, n, mz=None, my=None, t=None, analysis=None):
    x = np.asarray(x, float)
    f = np.zeros((len(x), 6))
    for col, v in ((0, n), (3, t), (4, my), (5, mz)):
        if v is not None:
            f[:, col] = v
    d = design.demand_from_stations(x, f, "U1")
    extra = {"x": x, "forces": f}
    if analysis:
        extra["analysisType"] = analysis
    return Demand("U1", Pt=d.Pt, x_Pt=d.x_Pt, Pc=d.Pc, x_Pc=d.x_Pc, extra=extra)


def _by_name(checks):
    return {c.name: c for c in checks}


# hand values of the available strengths of _sec() / _ctx() (LRFD)
def _hand_strengths():
    # E3 minor axis: Lc/r = 6000/40 = 150 > 4.71 sqrt(E/Fy) = 113.4 -> Fe = pi^2 E/150^2 = 87.73 (E3-4),
    # Fn = 0.877 Fe = 76.94 (E3-3), Pn = Fn Ag = 692.4e3 (E3-1); phi_c = 0.90
    Fe = PI ** 2 * 200000.0 / 150.0 ** 2
    Pc = 0.90 * 0.877 * Fe * 9000.0
    assert 87.7 < Fe < 87.8 and 623.1e3 < Pc < 623.3e3
    # D2: yielding 0.90 * 345 * 9000 = 2794.5e3 (D2-1); rupture 0.75 * 450 * 9000 = 3037.5e3 (D2-2) -> 2794.5e3
    Pt = min(0.90 * 345.0 * 9000.0, 0.75 * 450.0 * 9000.0)
    # F2-1 (Lb = 0): 0.90 * 345 * 1.2e6 = 372.6e6; F6-1: 0.90 * min(345 * 2.4e5, 1.6 * 345 * 1.4e5) = 69.552e6
    Mcx = 0.90 * 345.0 * 1.2e6
    Mcy = 0.90 * min(345.0 * 2.4e5, 1.6 * 345.0 * 1.4e5)
    assert (Pt, Mcx) == (2794.5e3, 372.6e6) and Mcy == pytest.approx(69.552e6)
    return Pc, Pt, Mcx, Mcy


# ============================================================================== tier F (a): H1
def test_hand_h1_interaction_equations():
    # Eq. H1-1a (Pr/Pc >= 0.2): 0.5 + 8/9 (0.3 + 0.1) = 0.85556
    v, eq = hc.h1_interaction(50.0, 100.0, 30.0, 100.0, 10.0, 100.0)
    assert eq == "H1-1a" and v == pytest.approx(0.5 + 8.0 / 9.0 * 0.4, rel=1e-15)
    # Eq. H1-1b (Pr/Pc < 0.2): 0.1/2 + (0.3 + 0.1) = 0.45
    v, eq = hc.h1_interaction(10.0, 100.0, 30.0, 100.0, 10.0, 100.0)
    assert eq == "H1-1b" and v == pytest.approx(0.05 + 0.4, rel=1e-15)
    # exactly 0.2 belongs to H1-1a ("when Pr/Pc >= 0.2"): 0.2 + 8/9 * 0.4 = 0.5556
    v, eq = hc.h1_interaction(20.0, 100.0, 40.0, 100.0)
    assert eq == "H1-1a" and v == pytest.approx(0.2 + 8.0 / 9.0 * 0.4)
    # the two equations meet on the limit: at Pr/Pc = 0.2 and Mr/Mc = 0.9 both give exactly 1.0
    assert hc.h1_interaction(20.0, 100.0, 90.0, 100.0)[0] == pytest.approx(1.0, rel=1e-15) == 0.2 / 2.0 + 0.9
    # all terms positive (User Note)
    assert hc.h1_interaction(-50.0, 100.0, -30.0, 100.0, -10.0, 100.0)[0] == pytest.approx(0.5 + 8.0 / 9.0 * 0.4)


def test_hand_h1_1_flexure_and_compression():
    Pc, Pt, Mcx, Mcy = _hand_strengths()
    # Pr = 200e3: Pr/Pc = 0.3209 >= 0.2 -> Eq. H1-1a with Mrx = 150e6, Mry = 10e6:
    # 0.3209 + 8/9 (0.40258 + 0.14378) = 0.8066
    value = 200.0e3 / Pc + 8.0 / 9.0 * (150.0e6 / Mcx + 10.0e6 / Mcy)
    assert 0.806 < value < 0.807
    c, = hc.interaction(_ctx(), _d(Pc=200.0e3, Mrx=150.0e6, Mry=10.0e6))
    assert c.name == HC and c.status == "ok" and c.ratio == pytest.approx(value, rel=1e-13) and c.passed
    assert c.clause == "AISC 360-22 H1.1, Eq. H1-1a; Chapter E; Chapter F"
    assert (c.capacity, c.dimension, c.demand) == (1.0, "dimensionless", c.ratio)
    assert c.inputs["Pc"][0] == pytest.approx(Pc, rel=1e-13) and c.inputs["Pc"][2] == "derived: " + e_compression.NAME_FB["y"]
    assert c.inputs["Mcx"] == (pytest.approx(Mcx), "moment", "derived: " + ff.NAME_Y["x"])
    assert c.inputs["Mcy"] == (pytest.approx(Mcy), "moment", "derived: " + ff.NAME_Y["y"])
    assert c.details["Pr/Pc"][0] == pytest.approx(200.0e3 / Pc) and c.details["equation"][0] == "H1-1a"
    # Pr = 50e3: Pr/Pc = 0.0802 < 0.2 -> Eq. H1-1b: 0.0401 + 0.5464 = 0.5865
    value = 50.0e3 / (2.0 * Pc) + (150.0e6 / Mcx + 10.0e6 / Mcy)
    c, = hc.interaction(_ctx(), _d(Pc=50.0e3, Mrx=150.0e6, Mry=10.0e6))
    assert 0.586 < value < 0.587 and c.ratio == pytest.approx(value, rel=1e-13) and "Eq. H1-1b" in c.clause
    # ASD: the available strengths carry Omega (1.67)
    c, = hc.interaction(_ctx(method="ASD"), _d(Pc=100.0e3, Mrx=100.0e6))
    PcA, McxA = 0.877 * PI ** 2 * E / 150.0 ** 2 * 9000.0 / 1.67, 345.0 * 1.2e6 / 1.67
    assert c.ratio == pytest.approx(100.0e3 / PcA + 8.0 / 9.0 * (100.0e6 / McxA), rel=1e-13) and c.method == "ASD"
    # Mcx is the LOWEST Chapter F strength: with Lb = 6000 > Lr = 5276 the elastic LTB strength governs
    lam2 = (6000.0 / 48.0) ** 2
    Fcr = PI ** 2 * E / lam2 * math.sqrt(1.0 + 0.078 * 5.0e5 / (1.05e6 * 380.0) * lam2)       # Eq. F2-4, Cb = 1.0
    c, = hc.interaction(_ctx(Lb=6000.0), _d(Pc=200.0e3, Mrx=100.0e6))
    assert c.inputs["Mcx"][2] == "derived: " + ff.NAME_LTB
    assert c.ratio == pytest.approx(200.0e3 / Pc + 8.0 / 9.0 * 100.0e6 / (0.9 * Fcr * 1.05e6), rel=1e-12)


def test_hand_h1_2_flexure_and_tension():
    Pc, Pt, Mcx, Mcy = _hand_strengths()
    # Pr = 1000e3 tension: Pr/Pc = 0.3578 -> H1-1a: 0.3578 + 8/9 (100e6/372.6e6) = 0.5964
    value = 1000.0e3 / Pt + 8.0 / 9.0 * (100.0e6 / Mcx)
    c, = hc.interaction(_ctx(), _d(Pt=1000.0e3, Mrx=100.0e6))
    assert c.name == HT and c.ratio == pytest.approx(value, rel=1e-13) and 0.596 < value < 0.597
    assert c.clause == "AISC 360-22 H1.2, Eq. H1-1a; Chapter D; Chapter F"
    assert c.inputs["Pc"] == (pytest.approx(Pt), "force", "derived: " + d_tension.NAME_YIELD)
    # rupture governs Pc when An U is small: An = 5000 -> 0.75 * 450 * 5000 = 1687.5e3
    c, = hc.interaction(_ctx(An=5000.0), _d(Pt=1000.0e3, Mrx=100.0e6))
    assert c.inputs["Pc"] == (pytest.approx(1687.5e3), "force", "derived: " + d_tension.NAME_RUPTURE)
    # the optional Cb increase of H1.2 (Eq. H1-2) is not applied: tension does not raise Mcx
    a, = hc.interaction(_ctx(Lb=6000.0), _d(Pt=1000.0e3, Mrx=100.0e6))
    b, = hc.interaction(_ctx(Lb=6000.0), _d(Pt=1.0, Mrx=100.0e6))
    assert a.inputs["Mcx"][0] == b.inputs["Mcx"][0]


def test_interaction_at_every_station_with_concurrent_demands():
    Pc, Pt, Mcx, Mcy = _hand_strengths()
    # column 6 m: compression 300 kN over the lower half, 100 kN above; moment linear 0 ... 120e6 ... 0 (peak at
    # mid-height, where the two axial values meet at a double station)
    x = [0.0, 1500.0, 3000.0, 3000.0, 4500.0, 6000.0]
    n = [-300.0e3, -300.0e3, -300.0e3, -100.0e3, -100.0e3, -100.0e3]
    mz = [0.0, 60.0e6, 120.0e6, 120.0e6, 60.0e6, 0.0]
    c, = hc.interaction(_ctx(), _stations(x, n, mz=mz))
    # governing: x = 3000 with Pr = 300e3 (H1-1a): 0.4814 + 8/9 * 0.32206 = 0.7676
    value = 300.0e3 / Pc + 8.0 / 9.0 * 120.0e6 / Mcx
    assert c.ratio == pytest.approx(value, rel=1e-13) and c.x == 3000.0 and c.details["Pr"][0] == 300.0e3
    assert any("every station" in s for s in c.notes)
    # the maxima need not be concurrent: maximum compression where the moment is zero
    mz2 = [0.0, 0.0, 0.0, 0.0, 60.0e6, 120.0e6]
    # x = 6000: Pr = 100e3 with M = 120e6 -> H1-1b: 0.0802 + 0.3221 = 0.4023;
    # x = 0 ... 3000: Pr = 300e3 without moment -> H1-1a: 0.4814 (the axial ratio itself) -> governs
    c, = hc.interaction(_ctx(), _stations(x, n, mz=mz2))
    assert 100.0e3 / (2.0 * Pc) + 120.0e6 / Mcx < 300.0e3 / Pc
    assert c.x == 0.0 and c.ratio == pytest.approx(300.0e3 / Pc, rel=1e-13)
    assert c.ratio < 300.0e3 / Pc + 8.0 / 9.0 * 120.0e6 / Mcx              # (what non-concurrent maxima would give)
    # axial force changing sign along the member: compression stations -> H1.1, tension stations -> H1.2
    n3 = [-200.0e3, -200.0e3, -200.0e3, 400.0e3, 400.0e3, 400.0e3]
    checks = _by_name(hc.interaction(_ctx(), _stations(x, n3, mz=mz)))
    assert set(checks) == {HC, HT}
    assert checks[HC].ratio == pytest.approx(200.0e3 / Pc + 8.0 / 9.0 * 120.0e6 / Mcx, rel=1e-13)
    assert checks[HT].ratio == pytest.approx(400.0e3 / (2.0 * Pt) + 120.0e6 / Mcx, rel=1e-13)
    # biaxial flexure without axial force: Eq. H1-1b with Pr = 0
    c, = hc.interaction(_ctx(), _d(Mrx=100.0e6, Mry=20.0e6))
    assert c.ratio == pytest.approx(100.0e6 / Mcx + 20.0e6 / Mcy, rel=1e-13) and c.inputs["Pc"][0] is None
    # nothing to combine: axial force only, or one moment only
    assert hc.interaction(_ctx(), _d(Pc=1.0e5)) == [] and hc.interaction(_ctx(), _d(Mrx=1.0e6)) == []
    assert hc.interaction(_ctx(), Demand("U1", Pc=1.0e5)) == []            # no moment data at all
    # first-order results: said in the check
    c, = hc.interaction(_ctx(), _stations(x, n, mz=mz, analysis="firstOrder"))
    assert any("FIRST-ORDER" in s and "C1" in s for s in c.notes)
    c, = hc.interaction(_ctx(), _stations(x, n, mz=mz, analysis="secondOrder"))
    assert not any("first-order" in s.lower() for s in c.notes)


def test_round_section_uses_the_resultant_moment_once():
    sec = DesignSection.round_hss(A=5000.0, r=70.0, ratio=30.0, Z=3.0e5, S=2.3e5, J=4.9e7)
    ctx = _ctx(sec)
    Mc = 0.9 * 345.0 * 3.0e5
    Pc = e_compression.flexural_buckling_major(ctx, Demand("U1", Pc=1.0))[0].capacity
    c, = hc.interaction(ctx, _d(Pc=0.5 * Pc, Mrx=3.0e7, Mry=4.0e7))
    assert c.ratio == pytest.approx(0.5 + 8.0 / 9.0 * 5.0e7 / Mc, rel=1e-12) and "Mcy" not in c.inputs
    assert any("resultant" in s for s in c.notes)
    # one moment component only: still an interaction with the axial force
    c, = hc.interaction(ctx, _d(Pc=0.5 * Pc, Mry=4.0e7))
    assert c.ratio == pytest.approx(0.5 + 8.0 / 9.0 * 4.0e7 / Mc, rel=1e-12)


def test_interaction_is_not_checked_when_a_strength_is_missing():
    # torsional buckling cannot be evaluated without Cw -> Pc is not available -> interaction notChecked
    # (Lz = 9000 > Lx = Ly = 6000, so that E4 applies)
    c, = hc.interaction(_ctx(_sec(Cw=None), Lz=9000.0), _d(Pc=1.0e5, Mrx=1.0e8))
    assert c.status == "notChecked" and "torsional buckling" in c.reason and c.demand is None
    # flexure not available (noncompact web -> F4 not implemented)
    c, = hc.interaction(_ctx(_sec(web_ratio=100.0)), _d(Pt=1.0e5, Mrx=1.0e8))
    assert c.status == "notChecked" and "F4" in c.reason
    # a missing strength of an axis without moment does not block
    c, = hc.interaction(_ctx(_sec(Zy=None)), _d(Pt=1.0e5, Mrx=1.0e8))
    assert c.status == "ok" and c.inputs["Mcy"][2].startswith("not needed")
    # the member can then not be reported as passing
    res = design.check_member(_ctx(_sec(Cw=None), Lz=9000.0), [_d(Pc=1.0e5, Mrx=1.0e8)])
    assert res.passed is False and res.status == "incomplete" and any(HC in s for s in res.not_checked)


def test_interaction_through_check_member_governs_and_is_enveloped():
    Pc, Pt, Mcx, Mcy = _hand_strengths()
    d1 = Demand("U1", Pc=200.0e3, extra={"Mrx": 150.0e6, "Mry": 10.0e6})
    d2 = Demand("U2", Pc=400.0e3, extra={"Mrx": 20.0e6, "Mry": 0.0})
    res = design.check_member(_ctx(), [d1, d2])
    c = _by_name(res.checks)[HC]
    v1 = 200.0e3 / Pc + 8.0 / 9.0 * (150.0e6 / Mcx + 10.0e6 / Mcy)
    v2 = 400.0e3 / Pc + 8.0 / 9.0 * (20.0e6 / Mcx)
    assert v1 > v2 and (c.combination, c.ratio) == ("U1", pytest.approx(v1, rel=1e-13))
    assert res.governing is c and res.passed and res.status == "pass"
    # every check of every combination is kept
    assert set(res.by_combination) == {"U1", "U2"}
    assert _by_name(res.by_combination["U2"])[HC].ratio == pytest.approx(v2, rel=1e-13)
    # an interaction above 1 fails the member although every single strength check passes
    res = design.check_member(_ctx(), [Demand("U1", Pc=400.0e3, extra={"Mrx": 250.0e6, "Mry": 0.0})])
    assert all(c.passed for c in res.checks if c.name != HC and not c.advisory and c.status == "ok")
    assert _by_name(res.checks)[HC].passed is False and res.status == "fail" and res.governing.name == HC


# ============================================================================== H3: HSS sections of the hand tests
def _rect_hss(H=280.0, B=200.0, t=10.0, **kw):
    """Rectangular HSS H x B x t (made-up, sharp-cornered properties; flat widths = outside - 3 t, B4.1b(d)).
    280 x 200 x 10: h/t = 25, b/t = 17 -> compact in flexure about either axis (both <= 1.12 sqrt(E/Fy) =
    26.97 as flanges and <= 2.42 sqrt(E/Fy) = 58.3 as webs), nonslender in compression (<= 1.40 sqrt(E/Fy) =
    33.7)."""
    Hi, Bi = H - 2.0 * t, B - 2.0 * t
    Ix, Iy = (B * H ** 3 - Bi * Hi ** 3) / 12.0, (H * B ** 3 - Hi * Bi ** 3) / 12.0
    base = dict(A=H * B - Hi * Bi, H=H, B=B, t=t, Ix=Ix, Iy=Iy, Zx=(B * H ** 2 - Bi * Hi ** 2) / 4.0,
                Zy=(H * B ** 2 - Hi * Bi ** 2) / 4.0, Sx=Ix / (H / 2.0), Sy=Iy / (B / 2.0),
                J=4.0 * ((H - t) * (B - t)) ** 2 * t / (2.0 * (H - t + B - t)))
    base.update(kw)
    return DesignSection.rectangular("rectHSS", **base)


def _round_hss(D=219.0, t=8.0, **kw):
    """Round HSS D x t: D/t = 27.375 <= 0.07 E/Fy = 40.6 (compact, F8)."""
    Di = D - 2.0 * t
    I = PI * (D ** 4 - Di ** 4) / 64.0
    base = dict(A=PI * (D ** 2 - Di ** 2) / 4.0, D=D, t=t, I=I, J=2.0 * I, S=I / (D / 2.0), Z=(D ** 3 - Di ** 3) / 6.0)
    base.update(kw)
    return DesignSection.round_hss(**base)


def _hctx(sec, method="LRFD", L=3000.0, **kw):
    return _ctx(sec, method, L=L, Lx=L, Ly=L, Lz=L, **kw)


ROOT = math.sqrt(E / FY)                               # sqrt(E/Fy) = 24.077


# ============================================================================== H3.1 (a): hand calculations
def test_hand_h3_1_rectangular_hss_torsional_strength_three_branches():
    """H3.1(b), p. 16.1-85/86: Tn = Fcr C (Eq. H3-1) with Fcr by Eq. H3-3, H3-4 or H3-5 from h/t of the LONGER
    side; C by the User Note (= Commentary Eq. C-H3-3) or given; phi_T = 0.90, Omega_T = 1.67."""
    assert 2.45 * ROOT == pytest.approx(58.99, abs=0.005) and 3.07 * ROOT == pytest.approx(73.92, abs=0.005)
    # --- Eq. H3-3: 280 x 200 x 10, longer side h = 280 - 30 = 250, h/t = 25 <= 58.99: Fcr = 0.6 Fy = 207
    # C = 2 (200 - 10)(280 - 10) 10 - 4.5 (4 - pi) 10^3 = 1 026 000 - 3 862.8 = 1 022 137.2 mm3
    C = 2.0 * 190.0 * 270.0 * 10.0 - 4.5 * (4.0 - PI) * 1000.0
    assert C == pytest.approx(1022137.2, abs=0.05)
    Tn = 207.0 * C                                                       # 211.58e6 N mm
    c, n = hc.torsion(_hctx(_rect_hss()), _d(Tr=10.0e6))
    assert c.name == hc.NAME_T and c.status == "ok" and c.dimension == "moment" and not c.advisory
    assert c.clause == "AISC 360-22 H3.1(b), Eq. H3-1, H3-3; H3.1 User Note for C, Eq. C-H3-3; B3.1 Eq. B3-1"
    assert c.nominal == pytest.approx(Tn, rel=1e-13) and c.capacity == pytest.approx(0.90 * Tn, rel=1e-13)
    assert (c.factor, c.factor_name) == (0.90, "phi") and c.ratio == pytest.approx(10.0e6 / (0.90 * Tn), rel=1e-13)
    assert c.details["h/t (longer side)"][0] == pytest.approx(25.0) and c.details["Fcr (Eq. H3-3)"][0] == 207.0
    asd, _ = hc.torsion(_hctx(_rect_hss(), "ASD"), _d(Tr=10.0e6))
    assert asd.capacity == pytest.approx(Tn / 1.67, rel=1e-13) and (asd.factor, asd.factor_name) == (1.67, "Omega")
    assert asd.clause.endswith("B3.2 Eq. B3-2")
    # the longer side governs whichever way the section is turned: 200 deep x 280 wide gives the same strength
    turned, _ = hc.torsion(_hctx(_rect_hss(H=200.0, B=280.0)), _d(Tr=10.0e6))
    assert turned.nominal == pytest.approx(Tn, rel=1e-13) and turned.details["h/t (longer side)"][0] == pytest.approx(25.0)
    # a GIVEN torsional constant is used as given and the User Note is not cited
    given, _ = hc.torsion(_hctx(_rect_hss(C=1.05e6)), _d(Tr=10.0e6))
    assert given.nominal == pytest.approx(207.0 * 1.05e6, rel=1e-13) and "C-H3-3" not in given.clause
    assert given.inputs["C"][0] == 1.05e6 and given.clause == "AISC 360-22 H3.1(b), Eq. H3-1, H3-3; B3.1 Eq. B3-1"
    # --- Eq. H3-4: 400 x 200 x 6: h = 400 - 18 = 382, h/t = 63.667 in (58.99, 73.92]
    # Fcr = 0.6 Fy (2.45 sqrt(E/Fy)) / (h/t) = 207 x 58.989 / 63.667 = 191.79
    lam = 382.0 / 6.0
    Fcr = 0.6 * 345.0 * (2.45 * ROOT) / lam
    C = 2.0 * 194.0 * 394.0 * 6.0 - 4.5 * (4.0 - PI) * 216.0
    assert Fcr == pytest.approx(191.79, abs=0.01) and 58.99 < lam <= 73.92
    c = hc.torsion(_hctx(_rect_hss(H=400.0, B=200.0, t=6.0)), _d(Tr=10.0e6))[0]
    assert "Eq. H3-1, H3-4" in c.clause and c.nominal == pytest.approx(Fcr * C, rel=1e-13)
    assert c.capacity == pytest.approx(0.90 * Fcr * C, rel=1e-13)
    # --- Eq. H3-5: 500 x 200 x 5: h = 485, h/t = 97 in (73.92, 260]: Fcr = 0.458 pi^2 E / 97^2 = 96.08
    Fcr = 0.458 * PI ** 2 * 200000.0 / 97.0 ** 2
    C = 2.0 * 195.0 * 495.0 * 5.0 - 4.5 * (4.0 - PI) * 125.0
    assert Fcr == pytest.approx(96.08, abs=0.01)
    c = hc.torsion(_hctx(_rect_hss(H=500.0, B=200.0, t=5.0)), _d(Tr=10.0e6))[0]
    assert "Eq. H3-1, H3-5" in c.clause and c.nominal == pytest.approx(Fcr * C, rel=1e-13)
    assert c.capacity == pytest.approx(0.90 * Fcr * C, rel=1e-13)
    # --- h/t > 260: no critical stress in H3.1(b) -> notChecked with the torsional moment as demand
    c, = hc.torsion(_hctx(_rect_hss(H=1400.0, B=200.0, t=5.0)), _d(Tr=10.0e6))
    assert c.status == "notChecked" and "260" in c.reason and c.demand == 10.0e6
    # the pure functions, at the limits of the ranges
    assert hc.fcr_rect_h3(E, FY, 2.45 * ROOT) == (pytest.approx(207.0), "H3-3")
    assert hc.fcr_rect_h3(E, FY, 3.07 * ROOT)[1] == "H3-4" and hc.fcr_rect_h3(E, FY, 260.0)[1] == "H3-5"
    assert hc.fcr_rect_h3(E, FY, 260.0001) == (None, "")
    # ... and just ABOVE each limit the next equation applies (the ranges are "<=" at 2.45 and 3.07 sqrt(E/Fy)):
    # h/t = 59.05 > 58.99: Eq. H3-4 = 207 x 58.989 / 59.05 = 206.79;  h/t = 74.0 > 73.92: Eq. H3-5 =
    # 0.458 pi^2 200000 / 74.0^2 = 165.09
    f4, eq4 = hc.fcr_rect_h3(E, FY, 59.05)
    f5, eq5 = hc.fcr_rect_h3(E, FY, 74.0)
    assert 2.45 * ROOT < 59.05 < 2.45 * ROOT * 1.002 and 3.07 * ROOT < 74.0 < 3.07 * ROOT * 1.002
    assert (eq4, eq5) == ("H3-4", "H3-5")
    assert f4 == pytest.approx(206.79, abs=0.01) and f5 == pytest.approx(165.09, abs=0.01)
    # Eq. H3-4 and H3-5 meet at 3.07 sqrt(E/Fy) to the precision of the printed coefficients (0.2 %)
    at = 3.07 * ROOT
    assert 0.6 * FY * 2.45 * ROOT / at == pytest.approx(0.458 * PI ** 2 * E / at ** 2, rel=3e-3)


def test_hand_h3_1_round_hss_torsional_strength_three_branches():
    """H3.1(a), p. 16.1-85: Fcr = the larger of Eq. H3-2a and H3-2b, not more than 0.6 Fy; C = polar moment of
    inertia / radius (Commentary Eq. C-H3-1) or given."""
    # --- compact tube 219 x 8, L = 3000: D/t = 27.375, L/D = 13.699
    # H3-2a: 1.23 E / (sqrt(13.699) x 27.375^1.25) = 246000 / (3.7012 x 62.617) = 1061.5
    # H3-2b: 0.60 E / 27.375^1.5 = 120000 / 143.23 = 837.8          -> both above 0.6 Fy = 207: Fcr = 207
    fa = 1.23 * 200000.0 / (math.sqrt(3000.0 / 219.0) * 27.375 ** 1.25)
    fb = 0.60 * 200000.0 / 27.375 ** 1.5
    assert fa == pytest.approx(1061.5, abs=0.5) and fb == pytest.approx(837.8, abs=0.5)
    # C = pi (219^4 - 203^4) / (32 x 219/2) = = 539 805 mm3
    C = PI * (219.0 ** 4 - 203.0 ** 4) / (32.0 * 219.0 / 2.0)
    assert C == pytest.approx(539805.0, rel=1e-6)
    Tn = 207.0 * C
    c, n = hc.torsion(_hctx(_round_hss()), _d(Tr=5.0e6))
    assert c.name == hc.NAME_T and c.status == "ok"
    assert c.clause == ("AISC 360-22 H3.1(a), Eq. H3-1 with Fcr = 0.6 Fy; Commentary H3.1, Eq. C-H3-1; "
                        "B3.1 Eq. B3-1")
    assert c.nominal == pytest.approx(Tn, rel=1e-13) and c.capacity == pytest.approx(0.90 * Tn, rel=1e-13)
    assert c.details["Fcr (Eq. H3-2a)"][0] == pytest.approx(fa, rel=1e-13)
    assert c.details["Fcr (Eq. H3-2b)"][0] == pytest.approx(fb, rel=1e-13)
    asd = hc.torsion(_hctx(_round_hss(), "ASD"), _d(Tr=5.0e6))[0]
    assert asd.capacity == pytest.approx(Tn / 1.67, rel=1e-13)
    # the User Note value pi (D - t)^2 t / 2 is LARGER than the polar moment / radius and is not used
    note = PI * 211.0 ** 2 * 8.0 / 2.0
    assert note > C and note / C == pytest.approx(1.0364, abs=1e-4)
    assert c.details["C by the User Note of H3.1, pi (D - t)^2 t / 2 (not used)"][0] == pytest.approx(note, rel=1e-13)
    # a GIVEN torsional constant is used as given
    given = hc.torsion(_hctx(_round_hss(C=5.0e5)), _d(Tr=5.0e6))[0]
    assert given.nominal == pytest.approx(207.0 * 5.0e5, rel=1e-13) and "C-H3-1" not in given.clause
    # --- thin tube 400 x 4 (D/t = 100): H3-2b = 120000 / 1000 = 120
    #     L = 8000 (L/D = 20):  H3-2a = 246000 / (4.4721 x 316.23) = 173.95 -> the larger, below 207: governs
    #     L = 40000 (L/D = 100): H3-2a = 246000 / (10 x 316.23) = 77.79    -> H3-2b = 120 governs
    #     L = 4000 (L/D = 10):  H3-2a = 246000 / (3.1623 x 316.23) = 246.0 -> above 207: Fcr = 0.6 Fy
    thin = _round_hss(D=400.0, t=4.0)
    C = PI * (400.0 ** 4 - 392.0 ** 4) / (32.0 * 200.0)
    fa20 = 1.23 * 200000.0 / (math.sqrt(20.0) * 100.0 ** 1.25)
    assert fa20 == pytest.approx(173.95, abs=0.01)
    c = hc.torsion(_hctx(thin, L=8000.0), _d(Tr=5.0e6))[0]
    assert "Eq. H3-1, H3-2a;" in c.clause and "H3-2b" not in c.clause
    assert c.nominal == pytest.approx(fa20 * C, rel=1e-13) and c.capacity == pytest.approx(0.90 * fa20 * C, rel=1e-13)
    c = hc.torsion(_hctx(thin, L=40000.0), _d(Tr=5.0e6))[0]
    assert "Eq. H3-1, H3-2b;" in c.clause and "H3-2a" not in c.clause
    assert c.nominal == pytest.approx(120.0 * C, rel=1e-13) and c.capacity == pytest.approx(0.90 * 120.0 * C, rel=1e-13)
    c = hc.torsion(_hctx(thin, L=4000.0), _d(Tr=5.0e6))[0]
    assert "with Fcr = 0.6 Fy" in c.clause and c.nominal == pytest.approx(207.0 * C, rel=1e-13)
    # pure function: the branch names
    assert hc.fcr_round_h3(E, FY, 100.0, 20.0)[3] == "H3-2a" and hc.fcr_round_h3(E, FY, 100.0, 100.0)[3] == "H3-2b"
    assert hc.fcr_round_h3(E, FY, 100.0, 10.0)[3] == "0.6 Fy" and hc.fcr_round_h3(E, FY, 100.0, None)[0] == 120.0
    # no D/t: not checked, the torsional moment stays as demand
    c, = hc.torsion(_hctx(DesignSection.round_hss(A=5000.0)), _d(Tr=1.0))
    assert c.status == "notChecked" and c.demand == 1.0
    # no Fy: not checked
    assert hc.torsion(_hctx(_round_hss(), Fy=None), _d(Tr=1.0))[0].status == "notChecked"


def test_torsional_constant_formulas_against_direct_integration():
    """C of a round tube = T / (largest shear stress) = polar moment of inertia / outer radius, by numerical
    integration of r^2 dA; the User Note value pi (D - t)^2 t / 2 is the mid-wall approximation and exceeds
    it.  Rectangular: 2 t A0 with the mid-line area A0 of a tube with mid-line corner radius 1.5 t."""
    D, t = 219.0, 8.0
    r = np.linspace(D / 2.0 - t, D / 2.0, 200001)
    Jp = float(np.sum(2.0 * PI * ((r[1:] + r[:-1]) / 2.0) ** 3 * np.diff(r)))
    assert hc.hss_c_round(D, t) == pytest.approx(Jp / (D / 2.0), rel=1e-9)
    assert hc.hss_c_round_user_note(D, t) == pytest.approx(PI * (D - t) ** 2 * t / 2.0, rel=1e-15)
    assert hc.hss_c_round_user_note(D, t) > hc.hss_c_round(D, t)
    H, B, t = 300.0, 200.0, 10.0
    A0 = (B - t) * (H - t) - (4.0 - PI) * (1.5 * t) ** 2          # rectangle less the four corner pieces
    assert hc.hss_c_rect(B, H, t) == pytest.approx(2.0 * t * A0, rel=1e-14)


# ============================================================================== H3.2 (a): hand calculations
def _hss_strengths():
    """Available strengths (LRFD) of the 280 x 200 x 10 HSS of ``_rect_hss`` with L = 3000, by hand."""
    A = 280.0 * 200.0 - 260.0 * 180.0                                   # 9200
    Zx = (200.0 * 280.0 ** 2 - 180.0 * 260.0 ** 2) / 4.0                # (15.68e6 - 12.168e6)/4 = 878e3
    Zy = (280.0 * 200.0 ** 2 - 260.0 * 180.0 ** 2) / 4.0                # (11.2e6 - 8.424e6)/4 = 694e3
    Iy = (280.0 * 200.0 ** 3 - 260.0 * 180.0 ** 3) / 12.0               # (2.24e9 - 1.51632e9)/12 = 60.307e6
    Mcx, Mcy = 0.90 * 345.0 * Zx, 0.90 * 345.0 * Zy                      # Eq. F7-1: 272.619e6, 215.487e6
    Pt = 0.90 * 345.0 * A                                               # Eq. D2-1: 2856.6e3 (rupture 3105e3)
    ry = math.sqrt(Iy / A)                                              # 80.96
    Fe = PI ** 2 * E / (3000.0 / ry) ** 2                               # Eq. E3-4: 1437.7
    Pc = 0.90 * 0.658 ** (345.0 / Fe) * 345.0 * A                       # Eq. E3-2: 2583.6e3
    Vcy = 0.90 * 0.6 * 345.0 * 2.0 * 250.0 * 10.0                       # Eq. G4-1, Cv2 = 1: 931.5e3
    Vcz = 0.90 * 0.6 * 345.0 * 2.0 * 170.0 * 10.0                       # 633.42e3
    Tc = 0.90 * 207.0 * (2.0 * 190.0 * 270.0 * 10.0 - 4.5 * (4.0 - PI) * 1000.0)       # 190.424e6
    assert (A, Zx, Zy) == (9200.0, 878.0e3, 694.0e3)
    assert Pc == pytest.approx(2583.6e3, rel=1e-4) and Tc == pytest.approx(190.424e6, rel=1e-5)
    return Pc, Pt, Mcx, Mcy, Vcy, Vcz, Tc


def test_hand_h3_2_torsion_neglected_up_to_20_percent_of_tc():
    """H3.2, p. 16.1-86: Tr <= 0.2 Tc -> the torsional effects may be neglected and the interaction is that
    of H1; above it Eq. H3-6 applies."""
    Pc, Pt, Mcx, Mcy, Vcy, Vcz, Tc = _hss_strengths()
    limit = 0.2 * Tc                                                    # 38.085e6 N mm
    assert limit == pytest.approx(38.085e6, rel=1e-4)
    ctx = _hctx(_rect_hss())
    c, n = hc.torsion(ctx, _d(Pc=500.0e3, Mrx=60.0e6, Tr=0.9 * limit))
    assert (c.name, n.name) == (hc.NAME_T, hc.NAME_T_NEGLECT)
    assert n.status == "ok" and n.advisory and n.passed and n.clause == "AISC 360-22 H3.2 (threshold Tr <= 0.2 Tc)"
    assert n.capacity == pytest.approx(limit, rel=1e-13) and n.demand == pytest.approx(0.9 * limit, rel=1e-13)
    assert n.ratio == pytest.approx(0.9, rel=1e-12) and n.dimension == "moment" and n.combination == "U1"
    assert any("neglected" in s for s in n.notes)
    # exactly at the threshold the torsion is still neglected ("less than or equal to 20 %")
    assert [x.name for x in hc.torsion(ctx, _d(Tr=limit))] == [hc.NAME_T, hc.NAME_T_NEGLECT]
    # the member: H1 as without torsion, status "pass"
    with_t = design.check_member(ctx, [_d(Pc=500.0e3, Mrx=60.0e6, Tr=0.9 * limit)])
    without = design.check_member(ctx, [_d(Pc=500.0e3, Mrx=60.0e6)])
    h = _by_name(with_t.checks)[HC]
    assert h.ratio == pytest.approx(500.0e3 / (2.0 * Pc) + 60.0e6 / Mcx, rel=1e-12)       # Eq. H1-1b (0.194 < 0.2)
    assert h.ratio == _by_name(without.checks)[HC].ratio and with_t.status == "pass" and with_t.passed
    assert hc.NAME_H3 not in _by_name(with_t.checks)
    # just above the threshold: Eq. H3-6 instead of the record
    names = [x.name for x in hc.torsion(ctx, _d(Pc=500.0e3, Mrx=60.0e6, Tr=1.001 * limit))]
    assert names == [hc.NAME_T, hc.NAME_H3]
    # no torsional moment: no torsion record at all
    assert hc.torsion(ctx, _d(Mrx=1.0e7)) == [] and hc.torsion(ctx, Demand("U1", Pc=1.0)) == []


def test_hand_h3_6_interaction_rectangular_hss():
    """Eq. H3-6, p. 16.1-86: (Pr/Pc + Mrx/Mcx + Mry/Mcy) + (Vr/Vc + Tr/Tc)^2, Vr/Vc the larger of the two
    directions, all terms positive."""
    Pc, Pt, Mcx, Mcy, Vcy, Vcz, Tc = _hss_strengths()
    # compression 500e3, Mrx = 60e6, Mry = 20e6, Vy = 200e3, Vz = 100e3, Tr = 80e6 (Tr/Tc = 0.420 > 0.2):
    # normal = 0.1935 + 0.2201 + 0.0928 = 0.5064; Vy/Vcy = 0.2147 > Vz/Vcz = 0.1579; (0.2147 + 0.4201)^2 = 0.4030
    value = (500.0e3 / Pc + 60.0e6 / Mcx + 20.0e6 / Mcy) + (max(200.0e3 / Vcy, 100.0e3 / Vcz) + 80.0e6 / Tc) ** 2
    assert value == pytest.approx(0.9094, abs=0.0001)
    ctx = _hctx(_rect_hss())
    d = Demand("U1", Pc=500.0e3, Vy=200.0e3, Vz=100.0e3, extra={"Mrx": 60.0e6, "Mry": 20.0e6, "Tr": 80.0e6})
    t, c = hc.torsion(ctx, d)
    assert c.name == hc.NAME_H3 and c.status == "ok" and not c.advisory and c.passed
    assert c.ratio == pytest.approx(value, rel=1e-12) and (c.capacity, c.demand, c.dimension) == (1.0, c.ratio, "dimensionless")
    assert c.clause == "AISC 360-22 H3.2, Eq. H3-6; Chapter E; Chapter F; Chapter G"
    assert c.inputs["Pc"][0] == pytest.approx(Pc, rel=1e-12) and c.inputs["Tc"] == (pytest.approx(Tc), "moment", "derived: " + hc.NAME_T)
    assert c.inputs["Vcy"][0] == pytest.approx(Vcy, rel=1e-13) and c.inputs["Vcz"][0] == pytest.approx(Vcz, rel=1e-13)
    assert c.inputs["Mcx"][0] == pytest.approx(Mcx, rel=1e-13) and c.inputs["Mcy"][0] == pytest.approx(Mcy, rel=1e-13)
    assert c.details["Vr/Vc"][0] == pytest.approx(200.0e3 / Vcy) and c.details["Tr/Tc"][0] == pytest.approx(80.0e6 / Tc)
    # the other shear direction governs Vr/Vc when it is the larger ratio
    d2 = Demand("U1", Pc=500.0e3, Vy=100.0e3, Vz=200.0e3, extra={"Mrx": 60.0e6, "Mry": 20.0e6, "Tr": 80.0e6})
    c2 = hc.torsion(ctx, d2)[1]
    assert c2.ratio == pytest.approx((500.0e3 / Pc + 60.0e6 / Mcx + 20.0e6 / Mcy) + (200.0e3 / Vcz + 80.0e6 / Tc) ** 2,
                                     rel=1e-12)
    # tension: Pc of Chapter D
    d3 = Demand("U1", Pt=800.0e3, Vy=200.0e3, extra={"Mrx": 60.0e6, "Tr": 80.0e6})
    c3 = hc.torsion(ctx, d3)[1]
    assert c3.ratio == pytest.approx((800.0e3 / Pt + 60.0e6 / Mcx) + (200.0e3 / Vcy + 80.0e6 / Tc) ** 2, rel=1e-12)
    assert c3.clause == "AISC 360-22 H3.2, Eq. H3-6; Chapter D; Chapter F; Chapter G"
    # torsion and shear only: the squared term alone; the note gives the unsquared sum (Commentary H3.2)
    d4 = Demand("U1", Vy=300.0e3, extra={"Tr": 120.0e6})
    c4 = hc.torsion(ctx, d4)[1]
    assert c4.ratio == pytest.approx((300.0e3 / Vcy + 120.0e6 / Tc) ** 2, rel=1e-12)
    assert c4.clause == "AISC 360-22 H3.2, Eq. H3-6; Chapter G" and any("under-states" in s for s in c4.notes)
    # ASD: every available strength carries its Omega (1.67 throughout for this section)
    ta, ca = hc.torsion(_hctx(_rect_hss(), "ASD"), Demand("U1", Vy=200.0e3, extra={"Mrx": 60.0e6, "Tr": 80.0e6}))
    k = 1.0 / (0.90 * 1.67)                                             # Rn/Omega = k x phi Rn
    assert ca.ratio == pytest.approx(60.0e6 / (k * Mcx) + (200.0e3 / (k * Vcy) + 80.0e6 / (k * Tc)) ** 2, rel=1e-12)
    # a failing interaction fails the member; the pure function
    bad = design.check_member(ctx, [Demand("U1", Vy=500.0e3, extra={"Mrx": 200.0e6, "Tr": 120.0e6})])
    assert bad.status == "fail" and _by_name(bad.checks)[hc.NAME_H3].passed is False
    assert hc.h3_interaction(-1.0, 4.0, -2.0, 8.0, 3.0, 12.0, 0.25, -5.0, 20.0) == pytest.approx(0.75 + 0.25)
    # a strength that the interaction needs is missing -> notChecked (never evaluated with a missing term)
    c5 = hc.torsion(_hctx(_rect_hss(Zx=None, Sx=None)), d)[1]
    assert c5.name == hc.NAME_H3 and c5.status == "notChecked" and "not available" in c5.reason


def test_hand_h3_6_interaction_round_hss_resultants():
    """Round HSS 219 x 8, L = 3000: one flexural term with the resultant moment and the resultant shear."""
    D, t = 219.0, 8.0
    Di = D - 2.0 * t
    A, Z = PI * (D ** 2 - Di ** 2) / 4.0, (D ** 3 - Di ** 3) / 6.0
    Mc = 0.90 * 345.0 * Z                                               # Eq. F8-1 (compact): 110.6e6
    Vc = 0.90 * 207.0 * A / 2.0                                         # Eq. G5-1 with Fcr = 0.6 Fy: 493.9e3
    Tc = 0.90 * 207.0 * PI * (D ** 4 - Di ** 4) / (32.0 * D / 2.0)      # 100.56e6
    assert Mc == pytest.approx(110.6e6, rel=1e-3) and Vc == pytest.approx(493.9e3, rel=1e-3)
    assert Tc == pytest.approx(100.56e6, rel=1e-4)
    # stations: one point with Mz = 30e6, My = 40e6 (resultant 50e6), Vy = 60e3, Vz = 80e3 (resultant 100e3), T = 50e6
    x = np.array([0.0, 3000.0])
    f = np.zeros((2, 6))
    f[:, 1], f[:, 2], f[:, 3], f[:, 4], f[:, 5] = 60.0e3, 80.0e3, 50.0e6, 40.0e6, 30.0e6
    f[1, 4], f[1, 5] = 40.0e6 + 80.0e3 * 3000.0, 30.0e6 - 60.0e3 * 3000.0   # dMy/dx = Vz, dMz/dx = -Vy
    dd = design.demand_from_stations(x, f, "U1")
    d = Demand("U1", V=dd.V, x_V=dd.x_V, Lv=dd.Lv, extra={"x": x, "forces": f})
    t_, c = hc.torsion(_hctx(_round_hss()), d)
    Mr1 = math.hypot(f[1, 4], f[1, 5])                                  # the far end has the larger moment
    value = Mr1 / Mc + (100.0e3 / Vc + 50.0e6 / Tc) ** 2
    assert c.name == hc.NAME_H3 and c.x == 3000.0 and c.ratio == pytest.approx(value, rel=1e-12)
    assert c.inputs["Vc"][0] == pytest.approx(Vc, rel=1e-12) and "Mcy" not in c.inputs
    assert c.inputs["Mcx"][0] == pytest.approx(Mc, rel=1e-12) and c.inputs["Tc"][0] == pytest.approx(Tc, rel=1e-12)
    assert c.details["Vr/Vc"][0] == pytest.approx(100.0e3 / Vc, rel=1e-12)


def _statics(x, w, e, L, T0=0.0):
    """Simply supported beam, uniform load w acting at eccentricity e, twist held at both ends (plus a
    constant torsional moment T0): station forces (N, Vy, Vz, T, My, Mz)."""
    f = np.zeros((len(x), 6))
    f[:, 1] = -w * (L / 2.0 - x)                                        # dMz/dx = -Vy
    f[:, 3] = w * e * (L / 2.0 - x) + T0
    f[:, 5] = w * x * (L - x) / 2.0
    return f


def _station_demand(x, f):
    dd = design.demand_from_stations(x, f, "U1")
    return Demand("U1", Vy=dd.Vy, x_Vy=dd.x_Vy, Lv_y=dd.Lv_y, Vz=dd.Vz, extra={"x": x, "forces": f})


def test_hand_h3_6_is_evaluated_point_by_point_where_tr_exceeds_the_threshold():
    """The 20 % threshold applied along the member (the reading of Example H.5C): Eq. H3-6 governs at the
    point where it is largest INSIDE the part with Tr >= 0.2 Tc -- compared with a direct evaluation on a
    fine grid from the statics of the beam."""
    Pc, Pt, Mcx, Mcy, Vcy, Vcz, Tc = _hss_strengths()
    ctx = _hctx(_rect_hss(), L=4000.0)
    L, w, e = 4000.0, 50.0, 600.0

    def brute(n=400001):
        xs = np.linspace(0.0, L, n)
        g = _statics(xs, w, e, L)
        val = np.abs(g[:, 5]) / Mcx + (np.abs(g[:, 1]) / Vcy + np.abs(g[:, 3]) / Tc) ** 2
        val[np.abs(g[:, 3]) < 0.2 * Tc] = -1.0
        k = int(np.argmax(val))
        return float(val[k]), float(xs[k])

    # (1) torsion from the eccentric load only: T = 60e6 at the supports (0.315 Tc), zero at midspan; the
    # interaction grows from the support to the point where Tr = 0.2 Tc: x = L/2 - 0.2 Tc/(w e) = 730.5 mm,
    # where M = 59.71e6 (0.2190 Mcx) and V = 63.47e3 (0.0681 Vcy): 0.2190 + (0.0681 + 0.2)^2 = 0.2909
    x = np.linspace(0.0, L, 11)
    t, c = hc.torsion(ctx, _station_demand(x, _statics(x, w, e, L)))
    x_thr = L / 2.0 - 0.2 * Tc / (w * e)
    M, V = w * x_thr * (L - x_thr) / 2.0, w * (L / 2.0 - x_thr)
    value = M / Mcx + (V / Vcy + 0.2) ** 2
    assert x_thr == pytest.approx(730.5, abs=0.05) and value == pytest.approx(0.2909, abs=1e-4)
    assert c.name == hc.NAME_H3 and c.ratio == pytest.approx(value, rel=1e-10)
    assert min(c.x, L - c.x) == pytest.approx(x_thr, rel=1e-10)
    assert c.details["Tr/Tc"][0] == pytest.approx(0.2, rel=1e-10) and c.details["Mrx"][0] == pytest.approx(M, rel=1e-10)
    assert c.ratio == pytest.approx(brute()[0], rel=1e-5)             # the grid stops 0.01 mm short of x_thr
    # the midspan moment (100e6 / Mcx = 0.367) is larger but lies where Tr < 0.2 Tc: Chapter F covers it
    assert c.ratio < 100.0e6 / Mcx and t.demand == pytest.approx(60.0e6)
    # (2) the load without eccentricity and a constant torsional moment of 0.5 Tc: Tr > 0.2 Tc everywhere;
    # the expression M/Mcx + (V/Vcy + 0.5)^2 peaks left of midspan, where dM/dx = V satisfies
    # V/Mcx = 2 (V/Vcy + 0.5) w/Vcy: V = 15.1e3, x = 2000 - V/w = 1698 mm (and its mirror image, 2302 mm)
    # -- between two stations
    T0 = 0.5 * Tc
    V = (w / Vcy) / (1.0 / Mcx - 2.0 * w / Vcy ** 2)
    x_max = L / 2.0 - V / w
    value = w * x_max * (L - x_max) / 2.0 / Mcx + (V / Vcy + 0.5) ** 2
    assert x_max == pytest.approx(1698.0, abs=0.5) and value == pytest.approx(0.6249, abs=1e-4)
    xs = np.array([0.0, 900.0, 2300.0, 3100.0, 4000.0])
    g = _statics(xs, w, 0.0, L, T0)
    t, c = hc.torsion(ctx, _station_demand(xs, g))
    assert c.ratio == pytest.approx(value, rel=1e-10) and min(c.x, L - c.x) == pytest.approx(x_max, abs=0.05)
    at_stations = np.abs(g[:, 5]) / Mcx + (np.abs(g[:, 1]) / Vcy + 0.5) ** 2
    assert c.ratio > at_stations.max() and c.x not in xs


# ============================================================================== H3.3: not implemented (non-HSS)
def test_torsional_shear_stress_formulas_by_numerical_integration():
    """The two formulas of the screening rule for non-HSS members, checked against direct integration (module docstring of
    h_combined): open thin-walled tau = T t/J; closed single cell tau = T/(2 A0 t)."""
    # narrow rectangle b x t, twist rate th: phi = G th (t^2/4 - n^2); T = 2 * integral(phi) dA
    b, t, Gth = 200.0, 12.0, 3.0
    n = np.linspace(-t / 2.0, t / 2.0, 20001)
    phi = Gth * (t ** 2 / 4.0 - n ** 2)
    T = 2.0 * b * float(np.sum((phi[1:] + phi[:-1]) / 2.0 * np.diff(n)))
    tau_max = Gth * t                                  # |d phi/dn| = 2 G th |n| at n = t/2
    Jrect = b * t ** 3 / 3.0
    assert T == pytest.approx(Gth * Jrect, rel=1e-8) and tau_max == pytest.approx(T * t / Jrect, rel=1e-8)
    # I-shape of three rectangles with a common twist rate: tau in the thickest element = T t_max / J
    sec = _sec(J=(2 * 180.0 * 14.0 ** 3 + 360.0 * 9.0 ** 3) / 3.0)
    tau, how = hc.torsional_shear_stress(sec, 1.0e6)
    assert tau == pytest.approx(1.0e6 * 14.0 / sec.J, rel=1e-15) and "max(tf, tw)" in how
    # closed cell: constant shear flow q along the wall mid-line; T = integral q (x dy - y dx) = 2 A0 q
    H, B, tw, q = 300.0, 200.0, 8.0, 5.0
    a, c = (B - tw) / 2.0, (H - tw) / 2.0
    corners = np.array([[a, -c], [a, c], [-a, c], [-a, -c], [a, -c]])
    pts = np.vstack([np.linspace(corners[k], corners[k + 1], 400, endpoint=False) for k in range(4)] + [corners[:1]])
    T = q * float(np.sum(pts[:-1, 0] * np.diff(pts[:, 1]) - pts[:-1, 1] * np.diff(pts[:, 0])))
    assert T == pytest.approx(2.0 * (H - tw) * (B - tw) * q, rel=1e-12)
    box = DesignSection.rectangular("rectHSS", A=7744.0, H=H, B=B, t=tw)
    assert hc.torsional_shear_stress(box, T)[0] == pytest.approx(q / tw, rel=1e-12)       # tau = q / t
    # round tube: A0 = pi (D - t)^2/4
    pipe = DesignSection.round_hss(A=5000.0, D=200.0, t=8.0)
    assert hc.torsional_shear_stress(pipe, 1.0e7)[0] == pytest.approx(1.0e7 / (2 * PI * 192.0 ** 2 / 4 * 8.0), rel=1e-15)
    # no dimensions: cannot be screened
    assert hc.torsional_shear_stress(DesignSection.round_hss(A=5000.0, ratio=25.0), 1.0)[0] is None


def test_torsion_in_a_non_hss_member_is_outside_the_implemented_scope():
    """I-shapes and built-up box sections: H3.3 is not implemented.  The engine's own screening rule (not an
    AISC rule) is all there is, and both of its records say that torsion is outside the implemented scope."""
    sec = _sec()
    limit = 0.01 * 0.6 * 345.0                         # engine rule: 1 % of 0.6 Fy = 2.07 MPa
    T_limit = limit * sec.J / 14.0                     # tau = T tf / J
    # negligible by the engine rule: advisory record, nothing blocks
    c, = hc.torsion(_ctx(), _d(Tr=0.5 * T_limit))
    assert c.name == hc.NAME_TORSION_SCREEN and c.advisory and c.status == "ok" and c.passed
    assert "outside the implemented scope" in c.name
    assert c.ratio == pytest.approx(0.5) and c.capacity == pytest.approx(limit) and c.dimension == "force/length^2"
    assert c.clause == "AISC 360-22 H3.3 (not implemented); engine screening rule" and c.combination == "U1"
    assert any("not an AISC rule" in s for s in c.notes) and any("OUTSIDE THE IMPLEMENTED SCOPE" in s for s in c.notes)
    assert any("H3-7" in s and "H3-8" in s and "H3-9" in s and "warping" in s for s in c.notes)
    res = design.check_member(_ctx(), [_d(Pt=1.0e5, Mrx=1.0e7, Tr=0.5 * T_limit)])
    assert res.passed and res.status == "pass"
    # not negligible: notChecked with the torsional moment as demand
    c, = hc.torsion(_ctx(), _d(Tr=2.0 * T_limit))
    assert c.name == hc.NAME_TORSION and c.status == "notChecked" and c.demand == pytest.approx(2.0 * T_limit)
    assert "OUTSIDE THE IMPLEMENTED SCOPE" in c.reason and "H3.3" in c.reason and "engine rule" in c.reason
    assert c.dimension == "moment" and not c.advisory and c.clause == "AISC 360-22 H3.3 (not implemented)"
    res = design.check_member(_ctx(), [_d(Pt=1.0e5, Mrx=1.0e7, Tr=2.0 * T_limit)])
    assert res.passed is False and res.status == "incomplete" and any("torsion" in s for s in res.not_checked)
    # no torsional moment: no torsion record at all
    assert hc.torsion(_ctx(), _d(Mrx=1.0e7)) == [] and hc.torsion(_ctx(), Demand("U1", Pc=1.0)) == []
    # torque that cannot be screened (no dimensions, or no Fy) is never neglected
    assert hc.torsion(_ctx(_sec(tf=None, tw=None)), _d(Tr=1.0))[0].status == "notChecked"
    assert hc.torsion(_ctx(Fy=None), _d(Tr=1.0))[0].status == "notChecked"
    # from stations: the largest |T| and where it occurs
    c, = hc.torsion(_ctx(), _stations([0.0, 1000.0, 2000.0], [0.0, 0.0, 0.0], t=[0.0, -3.0 * T_limit, T_limit]))
    assert c.demand == pytest.approx(3.0 * T_limit) and c.x == 1000.0
    # a built-up box section is not an HSS: H3.1 / H3.2 are not applied to it, the same engine rule is used
    box = DesignSection.rectangular("box", A=7744.0, H=300.0, B=200.0, t=8.0, Ix=1.0e8, Iy=5.0e7)
    tau_per_T = 1.0 / (2.0 * 292.0 * 192.0 * 8.0)      # tau = T / (2 A0 t)
    c, = hc.torsion(_ctx(box), _d(Tr=0.5 * limit / tau_per_T))
    assert c.name == hc.NAME_TORSION_SCREEN and c.ratio == pytest.approx(0.5)
    assert any("not applied to a built-up box section" in s for s in c.notes)
    c, = hc.torsion(_ctx(box), _d(Tr=2.0 * limit / tau_per_T))
    assert c.name == hc.NAME_TORSION and c.status == "notChecked" and "built-up box" in c.reason
    assert not any(x.name in (hc.NAME_T, hc.NAME_H3, hc.NAME_T_NEGLECT) for x in hc.torsion(_ctx(box), _d(Tr=1.0e6)))


# ============================================================================== Appendix 8, Section 8.1.2
def test_hand_appendix_8_b1_formulas():
    # Eq. A-8-4: Cm = 0.6 - 0.4 (M1/M2), M1/M2 positive for reverse curvature, negative for single curvature.
    # With signed station moments (same sign convention at both ends) equal signs = single curvature.
    assert hc.cm_a_8_4(100.0, 100.0) == pytest.approx(0.6 + 0.4)            # uniform moment: M1/M2 = -1 -> 1.0
    assert hc.cm_a_8_4(100.0, -100.0) == pytest.approx(0.6 - 0.4)           # full reverse curvature: +1 -> 0.2
    assert hc.cm_a_8_4(0.0, 80.0) == pytest.approx(0.6)                     # one end moment zero
    assert hc.cm_a_8_4(-50.0, 100.0) == pytest.approx(0.6 - 0.4 * 0.5)      # reverse, M1/M2 = +0.5 -> 0.4
    assert hc.cm_a_8_4(100.0, -50.0) == pytest.approx(0.4)                  # order of the ends does not matter
    with pytest.raises(ValueError):
        hc.cm_a_8_4(0.0, 0.0)
    # Eq. A-8-5: Pe1 = pi^2 EI*/Lc1^2: E = 200000, I = 1e8, Lc1 = 5000 -> 7.8957e6 N
    Pe1 = hc.pe1_a_8_5(200000.0 * 1.0e8, 5000.0)
    assert Pe1 == pytest.approx(PI ** 2 * 2.0e13 / 25.0e6) and 7.89e6 < Pe1 < 7.90e6
    # Eq. A-8-3: B1 = Cm/(1 - alpha Pr/Pe1) >= 1: Cm = 1, Pr = Pe1/5 -> 1.25; ASD alpha = 1.6 -> 1/(1 - 0.32)
    assert hc.b1_a_8_3(1.0, 1.0, Pe1 / 5.0, Pe1) == pytest.approx(1.25)
    assert hc.b1_a_8_3(1.0, 1.6, Pe1 / 5.0, Pe1) == pytest.approx(1.0 / 0.68)
    assert hc.b1_a_8_3(0.4, 1.0, Pe1 / 5.0, Pe1) == 1.0                     # 0.5 -> not less than 1
    assert hc.b1_a_8_3(1.0, 1.0, Pe1, Pe1) == math.inf                      # alpha Pr >= Pe1: not covered
    # the engine does NOT amplify: a first-order demand is checked as given
    Pc, Pt, Mcx, Mcy = _hand_strengths()
    c, = hc.interaction(_ctx(), _d(Pc=200.0e3, Mrx=150.0e6, analysisType="firstOrder"))
    assert c.ratio == pytest.approx(200.0e3 / Pc + 8.0 / 9.0 * 150.0e6 / Mcx, rel=1e-13)


# ============================================================================== tier F (b): Design Examples v16.0
@pytest.mark.parametrize("method", ["LRFD", "ASD"])
def test_design_example_h1b_interaction_with_tabulated_strengths(method):
    """Example H.1B (H-4 to H-5, PDF 266-267): W14x99, Eq. H1-1a with the available strengths the example
    takes from Manual Table 6-1 (no section property is listed, so only Chapter H is reproduced)."""
    ex = example("H.1B")
    i, p = ex["inputs"][method], ex["printed"][method]
    assert_printed(i["Pr"] / i["Pc"], p["Pr_over_Pc"], "Pr/Pc")
    value, eq = hc.h1_interaction(i["Pr"], i["Pc"], i["Mrx_kipft"], i["Mcx_kipft"], i["Mry_kipft"], i["Mcy_kipft"])
    assert eq == "H1-1a"
    assert_printed(value, p["interaction"], "Eq. H1-1a")


@pytest.mark.parametrize("method", ["LRFD", "ASD"])
def test_design_example_h3_tension_and_biaxial_flexure(method):
    """Example H.3 (H-8 to H-11, PDF 270-273): W14x82, tension + biaxial flexure through the engine's checks
    (D2-1, F2-2 with the listed Lp / Lr, F6-1, H1-1b).  Cb = 1.41 is the example's value (it includes the
    optional H1.2 increase, which the engine does not apply by itself) and is given as the design variable."""
    ex = example("H.3")
    i, p = ex["inputs"], ex["printed"]
    r, q = i[method], p[method]
    # --- the example's Eq. H1-2 arithmetic (independent of the engine): Pey and the Cb factors
    Pey = PI ** 2 * i["E"] * i["Iy"] / (i["Lb_ft"] * FT) ** 2
    assert_printed(Pey, p["Pey"], "Pey (Eq. H1-2)")
    assert_printed(math.sqrt(1.0 + 1.0 * i["LRFD"]["Pr"] / Pey), p["Cb_factor_LRFD"], "Cb factor LRFD")
    assert_printed(math.sqrt(1.0 + 1.6 * i["ASD"]["Pr"] / Pey), p["Cb_factor_ASD"], "Cb factor ASD")
    assert_printed(p["Cb_factor_LRFD"] * i["Cb_table"], i["Cb_used"], "Cb used")
    # --- strengths
    factor = 0.90 if method == "LRFD" else 1.0 / 1.67
    Pn = i["Fy"] * i["Ag"]                                                  # Eq. D2-1
    assert_printed(Pn, p["Pn"], "Pn")
    Mp = i["Fy"] * i["Zx"]
    assert_printed(Mp, p["Mp_kipin"], "Mp")
    Mnx = ff.inelastic_ltb(i["Cb_used"], Mp, i["Fy"], i["Sx"], i["Lb_ft"], i["Lp_ft"], i["Lr_ft"])      # Eq. F2-2
    assert_printed(Mnx, p["Mnx_kipin"], "Mnx")
    assert_printed(Mnx / FT, p["Mnx_kipft"], "Mnx")
    Mny = ff.mp_minor(i["Fy"], i["Zy"], i["Sy"])                            # Eq. F6-1
    assert_printed(Mny, p["Mny_kipin"], "Mny")
    assert_printed(Mny / FT, p["Mny_kipft"], "Mny")
    assert_printed(factor * Pn, q["Pc"], "Pc")
    assert_printed(factor * Mnx / FT, q["Mcx_kipft"], "Mcx")
    assert_printed(factor * Mny / FT, q["Mcy_kipft"], "Mcy")
    assert_printed(r["Pr"] / (factor * Pn), q["Pr_over_Pc"], "Pr/Pc")
    value, eq = hc.h1_interaction(r["Pr"], factor * Pn, r["Mrx_kipft"] * FT, factor * Mnx, r["Mry_kipft"] * FT,
                                  factor * Mny)
    assert eq == "H1-1b"
    assert_printed(value, q["interaction"], "Eq. H1-1b")
    # --- the same through the limit-state functions of the engine: the D2 and F6 checks and the H1.2 check
    # (Lb = 0 in the context so that Mcx is supplied by Eq. F2-2 above through a section whose Zx gives Mnx)
    root = math.sqrt(i["E"] / i["Fy"])
    sec = DesignSection.i_shape("rolled", A=i["Ag"], Zx=Mnx / i["Fy"], Zy=i["Zy"], Sy=i["Sy"],
                                flange_ratio=0.5 * 0.38 * root, web_ratio=0.5 * 3.76 * root)
    ctx = DesignContext(member="H.3", section=sec, method=method, E=i["E"], G=11200.0, Fy=i["Fy"], Fu=65.0,
                        L=i["Lb_ft"] * FT, Lx=None, Ly=None, Lz=None, Lb=0.0)
    c, = hc.interaction(ctx, Demand(method, Pt=r["Pr"], extra={"Mrx": r["Mrx_kipft"] * FT, "Mry": r["Mry_kipft"] * FT}))
    assert c.name == HT and "Eq. H1-1b" in c.clause
    assert_printed(c.ratio, q["interaction"], "H1.2 check")
    assert c.ratio == pytest.approx(value, rel=1e-12) and c.passed


@pytest.mark.parametrize("method", ["LRFD", "ASD"])
def test_design_example_h4_compression_biaxial_flexure_with_b1(method):
    """Example H.4 (H-12 to H-15, PDF 274-277): W10x33; first-order moments amplified by B1 (Eq. A-8-3, A-8-5,
    Cm = 1.0), F2-2 with the listed Lp / Lr and Cb, F6-1, Eq. H1-1b with Pc from Manual Table 6-1."""
    ex = example("H.4")
    i, p = ex["inputs"], ex["printed"]
    r, q = i[method], p[method]
    Lc1 = i["Lc1_ft"] * FT
    Pe1x, Pe1y = hc.pe1_a_8_5(i["E"] * i["Ix"], Lc1), hc.pe1_a_8_5(i["E"] * i["Iy"], Lc1)      # Eq. A-8-5, EI* = EI
    assert_printed(Pe1x, p["Pe1x"], "Pe1x")
    assert_printed(Pe1y, p["Pe1y"], "Pe1y")
    B1x = hc.b1_a_8_3(i["Cm"], r["alpha"], r["Pr"], Pe1x)                   # Eq. A-8-3
    B1y = hc.b1_a_8_3(i["Cm"], r["alpha"], r["Pr"], Pe1y)
    assert_printed(B1x, q["B1x"], "B1x")
    assert_printed(B1y, q["B1y"], "B1y")
    Mrx, Mry = B1x * r["Mx1_kipft"], B1y * r["My1_kipft"]
    assert_printed(Mrx, q["Mrx_kipft"], "B1x Mx")
    assert_printed(Mry, q["Mry_kipft"], "B1y My")
    factor = 0.90 if method == "LRFD" else 1.0 / 1.67
    Mp = i["Fy"] * i["Zx"]
    assert_printed(Mp, p["Mp_kipin"], "Mp")
    Mnx = ff.inelastic_ltb(i["Cb"], Mp, i["Fy"], i["Sx"], i["Lb_ft"], i["Lp_ft"], i["Lr_ft"])            # Eq. F2-2
    assert_printed(Mnx, p["Mnx_kipin"], "Mnx")
    assert_printed(Mnx / FT, p["Mnx_kipft"], "Mnx")
    Mny = ff.mp_minor(i["Fy"], i["Zy"], i["Sy"])                            # Eq. F6-1
    assert_printed(Mny, p["Mny_kipin"], "Mny")
    assert_printed(Mny / FT, p["Mny_kipft"], "Mny")
    assert_printed(factor * Mnx / FT, q["Mcx_kipft"], "Mcx")
    assert_printed(factor * Mny / FT, q["Mcy_kipft"], "Mcy")
    assert_printed(r["Pr"] / r["Pc"], q["Pr_over_Pc"], "Pr/Pc")
    value, eq = hc.h1_interaction(r["Pr"], r["Pc"], Mrx * FT, factor * Mnx, Mry * FT, factor * Mny)
    assert eq == "H1-1b"
    assert_printed(value, q["interaction"], "Eq. H1-1b")


# ============================================================================== tier F (b): H.5A, H.5B, H.5C (H3)
METHODS_H5 = [("LRFD", "phiTn"), ("ASD", "Tn_over_Omega")]


def _tube_area(H, B, t):
    return H * B - (H - 2.0 * t) * (B - 2.0 * t)


def _h5_ctx(sec, method, i, L):
    return DesignContext(member="H5", section=sec, method=method, E=i["E"], G=11200.0, Fy=i["Fy"], Fu=None, L=L,
                         Lx=L, Ly=L, Lz=L, Lb=L)


@pytest.mark.parametrize("method,key", METHODS_H5)
@pytest.mark.parametrize("constant", ["listed", "derived"])
def test_design_example_h5a_rectangular_hss_torsional_strength(method, key, constant):
    """Example H.5A (H-16, PDF 278): HSS6x4x1/4, h/t = 22.8 <= 2.45 sqrt(E/Fy) = 59.0 -> Fcr = 0.6 Fy = 30.0
    ksi (Eq. H3-3), Tn = Fcr C = 303 kip-in. (Eq. H3-1), 273 / 181 kip-in.
    "listed": C = 10.1 in.3 as the example lists it.  "derived": no C given, so the engine takes the User Note
    value C = 2 (B - t)(H - t) t - 4.5 (4 - pi) t^3 with the listed t and the nominal 6 x 4 in. (10.07 in.3)."""
    ex = example("H.5A")
    i, p = ex["inputs"], ex["printed"]
    extra = {"C": i["C"]} if constant == "listed" else {}
    sec = DesignSection.rectangular("rectHSS", A=_tube_area(i["H"], i["B"], i["t"]), H=i["H"], B=i["B"], t=i["t"],
                                    h_ratio=i["h_t"], b_ratio=i["b_t"], **extra)
    c = hc.torsion(_h5_ctx(sec, method, i, 96.0), Demand(method, extra={"Tr": 10.0}))[0]
    assert c.name == hc.NAME_T and c.status == "ok" and "Eq. H3-1, H3-3" in c.clause
    assert ("C-H3-3" in c.clause) == (constant == "derived")
    assert c.details["h/t (longer side)"][0] == i["h_t"]                 # "h/t > b/t: h/t governs"
    assert_printed(c.details["2.45 sqrt(E/Fy)"][0], p["limit_2_45"], "H.5A 2.45 sqrt(E/Fy)")
    assert_printed(c.details["Fcr (Eq. H3-3)"][0], p["Fcr"], "H.5A Fcr")
    assert_printed(c.nominal, p["Tn"], "H.5A Tn")
    assert_printed(c.capacity, p[key], f"H.5A {method}")
    assert c.factor == (0.90 if method == "LRFD" else 1.67)


@pytest.mark.parametrize("method,key", METHODS_H5)
@pytest.mark.parametrize("constant", ["listed", "derived"])
def test_design_example_h5b_round_hss_torsional_strength(method, key, constant):
    """Example H.5B (H-18, H-19, PDF 280-281): HSS5.000x0.250, 14 ft: Eq. H3-2a = 133 ksi, Eq. H3-2b = 175
    ksi, both above 0.6 Fy = 30.0 ksi; Tn = 239 kip-in., 215 / 143 kip-in.
    "listed": C = 7.95 in.3 as the example lists it.  "derived": no C given, so the engine takes the polar
    moment of inertia over the radius, C = pi (D^4 - Di^4)/(32 D/2), with the listed t and D = 5.00 in.
    (7.948 in.3)."""
    ex = example("H.5B")
    i, p = ex["inputs"], ex["printed"]
    D, t = i["D"], i["t"]
    extra = {"C": i["C"]} if constant == "listed" else {}
    sec = DesignSection.round_hss(A=PI * (D ** 2 - (D - 2.0 * t) ** 2) / 4.0, D=D, t=t, ratio=i["D_t"], **extra)
    c = hc.torsion(_h5_ctx(sec, method, i, i["L_ft"] * FT), Demand(method, extra={"Tr": 10.0}))[0]
    assert c.name == hc.NAME_T and c.status == "ok" and "Eq. H3-1 with Fcr = 0.6 Fy" in c.clause
    assert ("C-H3-1" in c.clause) == (constant == "derived")
    assert_printed(c.details["Fcr (Eq. H3-2a)"][0], p["Fcr_H3_2a"], "H.5B Eq. H3-2a")
    assert_printed(c.details["Fcr (Eq. H3-2b)"][0], p["Fcr_H3_2b"], "H.5B Eq. H3-2b")
    assert_printed(c.details["Fcr"][0], p["Fcr"], "H.5B Fcr")
    assert_printed(c.nominal, p["Tn"], "H.5B Tn")
    assert_printed(c.capacity, p[key], f"H.5B {method}")


def test_design_example_h5b_is_not_reproduced_with_the_user_note_constant():
    """Why the engine does not take the User Note value of C for a round HSS: with pi (D - t)^2 t / 2 the
    nominal strength of Example H.5B would be 30.0 x 8.317 = 249.5 kip-in., 4.4 % above the printed 239
    kip-in. -- outside the one tolerance policy of these tests (1 %)."""
    from design_examples import REL_TOL
    ex = example("H.5B")
    i, p = ex["inputs"], ex["printed"]
    Tn = 0.6 * i["Fy"] * hc.hss_c_round_user_note(i["D"], i["t"])
    assert Tn / p["Tn"] == pytest.approx(1.044, abs=0.001) and Tn / p["Tn"] - 1.0 > REL_TOL
    assert 0.6 * i["Fy"] * hc.hss_c_round(i["D"], i["t"]) == pytest.approx(p["Tn"], rel=REL_TOL)


def _h5c(method):
    """Example H.5C: the section with the listed properties (C of Example H.5A), the context and the beam's
    force diagrams by statics: simply supported, twist held at both ends, uniform load at 6 in."""
    ex = example("H.5C")
    i = ex["inputs"]
    H, B, t = i["H"], i["B"], i["t"]
    Ix = (B * H ** 3 - (B - 2.0 * t) * (H - 2.0 * t) ** 3) / 12.0       # not listed; decides the stronger axis only
    sec = DesignSection.rectangular("rectHSS", A=i["Ag"], H=H, B=B, t=t, h_ratio=i["h_t"], b_ratio=i["b_t"], Ix=Ix,
                                    ry=i["ry"], Zx=i["Zx"], J=i["J"], C=i["C"])
    L = i["span_ft"] * FT
    return ex, _h5_ctx(sec, method, i, L), i[method]["w_kip_per_ft"] / FT, i["eccentricity_in"], L


@pytest.mark.parametrize("method", ["LRFD", "ASD"])
def test_design_example_h5c_interaction_at_the_support(method):
    """Example H.5C (H-20 to H-23, PDF 282-285): at the supports Vr = 11.0 / 7.36 kips and Tr = 66.2 / 44.2
    kip-in.; Tr/Tc = 0.242 / 0.244 > 0.2, Eq. H3-6 = 0.166 / 0.168."""
    ex, ctx, w, e, L = _h5c(method)
    p = ex["printed"][method]
    Vr, Tr = w * L / 2.0, w * L * e / 2.0
    assert_printed(Vr, p["Vr_support"], "H.5C Vr at the support")
    assert_printed(Tr, p["Tr_support"], "H.5C Tr at the support")
    t, c = hc.torsion(ctx, Demand(method, Vy=Vr, extra={"Tr": Tr}))
    assert (t.name, c.name) == (hc.NAME_T, hc.NAME_H3) and c.status == "ok" and c.passed
    assert_printed(t.capacity, p["Tc"], "H.5C Tc")
    assert_printed(t.ratio, p["Tr_over_Tc_support"], "H.5C Tr/Tc")
    assert_printed(c.inputs["Vcy"][0], p["Vc"], "H.5C Vc")
    assert c.clause == "AISC 360-22 H3.2, Eq. H3-6; Chapter G"
    assert_printed(c.ratio, p["interaction_support"], "H.5C Eq. H3-6 at the support")


def _h5c_stations(method, a=0.0, b=1.0, n=17):
    ex, ctx, w, e, L = _h5c(method)
    x = np.linspace(a * L, b * L, n)
    f = _statics(x, w, e, L)
    dd = design.demand_from_stations(x, f, method)
    d = Demand(method, Vy=dd.Vy, x_Vy=dd.x_Vy, Lv_y=dd.Lv_y, extra={"x": x, "forces": f})
    return ex["printed"][method], ctx, d, L


@pytest.mark.parametrize("method", ["LRFD", "ASD"])
def test_design_example_h5c_interaction_where_tr_is_20_percent_of_tc(method):
    """Example H.5C (H-23, H-24, PDF 285-286): "the location with the largest bending moment required to be
    considered in the interaction" is where Tr = 0.2 Tc = 54.6 / 36.2 kip-in.; there Vr = 9.07 / 6.03 kips
    and Eq. H3-6 = 0.333 / 0.340.  The engine is given the force diagrams of the beam at 17 stations and
    finds that point as the governing one.  (The distance x to that point and the moment there: next test.)"""
    p, ctx, d, L = _h5c_stations(method)
    t, c = hc.torsion(ctx, d)
    assert c.name == hc.NAME_H3 and c.status == "ok" and c.passed
    assert c.details["Tr/Tc"][0] == pytest.approx(0.2, rel=1e-9)
    assert_printed(c.details["0.2 Tc"][0], p["threshold_0_2Tc"], "H.5C Tr = 0.2 Tc")
    assert_printed(c.details["Vy"][0], p["Vr_at_x"], "H.5C Vr at x")
    assert_printed(c.inputs["Mcx"][0], p["Mc_kipin"], "H.5C Mc")
    assert_printed(c.ratio, p["interaction_at_x"], "H.5C Eq. H3-6 at x")
    assert c.clause == "AISC 360-22 H3.2, Eq. H3-6; Chapter F; Chapter G"
    # the value at the support (previous test) is smaller: the point where Tr = 0.2 Tc governs
    assert c.ratio > p["interaction_support"] * 1.5


@pytest.mark.parametrize("method", [
    "LRFD",
    pytest.param("ASD", marks=pytest.mark.xfail(strict=True, reason=(
        "QUARANTINED, diagnosis: the example obtains x from the difference of two torsional moments rounded to "
        "three figures, (44.2 - 36.2)/(1.84 x 6) = 0.725 ft; with the unrounded 44.16 and 0.2 x 303/1.67 = 36.29 "
        "kip-in. the same expression gives 0.713 ft, 1.6 % less, and the moment at that point is 57.4 instead "
        "of the printed 58.2 kip-in. (1.4 % less).  The printed threshold, Vr and interaction value at that "
        "point are reproduced within the policy (previous test).  The tolerance is not changed.")))])
def test_design_example_h5c_distance_to_the_point_where_tr_is_20_percent_of_tc(method):
    """Example H.5C (H-24, PDF 286): x = 0.700 / 0.725 ft from the support and Mr = 84.6 / 58.2 kip-in.
    there."""
    p, ctx, d, L = _h5c_stations(method)
    c = hc.torsion(ctx, d)[1]
    x = min(c.x, L - c.x) / FT
    failures = []
    for value, printed, what in ((x, p["x_ft"], "H.5C x"), (c.details["Mrx"][0], p["Mr_at_x_kipin"], "H.5C Mr at x")):
        try:
            assert_printed(value, printed, what)
        except AssertionError as exc:
            failures.append(str(exc))
    assert not failures, "; ".join(failures)


@pytest.mark.parametrize("method", ["LRFD", "ASD"])
def test_design_example_h5c_remainder_of_the_beam_torsion_neglected(method):
    """Example H.5C (H-24, PDF 286), closing note: the remainder of the beam, where Tr <= 0.2 Tc, is checked
    without torsion.  For that part of the beam (0.75 ft to 7.25 ft) the engine records the rule of H3.2 with
    the threshold the example prints, 0.20 Tc = 54.6 / 36.2 kip-in., and produces no Eq. H3-6 check."""
    p, ctx, d, L = _h5c_stations(method, 0.75 / 8.0, 7.25 / 8.0)
    t, n = hc.torsion(ctx, d)
    assert (t.name, n.name) == (hc.NAME_T, hc.NAME_T_NEGLECT)
    assert n.clause == "AISC 360-22 H3.2 (threshold Tr <= 0.2 Tc)" and n.advisory and n.passed
    assert_printed(n.capacity, p["threshold_0_2Tc"], "H.5C 0.2 Tc")
    assert n.demand < n.capacity
    res = design.check_member(ctx, [d])
    names = [c.name for c in res.checks]
    assert hc.NAME_H3 not in names and ff.NAME_Y["x"] in names and gs.NAME_VY in names
    assert res.status == "pass"

