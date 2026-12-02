"""Warping torsion in the frame analysis (``analysis.torsion = "warping"``): identities with uniform
torsion, the joint rule, small frames against references that do not use the engine's torsion code,
releases, mechanisms and the invariants.  Theory: docs/THEORY.md section 18."""
import copy
import json
import math

import numpy as np
import pytest

from benchfea.model import build_model
from benchfea.problems import ModelUnstable
from benchfea.solve import invariants as inv
from benchfea.solve.analysis import LinearAnalysis, analyze
from benchfea.solve.errors import ModelRefused
from benchfea.solve.warping import member_state, resolve
from warping_reference import E, G, beam, bvp, bvp_member, stiffnesses

TORQUE = [{"type": "nodal", "node": "N1", "Mx": 1.0e6}]


def run(doc):
    model = build_model(doc)
    return model, analyze(model)


def combo(doc, cid="C"):
    model, res = run(doc)
    return model, res.combinations[cid]


def strip(document):
    """A results document without the entries that exist only with warping torsion."""
    d = copy.deepcopy(document)
    d.pop("formatVersion")
    d["unitLabels"] = {k: v for k, v in d["unitLabels"].items() if k in ("length", "rotation", "force", "moment")}
    d["defaultsUsed"] = [x for x in d["defaultsUsed"] if "warping" not in x["path"] and x["path"] != "/analysis/torsion"]
    for c in d["combinations"].values():
        c.pop("bimomentReactions", None)
        for m in c["members"].values():
            m.pop("torsion", None)
            for name in ("rx", "psi", "B", "Tsv", "Tw"):
                m["stations"].pop(name, None)
    return d


def frame(torsion="warping", warping=None, second_order=False, reduction=False, buckling=False, loads=None):
    """A portal with an outrigger: the beams b1, b2 are collinear (continuous by the auto rule); the
    eccentric load on the outrigger twists them."""
    doc = {
        "formatVersion": "1.1.0", "units": {"force": "N", "length": "mm"}, "conventions": {"verticalAxis": "Z"},
        "nodes": {"A": {"x": 0, "y": 0, "z": 0}, "B": {"x": 0, "y": 0, "z": 4000}, "C": {"x": 3000, "y": 0, "z": 4000},
                  "D": {"x": 6000, "y": 0, "z": 4000}, "E": {"x": 6000, "y": 0, "z": 0},
                  "F": {"x": 3000, "y": 2500, "z": 4000}},
        "supports": {"A": {"type": "fixed"}, "E": {"type": "fixed"}},
        "materials": {"steel": {"E": E, "G": G, "Fy": 345.0}},
        "sections": {"S": {"type": "I", "d": 300.0, "bf": 150.0, "tf": 10.0, "tw": 7.0},
                     "T": {"type": "box", "H": 200.0, "B": 150.0, "t": 8.0}},
        "members": {"c1": {"i": "A", "j": "B", "section": "S", "material": "steel"},
                    "b1": {"i": "B", "j": "C", "section": "S", "material": "steel"},
                    "b2": {"i": "C", "j": "D", "section": "S", "material": "steel"},
                    "c2": {"i": "E", "j": "D", "section": "S", "material": "steel"},
                    "out": {"i": "C", "j": "F", "section": "T", "material": "steel"}},
        "loadCases": {"A": {"loads": loads if loads is not None else [
            {"type": "nodal", "node": "F", "Fz": -20000.0}, {"type": "nodal", "node": "B", "Fz": -100000.0},
            {"type": "nodal", "node": "D", "Fz": -100000.0}, {"type": "nodal", "node": "B", "Fx": 10000.0}]}},
        "combinations": {"C": {"factors": {"A": 1.0}, "analysisType": "secondOrder" if second_order else "firstOrder"}},
        "analysis": {"torsion": torsion}}
    if reduction:
        doc["combinations"]["C"]["stiffnessReduction"] = True
    if buckling:
        doc["analysis"]["buckling"] = {"combinations": ["C"], "modes": 2}
    for mid, v in (warping or {}).items():
        doc["members"][mid]["warping"] = v
    return doc


ALL_FREE = {mid: {"i": "free", "j": "free"} for mid in ("c1", "b1", "b2", "c2")}


