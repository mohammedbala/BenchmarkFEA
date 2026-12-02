"""Warping torsion in the second-order, stiffness-reduction and buckling paths.

Torsion stays first order and uncoupled in member axes (THEORY.md section 18.9): the axial force does
not enter the torsion equation.  What is tested: consistency with the first-order analysis where the
theory says the two must agree, the 0.8 factor on E Cw together with G J, and that the paths run and
pass their invariants with shared warping degrees of freedom and subdivided members."""
import copy
import math

import numpy as np
import pytest

from benchfea.model import build_model
from benchfea.solve.analysis import analyze
from warping_reference import beam, stiffnesses

SUP = {"N0": {"type": "fixed", "warping": "fixed"}}


def combo(doc):
    model = build_model(doc)
    return model, analyze(model).combinations["C"]


def torsion_loads(n):
    return [{"type": "nodal", "node": f"N{n}", "Mx": 3.0e5},
            {"type": "memberTorque", "member": "M0", "m1": 40.0, "m2": 120.0, "start": 0.2, "end": 0.9},
            {"type": "memberPoint", "member": f"M{n - 1}", "direction": "x", "kind": "moment", "value": -2.0e5,
             "position": 0.35}]


def close(a, b, rel=1e-9):
    scale = max(float(np.abs(b).max()), 1e-300)
    return float(np.abs(a - b).max()) <= rel * scale


@pytest.mark.parametrize("n", [1, 3])
def test_second_order_without_axial_force_is_the_first_order_solution(n):
    """No axial force anywhere: the second-order analysis must return the first-order results, for the
    twist, the bimoment and the two torque parts as for everything else."""
    first = beam(n, loads=torsion_loads(n), supports=SUP)
    second = copy.deepcopy(first)
    second["combinations"]["C"]["analysisType"] = "secondOrder"
    _, a = combo(first)
    _, b = combo(second)
    assert close(b.displacements, a.displacements)
    for mid in a.members:
        ta, tb = a.members[mid].torsion, b.members[mid].torsion
        assert ta.warping == tb.warping
        for name in ("rx", "psi", "B", "Tsv", "Tw", "end_bimoments"):
            assert close(getattr(tb, name), getattr(ta, name)), (mid, name)
        assert close(b.members[mid].forces[:, 3], a.members[mid].forces[:, 3])
    assert b.invariants.passed and b.converged
    assert b.bimoment_reactions.keys() == a.bimoment_reactions.keys() == {"N0"}
    for key, v in a.bimoment_reactions["N0"].items():
        assert b.bimoment_reactions["N0"][key] == pytest.approx(v, rel=1e-9)


@pytest.mark.parametrize("axial", [-2.0e5, 3.0e5])
def test_axial_force_does_not_enter_the_torsion(axial):
    """A cantilever with an axial end force (compression or tension), a transverse load and torque: in
    the second-order analysis the bending changes, the torsion of the member is the first-order one."""
    loads = torsion_loads(1) + [{"type": "nodal", "node": "N1", "Fx": axial, "Fz": -2000.0}]
    first = beam(1, loads=loads, supports=SUP)
    second = copy.deepcopy(first)
    second["combinations"]["C"]["analysisType"] = "secondOrder"
    _, a = combo(first)
    _, b = combo(second)
    ma, mb = a.members["M0"], b.members["M0"]
    assert not close(mb.forces[:, 5], ma.forces[:, 5], 1e-3)                  # second-order bending moments differ
    for name in ("rx", "psi", "B", "Tsv", "Tw", "end_bimoments"):
        assert close(getattr(mb.torsion, name), getattr(ma.torsion, name)), name
    assert close(mb.forces[:, 3], ma.forces[:, 3])
    assert b.invariants.passed


def test_subdivided_member_with_varying_axial_force():
    """An axial line load makes the solver cut the member into pieces (doubled until converged); the
    pieces are continuous in warping, so the torsion is that of the uncut member."""
    loads = torsion_loads(1) + [{"type": "memberDistributed", "member": "M0", "direction": "x", "w1": -60.0},
                                {"type": "nodal", "node": "N1", "Fz": -1500.0}]
    first = beam(1, loads=loads, supports=SUP)
    second = copy.deepcopy(first)
    second["combinations"]["C"]["analysisType"] = "secondOrder"
    _, a = combo(first)
    _, b = combo(second)
    assert b.solver["secondOrder"]["subdivisions"]["M0"] >= 4
    for name in ("rx", "psi", "B", "Tsv", "Tw", "end_bimoments"):
        assert close(getattr(b.members["M0"].torsion, name), getattr(a.members["M0"].torsion, name), 1e-8), name
    assert b.members["M0"].torsion.warping == ("fixed", "free")
    assert b.invariants.passed and b.converged