# ------------------------------------------------------------------------- identities with uniform
def test_default_is_uniform_and_a_1_0_file_is_unchanged():
    old = beam(2, torsion=None, loads=TORQUE, version="1.0.0")
    stated = beam(2, torsion="uniform", loads=TORQUE, version="1.1.0")
    silent = beam(2, torsion=None, loads=TORQUE, version="1.1.0")
    m0, r0 = run(old)
    m1, r1 = run(stated)
    m2, r2 = run(silent)
    assert m0.analysis.torsion == m2.analysis.torsion == "uniform"
    d0, d1, d2 = r0.to_document(m0), r1.to_document(m1), r2.to_document(m2)
    assert d0["formatVersion"] == d1["formatVersion"] == "1.0.0"
    # a 1.0 file reports no default it could not have set; a silent 1.1 file reports it
    assert not [x for x in d0["defaultsUsed"] if x["path"] == "/analysis/torsion"]
    assert [x for x in d2["defaultsUsed"] if x["path"] == "/analysis/torsion"] == [
        {"path": "/analysis/torsion", "value": "uniform", "reason": x["reason"]}
        for x in d2["defaultsUsed"] if x["path"] == "/analysis/torsion"] != []
    assert not [x for x in d1["defaultsUsed"] if x["path"] == "/analysis/torsion"]
    for d in (d1, d2):
        d["defaultsUsed"] = [x for x in d["defaultsUsed"] if x["path"] != "/analysis/torsion"]
        assert json.dumps(d, sort_keys=True) == json.dumps(d0, sort_keys=True)
    assert all(m.torsion is None for m in r0.combinations["C"].members.values())
    assert r0.combinations["C"].torsion is None


@pytest.mark.parametrize("second_order,reduction", [(False, False), (True, False), (True, True)])
def test_all_ends_free_is_bit_identical_to_uniform(second_order, reduction):
    """Warping free at both ends and no torque inside: the condensed warping member is G J / L, and the
    engine then uses the St. Venant member itself -- first order, second order, stiffness reduction and
    buckling give the same numbers bit for bit."""
    mu, ru = run(frame("uniform", None, second_order, reduction, buckling=True))
    mw, rw = run(frame("warping", ALL_FREE, second_order, reduction, buckling=True))
    du, dw = ru.to_document(mu), rw.to_document(mw)
    assert dw["formatVersion"] == "1.1.0" and du["formatVersion"] == "1.0.0"
    assert json.dumps(strip(dw), sort_keys=True) == json.dumps(strip(du), sort_keys=True)
    c = rw.combinations["C"]
    for mid in ALL_FREE:
        t = c.members[mid].torsion
        assert t.warping == ("free", "free") and not t.B.any() and not t.Tw.any() and not t.end_bimoments.any()
        assert np.array_equal(t.Tsv, c.members[mid].forces[:, 3])
        assert np.array_equal(t.psi, c.members[mid].forces[:, 3] / t.GJ)
    assert c.members["out"].torsion is None and "out" in c.torsion["uniform"]          # a box keeps uniform torsion


def test_auto_rule_without_any_continuous_pair_is_uniform_too():
    # a single member between two supports: both ends "auto" -> free
    mu, ru = run(beam(1, torsion="uniform", loads=[{"type": "nodal", "node": "N1", "Fz": -1.0e4}],
                      supports={"N0": {"type": "fixed"}}))
    mw, rw = run(beam(1, torsion="warping", loads=[{"type": "nodal", "node": "N1", "Fz": -1.0e4}],
                      supports={"N0": {"type": "fixed"}}))
    assert json.dumps(strip(rw.to_document(mw)), sort_keys=True) == json.dumps(strip(ru.to_document(mu)), sort_keys=True)
    assert rw.combinations["C"].members["M0"].torsion.sources[0].startswith("auto: no other member end")


# ------------------------------------------------------------------------------- the joint rule
def test_joint_rule_cases():
    def ends(doc):
        w = resolve(build_model(doc))
        return {k: (v.condition, v.partner) for k, v in w.ends.items()}, w

    e, w = ends(beam(3, loads=TORQUE))
    assert w.n == 2
    assert e[("M0", "i")] == ("free", None) and e[("M0", "j")] == ("continuous", ("M1", "i"))
    assert e[("M1", "j")] == ("continuous", ("M2", "i")) and e[("M2", "j")] == ("free", None)
    # reversed member: still continuous (the shared rate of twist has the same sign in both members)
    e, w = ends(beam(3, loads=TORQUE, reverse=(1,)))
    assert e[("M0", "j")] == ("continuous", ("M1", "j")) and e[("M1", "i")] == ("continuous", ("M2", "i"))
    # roll by 180 degrees keeps the web plane, 90 degrees does not
    assert ends(beam(2, loads=TORQUE, roll={"M1": 180.0}))[1].n == 1
    e, w = ends(beam(2, loads=TORQUE, roll={"M1": 90.0}))
    assert w.n == 0 and e[("M0", "j")] == ("free", None)
    # stated conditions win; the partner of a stated end is free
    e, w = ends(beam(2, loads=TORQUE, warping={"M0": {"j": "fixed"}}))
    assert w.n == 0 and e[("M0", "j")] == ("fixed", None) and e[("M1", "i")] == ("free", None)
    # a twist release or spring at the joined end: no continuity
    e, w = ends(beam(2, loads=TORQUE, releases={"M1": {"i": {"rx": {"spring": 1.0e9}}}}))
    assert w.n == 0 and w.ends[("M1", "i")].source == "auto: the twist of this end is released or spring-connected"
    # a different section: no continuity
    doc = beam(2, loads=TORQUE)
    doc["sections"]["S2"] = {"type": "I", "d": 320.0, "bf": 150.0, "tf": 10.0, "tw": 7.0}
    doc["members"]["M1"]["section"] = "S2"
    assert ends(doc)[1].n == 0
    # a rigid end offset: never continuous
    doc = beam(2, loads=TORQUE)
    doc["members"]["M1"]["offsets"] = {"i": [100.0, 0.0, 0.0]}
    assert ends(doc)[1].n == 0
    # a third collinear member end at the node makes the pair ambiguous: all free
    doc = beam(2, loads=TORQUE)
    doc["members"]["M2"] = {"i": "N1", "j": "N2", "section": "S", "material": "steel"}
    e, w = ends(doc)
    assert w.n == 0 and "more than one" in w.ends[("M0", "j")].source
    # a warping-fixed support fixes the auto ends at its node, also a pair that would be continuous
    doc = beam(2, loads=[{"type": "memberTorque", "member": "M0", "m1": 100.0}],
               supports={"N0": {"type": "fixed", "warping": "fixed"}, "N1": {"dofs": {"rx": "fixed"}, "warping": "fixed"},
                         "N2": {"type": "fixed"}})
    e, w = ends(doc)
    assert w.n == 0 and [e[k][0] for k in (("M0", "i"), ("M0", "j"), ("M1", "i"), ("M1", "j"))] == \
        ["fixed", "fixed", "fixed", "free"]
    assert w.ends[("M0", "j")].source == "support:N1"
    # uniform torsion: nothing is resolved
    assert not resolve(build_model(beam(2, torsion="uniform", loads=TORQUE))).active


# --------------------------------------------------------------- frames against other solutions
def test_two_member_beam_with_joint_torque_against_bvp():
    """Twist held at both ends (warping free there), torque at the middle joint: by symmetry each half
    is phi(0) = 0, B(0) = 0, psi(L) = 0, T = M/2."""
    model, c = combo(beam(2, L=3000.0, loads=TORQUE))
    GJ, EC = stiffnesses(model)
    ref = bvp(GJ, EC, 1500.0, lambda a, b: [a[0], a[2] / 1e8, b[1] * 1e3, (b[3] - 0.5e6) / 1e6])
    m0, t = c.members["M0"], c.members["M0"].torsion
    assert t.warping == ("free", "continuous") and t.partners == (None, "M1:i")
    for k, x in enumerate(m0.x):
        phi, psi, B, T_ = ref(x)
        assert t.rx[k] == pytest.approx(phi, rel=1e-9, abs=1e-12)
        assert t.psi[k] == pytest.approx(psi, rel=1e-9, abs=1e-14)
        assert t.B[k] == pytest.approx(B, rel=1e-9, abs=1e-3)
        assert m0.forces[k, 3] == pytest.approx(0.5e6, rel=1e-12)
        assert t.Tsv[k] + t.Tw[k] == pytest.approx(m0.forces[k, 3], rel=1e-12)
    assert c.displacements[1, 3] == pytest.approx(ref(1500.0)[0], rel=1e-10)
    # bimoment balance at the shared warping DOF and continuity of B
    t1 = c.members["M1"].torsion
    assert t.end_bimoments[1] + t1.end_bimoments[0] == pytest.approx(0.0, abs=1e-6 * abs(t.end_bimoments[1]))
    assert t.B[-1] == pytest.approx(t1.B[0], rel=1e-12)
    assert c.invariants.passed


@pytest.mark.parametrize("support_warping", ["free", "fixed"])
def test_single_member_with_distributed_and_concentrated_torque_against_bvp(support_warping):
    """One member, twist held at both ends, warping free or fixed there; a partial linear distributed
    torque and a concentrated torque inside the member (not at a node)."""
    L = 4000.0
    loads = [{"type": "memberTorque", "member": "M0", "m1": 200.0, "m2": 500.0, "start": 0.25, "end": 0.75},
             {"type": "memberPoint", "member": "M0", "direction": "x", "kind": "moment", "value": 3.0e5,
              "position": 0.6}]
    sup = {"N0": {"type": "fixed", "warping": support_warping}, "N1": {"type": "fixed", "warping": support_warping}}
    model, c = combo(beam(1, L=L, loads=loads, supports=sup))
    GJ, EC = stiffnesses(model)

    free = support_warping == "free"
    ref = bvp_member(GJ, EC, L, np.zeros(4), [(0.6 * L, 3.0e5)], [(0.25 * L, 0.75 * L, 200.0, 500.0)], free=(free, free))
    mr, t = c.members["M0"], c.members["M0"].torsion
    assert t.warping == (support_warping, support_warping)
    sides = [-1] * len(mr.x)
    for k in range(1, len(mr.x)):
        if mr.x[k] == mr.x[k - 1]:                                             # the two stations at the point torque
            sides[k] = +1
    sides[-1] = +1
    refs = np.array([ref(x, side) for x, side in zip(mr.x, sides)])
    for arr, col, name in ((t.rx, 0, "rx"), (t.psi, 1, "psi"), (t.B, 2, "B"), (mr.forces[:, 3], 3, "T")):
        assert np.abs(arr - refs[:, col]).max() < 1e-7 * np.abs(refs[:, col]).max(), name
    assert c.invariants.passed
    if support_warping == "fixed":
        assert c.bimoment_reactions == {"N0": {"M0:i": t.end_bimoments[0]}, "N1": {"M0:j": t.end_bimoments[1]}}
        assert t.end_bimoments[0] == pytest.approx(-refs[0, 2], rel=1e-8)
        assert t.sources == ("support", "support")
    else:
        assert c.bimoment_reactions == {} and not t.end_bimoments.any()