def test_alpha_scaling_divides_the_torsion_results():
    first = beam(2, loads=torsion_loads(2), supports=SUP)
    second = copy.deepcopy(first)
    second["combinations"]["C"]["analysisType"] = "secondOrder"
    second["analysis"]["alpha"] = 1.6
    _, a = combo(first)
    _, b = combo(second)
    assert b.alpha == 1.6
    for mid in a.members:
        for name in ("rx", "psi", "B", "Tsv", "Tw", "end_bimoments"):
            assert close(getattr(b.members[mid].torsion, name), getattr(a.members[mid].torsion, name)), (mid, name)


def test_stiffness_reduction_applies_the_same_factor_to_gj_and_ecw():
    """AISC 360-22 C2.3(a): 0.8 on all stiffnesses that contribute to stability; tau_b only on the flexural
    stiffness.  With G J and E Cw both times 0.8 the ratio k^2 = G J / E Cw is unchanged, so the torques
    and bimoments of a member with given end torque are unchanged and its twists are divided by 0.8."""
    doc = beam(2, loads=torsion_loads(2), supports=SUP)
    doc["combinations"]["C"]["analysisType"] = "secondOrder"
    plain = copy.deepcopy(doc)
    doc["combinations"]["C"]["stiffnessReduction"] = True
    doc["analysis"]["stiffnessReduction"] = {"tauB": "none"}
    model, a = combo(plain)
    _, b = combo(doc)
    GJ, EC = stiffnesses(model)
    for mid in a.members:
        ta, tb = a.members[mid].torsion, b.members[mid].torsion
        assert ta.GJ == pytest.approx(GJ) and ta.ECw == pytest.approx(EC)
        assert tb.GJ == pytest.approx(0.8 * GJ, rel=1e-14) and tb.ECw == pytest.approx(0.8 * EC, rel=1e-14)
        assert close(tb.B, ta.B) and close(tb.Tsv, ta.Tsv) and close(tb.Tw, ta.Tw)
        assert close(tb.rx, ta.rx / 0.8) and close(tb.psi, ta.psi / 0.8)
    assert b.invariants.passed


def test_first_order_combination_with_stiffness_reduction_and_warping():
    doc = beam(2, loads=torsion_loads(2), supports=SUP)
    doc["combinations"]["C"]["stiffnessReduction"] = True
    doc["analysis"]["stiffnessReduction"] = {"tauB": 0.9}
    _, c = combo(doc)
    plain = beam(2, loads=torsion_loads(2), supports=SUP)
    _, a = combo(plain)
    assert close(c.members["M0"].torsion.B, a.members["M0"].torsion.B)
    assert close(c.members["M0"].torsion.rx, a.members["M0"].torsion.rx / 0.8)
    assert c.invariants.passed


def test_buckling_analysis_runs_with_warping_members():
    """Flexural buckling of a column whose torsion includes warping (continuous through a mid node):
    the factor is the Euler load of the cantilever, as with uniform torsion -- torsion and bending are
    uncoupled in the member, and torsional / lateral-torsional buckling is not part of the analysis."""
    L = 3000.0
    factors = {}
    for torsion in ("uniform", "warping"):
        doc = beam(2, L=L, torsion=torsion, loads=[{"type": "nodal", "node": "N2", "Fx": -1.0e5}],
                   supports={"N0": {"type": "fixed"}}, analysis={"buckling": {"combinations": ["C"], "modes": 2}})
        model = build_model(doc)
        res = analyze(model)
        factors[torsion] = res.buckling["C"].factors
        sec = model.sections["S"]
        euler = math.pi ** 2 * 200000.0 * sec.Iy / (2.0 * L) ** 2 / 1.0e5
        assert factors[torsion][0] == pytest.approx(euler, rel=1e-6)
        assert res.buckling["C"].modes.shape == (2, 3, 6)
    assert np.allclose(factors["uniform"], factors["warping"], rtol=1e-9)


def test_refused_combination_beyond_the_critical_load_with_warping_members():
    doc = beam(2, loads=[{"type": "nodal", "node": "N2", "Fx": -5.0e6}, {"type": "nodal", "node": "N2", "Mx": 1.0e5}],
               supports={"N0": {"type": "fixed", "warping": "fixed"}})
    doc["combinations"]["C"]["analysisType"] = "secondOrder"
    with pytest.raises(Exception) as e:
        analyze(build_model(doc))
    assert "stability.beyond-critical-load" in [p.code for p in e.value.problems]
    assert "buckling factor ~ 0." in str(e.value)