def test_member_with_an_unshared_fixed_end_is_a_member_with_j_eff():
    """A member with warping fixed at an end that no other member shares, and no torque inside, is
    exactly a St. Venant member with J_eff = J / (1 - tanh(kL) / (kL)) (one end) or
    J / (1 - tanh(kL/2) / (kL/2)) (both ends): the frame solution of the warping model equals that of a
    uniform-torsion model with these J (computed here, independent of the engine's torsion module)."""
    warping = {"b1": {"i": "fixed", "j": "free"}, "b2": {"i": "free", "j": "fixed"}, "c1": {"i": "fixed", "j": "fixed"},
               "c2": {"i": "free", "j": "free"}}
    mw, cw = combo(frame("warping", warping))
    sec = mw.sections["S"]
    k = math.sqrt(G * sec.J / (E * sec.Cw))
    doc = frame("uniform")
    props = {"type": "properties", "A": sec.A, "Iy": sec.Iy, "Iz": sec.Iz, "Asy": sec.Asy, "Asz": sec.Asz}
    for mid, L, both in (("b1", 3000.0, False), ("b2", 3000.0, False), ("c1", 4000.0, True)):
        z = k * L / 2 if both else k * L
        doc["sections"]["S_" + mid] = {**props, "J": sec.J / (1.0 - math.tanh(z) / z)}
        doc["members"][mid]["section"] = "S_" + mid
    mu, cu = combo(doc)
    assert np.abs(cw.displacements - cu.displacements).max() < 1e-10 * np.abs(cu.displacements).max()
    assert np.abs(cw.reactions - cu.reactions).max() < 1e-10 * np.abs(cu.reactions).max()
    for mid in cw.members:
        assert np.abs(cw.members[mid].forces - cu.members[mid].forces).max() < 1e-9 * np.abs(cu.members[mid].forces).max()
    t = cw.members["b1"].torsion
    assert t.warping == ("fixed", "free") and abs(t.end_bimoments[0]) > 0.0 and t.end_bimoments[1] == 0.0
    assert cw.invariants.passed


@pytest.mark.parametrize("pieces", [2, 3, 5])
def test_member_cut_in_collinear_pieces_gives_the_same_answer(pieces):
    """A member split by the user into collinear members (warping continuous by the auto rule) is the
    uncut member: twist, rate of twist, bimoment and torque agree at the common positions."""
    L = 3600.0
    sup = {"N0": {"type": "fixed", "warping": "fixed"}}
    one = beam(1, L=L, supports=sup, loads=[
        {"type": "nodal", "node": "N1", "Mx": 2.0e5, "Fz": -500.0},
        {"type": "memberTorque", "member": "M0", "m1": 60.0, "m2": 60.0}],
        analysis={"resultStations": 2 * 3 * 5 * 2 + 1})
    cut = beam(pieces, L=L, supports=sup, loads=[
        {"type": "nodal", "node": f"N{pieces}", "Mx": 2.0e5, "Fz": -500.0}] + [
        {"type": "memberTorque", "member": f"M{k}", "m1": 60.0, "m2": 60.0} for k in range(pieces)],
        analysis={"resultStations": 60 // pieces + 1})
    m1, c1 = combo(one)
    m2, c2 = combo(cut)
    assert c1.displacements[-1] == pytest.approx(c2.displacements[-1], rel=1e-9, abs=1e-14)
    whole = c1.members["M0"]
    for k in range(pieces):
        part = c2.members[f"M{k}"]
        for row, x in enumerate(part.x):
            n = int(np.argmin(np.abs(whole.x - (x + k * L / pieces))))
            assert abs(whole.x[n] - (x + k * L / pieces)) < 1e-9 * L
            for name in ("rx", "psi", "B", "Tsv", "Tw"):
                a, b = getattr(whole.torsion, name), getattr(part.torsion, name)
                assert b[row] == pytest.approx(a[n], rel=1e-8, abs=1e-8 * np.abs(a).max()), (name, k, row)
            assert part.forces[row, 3] == pytest.approx(whole.forces[n, 3], rel=1e-9)
    assert c2.invariants.passed


def test_reversed_member_and_roll_do_not_change_the_physics():
    loads = [{"type": "nodal", "node": "N1", "Mx": 4.0e5}, {"type": "nodal", "node": "N2", "Mx": -1.0e5}]
    sup = {"N0": {"type": "fixed", "warping": "fixed"}, "N3": {"type": "fixed"}}
    _, ref = combo(beam(3, loads=loads, supports=sup))
    for kw in ({"reverse": (1,)}, {"roll": {"M1": 180.0}}, {"reverse": (0, 2), "roll": {"M2": 180.0}}):
        _, c = combo(beam(3, loads=loads, supports=sup, **kw))
        assert np.abs(c.displacements - ref.displacements).max() < 1e-10 * np.abs(ref.displacements).max()
        assert np.abs(c.reactions - ref.reactions).max() < 1e-10 * np.abs(ref.reactions).max()
        for k in range(3):
            a, b = ref.members[f"M{k}"], c.members[f"M{k}"]
            rev = k in kw.get("reverse", ())
            # reversed local x: the twist about local x, the torque and the bimoment change sign, psi does not;
            # the stations run the other way
            order = slice(None, None, -1) if rev else slice(None)
            sgn = -1.0 if rev else 1.0
            assert np.abs(b.torsion.B[order] - sgn * a.torsion.B).max() < 1e-9 * np.abs(a.torsion.B).max()
            assert np.abs(b.torsion.psi[order] - a.torsion.psi).max() < 1e-9 * np.abs(a.torsion.psi).max()
            assert np.abs(b.torsion.rx[order] - sgn * a.torsion.rx).max() < 1e-9 * np.abs(a.torsion.rx).max()
            assert np.abs(b.forces[order, 3] - a.forces[:, 3]).max() < 1e-9 * np.abs(a.forces[:, 3]).max()
        assert c.invariants.passed


def test_roll_by_90_degrees_breaks_the_continuity_and_changes_the_answer():
    _, a = combo(beam(2, loads=TORQUE))
    _, b = combo(beam(2, loads=TORQUE, roll={"M1": 90.0}))
    assert b.members["M0"].torsion.warping == ("free", "free")
    assert abs(b.displacements[1, 3]) > 1.5 * abs(a.displacements[1, 3])      # free ends: the St. Venant twist


def test_skew_frame_with_offsets_and_diaphragm_passes_every_invariant():
    doc = frame("warping")
    doc["nodes"]["F"] = {"x": 3900.0, "y": 2100.0, "z": 4600.0}                # skew outrigger
    doc["members"]["b2"]["offsets"] = {"j": [-150.0, 0.0, 0.0]}                # rigid end zone at the column
    doc["members"]["out"]["section"] = "S"
    doc["members"]["out"]["orientation"] = {"roll": 25.0}
    doc["constraints"] = {"floor": {"type": "rigidDiaphragm", "master": "C", "slaves": ["B", "D"]}}
    doc["loadCases"]["A"]["loads"] += [
        {"type": "memberTorque", "member": "b1", "m1": 80.0, "m2": 20.0, "start": 0.1},
        {"type": "memberPoint", "member": "b2", "direction": "x", "kind": "moment", "value": 3.0e5, "position": 0.4},
        {"type": "memberDistributed", "member": "out", "direction": "Z", "w1": -4.0}]
    model, res = run(doc)
    c = res.combinations["C"]
    assert c.invariants.passed, [(ch.name, ch.value) for ch in c.invariants.checks if not ch.passed]
    assert c.members["b1"].torsion.warping == ("free", "continuous")
    assert c.members["b2"].torsion.warping == ("continuous", "free")
    assert all(ch.passed for ch in inv.superposition_check(model))
    assert inv.reciprocity_check(model).passed
    # the field of the results can be evaluated anywhere and reproduces the stations
    st = member_state(model, res, "C", "b1")
    t = c.members["b1"].torsion
    for k, x in enumerate(c.members["b1"].x[1:-1], start=1):
        v = st.at(x, -1)
        assert v.B == pytest.approx(t.B[k], rel=1e-9, abs=1e-9 * np.abs(t.B).max())
        assert v.psi == pytest.approx(t.psi[k], rel=1e-9, abs=1e-9 * np.abs(t.psi).max())


# ------------------------------------------------------------------------- releases and springs
def test_twist_release_with_warping():
    """A twist release acts on the twist only: the member carries no torque, and its warping-fixed end
    carries no bimoment either (nothing twists it)."""
    doc = beam(2, loads=TORQUE, warping={"M0": {"i": "fixed"}}, releases={"M0": {"j": {"rx": True}}})
    _, c = combo(doc)
    m0 = c.members["M0"]
    assert not m0.forces[:, 3].any() and not m0.torsion.B.any() and m0.end_forces[3] == 0.0 == m0.end_forces[9]
    assert c.members["M1"].forces[0, 3] == pytest.approx(-1.0e6, rel=1e-12)
    assert c.invariants.passed


@pytest.mark.parametrize("spring", [1.0e3, 1.0e8, 1.0e11, 1.0e16, 1.0e22])
def test_twist_spring_in_series_with_the_warping_member(spring):
    """Twist spring at end j of a member with warping fixed at i, free at j: the flexibilities add,
    1 / K = 1 / k_spring + L / (G J_eff).  Any spring stiffness (soft or stiff against the member)."""
    L = 2500.0
    doc = beam(1, L=L, supports={"N0": {"type": "fixed", "warping": "fixed"}},
               loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e6}],
               releases={"M0": {"j": {"rx": {"spring": spring}}}})
    model, c = combo(doc)
    GJ, EC = stiffnesses(model)
    z = L * math.sqrt(GJ / EC)
    flex = 1.0 / spring + L * (1.0 - math.tanh(z) / z) / GJ
    assert c.displacements[1, 3] == pytest.approx(1.0e6 * flex, rel=1e-10)
    t = c.members["M0"].torsion
    assert t.rx[-1] == pytest.approx(1.0e6 * (flex - 1.0 / spring), rel=1e-8)      # beam side of the spring
    assert c.members["M0"].forces[-1, 3] == pytest.approx(1.0e6, rel=1e-10)
    assert c.invariants.passed


def test_flexural_release_says_nothing_about_warping():
    a = resolve(build_model(beam(2, loads=TORQUE)))
    b = resolve(build_model(beam(2, loads=TORQUE, releases={"M1": {"i": {"ry": True, "rz": True}}},
                                 supports={"N0": {"type": "fixed"}, "N1": {"dofs": {"uy": "fixed", "uz": "fixed"}},
                                           "N2": {"type": "fixed"}})))
    assert {k: v.condition for k, v in a.ends.items()} == {k: v.condition for k, v in b.ends.items()}


# ----------------------------------------------------------------------------------- mechanisms
def test_twist_released_at_both_ends_is_refused_as_before():
    doc = beam(2, loads=TORQUE, releases={"M0": {"i": {"rx": True}, "j": {"rx": True}}})
    codes = {}
    for torsion in ("uniform", "warping"):
        doc["analysis"]["torsion"] = torsion
        with pytest.raises(Exception) as e:
            run(copy.deepcopy(doc))
        codes[torsion] = sorted(p.code for p in e.value.problems)
    assert codes["uniform"] == codes["warping"] and codes["warping"]


def test_spinning_member_is_diagnosed_with_the_warping_dofs_present():
    """Twist released at the supports: the beam can spin about its axis.  The diagnosis is the one of
    uniform torsion, although the system now holds an extra (warping) degree of freedom."""
    out = {}
    for torsion in ("uniform", "warping"):
        doc = beam(2, torsion=torsion, loads=TORQUE,
                   supports={"N0": {"type": "pinned"}, "N2": {"type": "pinned"}})
        with pytest.raises(ModelUnstable) as e:
            run(doc)
        out[torsion] = e.value.diagnosis.to_dict()
    assert out["warping"]["nFreeDofs"] == out["uniform"]["nFreeDofs"] + 1
    for d in out.values():
        d.pop("nFreeDofs")
    assert out["warping"] == out["uniform"]
    assert out["warping"]["nMechanisms"] == 1 and "rotation" in out["warping"]["modes"][0]["motion"]


def test_warping_restraint_does_not_hide_a_mechanism_and_adds_none():
    # warping fixed at a support whose twist is free: still a mechanism (warping restraint is no twist restraint)
    doc = beam(1, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0}],
               supports={"N0": {"type": "pinned", "warping": "fixed"}, "N1": {"type": "pinned", "warping": "fixed"}})
    with pytest.raises(ModelUnstable):
        run(doc)
    # twist held at one end only: stable with every combination of warping conditions
    for wi in ("free", "fixed"):
        for wj in ("free", "fixed"):
            doc = beam(1, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e5}], supports={"N0": {"type": "fixed"}},
                       warping={"M0": {"i": wi, "j": wj}})
            _, c = combo(doc)
            assert c.invariants.passed


# ------------------------------------------------------------------------------------ invariants
def test_invariants_and_linearity_checks_with_shared_warping_dofs():
    doc = beam(4, loads=[{"type": "nodal", "node": "N1", "Mx": 4.0e5}, {"type": "nodal", "node": "N3", "Mx": -1.0e5},
                         {"type": "memberTorque", "member": "M1", "m1": 100.0, "m2": 300.0}],
               supports={"N0": {"type": "fixed", "warping": "fixed"}, "N4": {"type": "fixed"}})
    doc["loadCases"]["Q"] = {"loads": [{"type": "memberPoint", "member": "M2", "direction": "x", "kind": "moment",
                                        "value": 2.0e5, "position": 0.3}]}
    doc["combinations"]["C"]["factors"] = {"A": 1.2, "Q": 1.6}
    model, res = run(doc)
    c = res.combinations["C"]
    assert LinearAnalysis(model).structure.nw == 3
    names = [ch.name for ch in c.invariants.checks]
    assert c.invariants.passed and "joint equilibrium" in names
    joint = next(ch for ch in c.invariants.checks if ch.name == "joint equilibrium")
    assert "shared warping degree of freedom" in joint.detail
    assert all(ch.passed for ch in inv.superposition_check(model))
    assert inv.reciprocity_check(model, max_pairs=40).passed
    # bimoment balance at every shared DOF, from the reported end bimoments
    for k in range(3):
        a, b = c.members[f"M{k}"].torsion, c.members[f"M{k + 1}"].torsion
        scale = max(abs(a.end_bimoments[1]), 1.0)
        assert abs(a.end_bimoments[1] + b.end_bimoments[0]) < 1e-9 * scale


def test_a_wrong_bimoment_is_caught_by_the_joint_check(monkeypatch):
    from benchfea.solve import element
    original = element.MemberElement._recover_torsion

    def wrong(self, rec, ue, loads, stations, u_warp):
        original(self, rec, ue, loads, stations, u_warp)
        if self.id == "M0":
            rec.warping_forces = rec.warping_forces * 1.01
    monkeypatch.setattr(element.MemberElement, "_recover_torsion", wrong)
    with pytest.raises(ModelRefused) as e:
        run(beam(2, loads=TORQUE))
    assert "solve.invariant-failed" in e.value.codes and "joint equilibrium" in str(e.value)


# -------------------------------------------------------------- distributed torque, both theories
def test_distributed_torque_with_uniform_torsion():
    """T' = -m; twist from G J phi' = T: cantilever under a uniform torque m."""
    L, m = 2000.0, 150.0
    doc = beam(1, L=L, torsion="uniform", supports={"N0": {"type": "fixed"}},
               loads=[{"type": "memberTorque", "member": "M0", "m1": m}], analysis={"resultStations": 5})
    model, c = combo(doc)
    GJ, _ = stiffnesses(model)
    mr = c.members["M0"]
    assert np.allclose(mr.forces[:, 3], m * (L - mr.x), rtol=1e-12, atol=1e-9)
    assert c.displacements[1, 3] == pytest.approx(m * L * L / (2.0 * GJ), rel=1e-12)
    assert c.reactions[0, 3] == pytest.approx(-m * L, rel=1e-12)
    assert c.invariants.passed
    # the same load in a second-order combination (torsion stays first order)
    doc["combinations"]["C"]["analysisType"] = "secondOrder"
    doc["loadCases"]["A"]["loads"].append({"type": "nodal", "node": "N1", "Fx": -1.0e4})
    _, c2 = combo(doc)
    assert np.allclose(c2.members["M0"].forces[:, 3], mr.forces[:, 3], rtol=1e-10, atol=1e-6)
    assert c2.displacements[1, 3] == pytest.approx(c.displacements[1, 3], rel=1e-10)
    assert c2.invariants.passed


def test_partial_linear_torque_is_split_like_any_line_load():
    L = 2000.0
    doc = beam(1, L=L, torsion="uniform", loads=[{"type": "memberTorque", "member": "M0", "m1": 100.0, "m2": 400.0,
                                                  "start": 500.0, "end": 1500.0, "positionType": "absolute"}])
    model, c = combo(doc)
    mr = c.members["M0"]
    assert {500.0, 1500.0} <= set(mr.x.tolist())                               # stations at the ends of the load
    total = 0.5 * (100.0 + 400.0) * 1000.0
    assert mr.forces[0, 3] - mr.forces[-1, 3] == pytest.approx(total, rel=1e-12)
    assert c.reactions[0, 3] + c.reactions[1, 3] == pytest.approx(-total, rel=1e-12)
    assert c.invariants.passed


def test_torque_on_a_truss_member_is_refused():
    doc = beam(2, loads=[{"type": "memberTorque", "member": "M1", "m1": 1.0}])
    doc["members"]["M1"]["type"] = "truss"
    with pytest.raises(Exception) as e:
        build_model(doc)
    assert "load.torque-on-truss" in [p.code for p in e.value.problems]


# ------------------------------------------------------------- design data never touch analysis
def test_design_variables_do_not_change_the_warping_analysis():
    base = frame("warping", second_order=True)
    base["loadCases"]["A"]["loads"].append({"type": "memberTorque", "member": "b1", "m1": 50.0})
    a = copy.deepcopy(base)
    b = copy.deepcopy(base)
    b["design"] = {"defaults": {"method": "ASD", "Kx": 2.0, "Ky": 0.7, "Cb": 1.3},
                   "members": {"beam": {"members": ["b1", "b2"], "Lb": 1500.0, "Fy": 250.0, "role": "beam"}}}
    ma, ra = run(a)
    mb, rb = run(b)
    da, db = ra.to_document(ma), rb.to_document(mb)
    da["defaultsUsed"] = db["defaultsUsed"] = da["warnings"] = db["warnings"] = None
    assert json.dumps(da, sort_keys=True) == json.dumps(db, sort_keys=True)


def test_results_document_fields_and_units():
    doc = beam(2, loads=TORQUE, supports={"N0": {"type": "fixed", "warping": "fixed"}, "N2": {"type": "fixed"}})
    model, res = run(doc)
    d = res.to_document(model)
    assert d["formatVersion"] == "1.1.0"
    assert d["unitLabels"]["rotation/length"] == "rad/mm" and d["unitLabels"]["moment*length"] == "N*mm^2"
    c = d["combinations"]["C"]
    t = c["members"]["M0"]["torsion"]
    assert t["theory"] == "warping" and t["warping"] == {"i": "fixed", "j": "continuous"}
    assert t["continuousWith"] == {"i": None, "j": "M1:i"} and t["source"]["i"] == "support"
    assert set(c["members"]["M0"]["stations"]) >= {"rx", "psi", "B", "Tsv", "Tw", "T"}
    assert c["bimomentReactions"] == {"N0": {"M0:i": t["endBimoments"]["i"]}}
    # the same model in kip and inch: bimoments in kip*in^2, rate of twist in rad/in
    kip = copy.deepcopy(doc)
    kip["units"] = {"force": "kip", "length": "in"}
    f, l = 4448.2216152605, 25.4
    for n in kip["nodes"].values():
        n["x"] /= l
    kip["materials"]["steel"] = {"E": E * l * l / f, "G": G * l * l / f}
    kip["sections"]["S"] = {k: (v / l if k != "type" else v) for k, v in doc["sections"]["S"].items()}
    kip["loadCases"]["A"]["loads"] = [{"type": "nodal", "node": "N1", "Mx": 1.0e6 / (f * l)}]
    mk, rk = run(kip)
    dk = rk.to_document(mk)["combinations"]["C"]["members"]["M0"]
    s = c["members"]["M0"]["stations"]
    assert np.allclose(np.array(dk["stations"]["B"]) * f * l * l, s["B"], rtol=1e-9)
    assert np.allclose(np.array(dk["stations"]["psi"]) / l, s["psi"], rtol=1e-9)
    assert dk["torsion"]["endBimoments"]["i"] * f * l * l == pytest.approx(t["endBimoments"]["i"], rel=1e-9)
    json.dumps(d)


def test_every_key_of_a_warping_results_document_is_named_in_the_output_reference():
    """As tests/test_output_reference.py does for the five worked examples (uniform torsion)."""
    import re
    from pathlib import Path
    reference = (Path(__file__).resolve().parents[1] / "docs" / "OUTPUT_REFERENCE.md").read_text(encoding="utf-8")
    named = set(re.findall(r"[A-Za-z][A-Za-z0-9]*", " ".join(re.findall(r"`([^`]+)`", reference))))
    doc = beam(2, loads=TORQUE, supports={"N0": {"type": "fixed", "warping": "fixed"}, "N2": {"type": "fixed"}})
    model, res = run(doc)
    d = res.to_document(model)
    c = d["combinations"]["C"]
    keys = set(d) | set(c) | set(c["members"]["M0"]) | set(c["members"]["M0"]["torsion"]) \
        | set(c["members"]["M0"]["stations"]) | {"rotation", "length", "moment"}
    assert not sorted(keys - named), sorted(keys - named)
    box = beam(1, loads=[{"type": "nodal", "node": "N1", "Fz": -1.0}], supports={"N0": {"type": "fixed"}},
               section={"type": "box", "H": 200.0, "B": 150.0, "t": 8.0})
    mb, rb = run(box)
    t = rb.to_document(mb)["combinations"]["C"]["members"]["M0"]["torsion"]
    assert t["theory"] == "uniform" and "Cw = 0" in t["reason"] and set(t) <= named


# ------------------------------------------------- loads at or next to a held member end (review round)
@pytest.mark.parametrize("position", [0.0, 1.0, 1e-9, 1.0 - 1e-9])
@pytest.mark.parametrize("warping", [None, {"M1": {"i": "free"}}, {"M1": {"i": "fixed", "j": "fixed"}}])
def test_torque_at_or_next_to_a_held_end_is_not_refused(position, warping):
    """A concentrated torque at (or within 1e-9 L of) a member end whose twist is held goes into the support
    and leaves the model (almost) unstrained.  The twist closure of the warping member is then pure
    rounding error and must be measured against the terms it is summed from, not against a twist that is
    zero.  (With uniform torsion the first-order analysis has the same weakness for position 1.0 since
    before this option existed; that path is not touched here.)"""
    sup = {"N0": {"type": "fixed"}, "N1": {"type": "fixed"}, "N2": {"type": "fixed"}}
    load = [{"type": "memberPoint", "member": "M1", "direction": "x", "kind": "moment", "value": 1.7e6,
             "position": position}]
    _, c = combo(beam(2, L=3100.0, loads=load, supports=sup, warping=warping))
    assert c.invariants.passed, [(k.name, k.value) for k in c.invariants.checks if not k.passed]
    # the reactions about the member axis carry the torque
    assert c.reactions[:, 3].sum() == pytest.approx(-1.7e6, rel=1e-9)
    # second order: the same
    _, c2 = combo(beam(2, L=3100.0, loads=load, supports=sup, warping=warping,
                       combination={"analysisType": "secondOrder"}))
    assert c2.invariants.passed, [(k.name, k.value) for k in c2.invariants.checks if not k.passed]
