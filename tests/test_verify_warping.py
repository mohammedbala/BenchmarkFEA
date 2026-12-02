"""The verification layer with warping torsion (``analysis.torsion = "warping"``).

* The joint rule as re-implemented in ``benchfea.crosscheck.warping`` gives the conditions the engine
  resolved (two implementations of one written rule).
* Tier A: the engine against the four-state torsion line of the ODE oracle, at the nodes and at every
  result station, for the boundary-value cases of the investigation and at the extremes of k L.
* Tier D: twist, rate of twist, bimoment and torque parts at the stations recomputed from the finished
  results; a value falsified at ONE station fails the tier although every node value is right.
* Tier E: a member cut in two keeps its answer (warping continuous at the cut).
* Tier C: a model whose warping members are all free-ended and unloaded in torsion is an ordinary
  St. Venant model for the foreign solvers; every other warping model is not representable.
"""
import copy
import sys
from pathlib import Path

import numpy as np
import pytest

from benchfea.crosscheck import available
from benchfea.crosscheck.prepare import prepare
from benchfea.crosscheck.warping import warping_conditions
from benchfea.model import build_model
from benchfea.solve import analyze
from benchfea.solve.warping import resolve
from benchfea.verify import POLICY, ForeignCache, verify_model
from benchfea.verify.stations import station_torsion
from benchfea.verify.tier_a import tier_a
from benchfea.verify.tier_d import tier_d
from benchfea.verify.tier_e import split_document, tier_e

sys.path.insert(0, str(Path(__file__).parent))
from warping_reference import E, G, beam          # noqa: E402

foreign = pytest.mark.skipif(not (available("opensees") and available("pynite")),
                             reason="OpenSeesPy and PyNite are needed for tier C")

TORQUE = [{"type": "nodal", "node": "N1", "Mx": 1.0e6}]
WFIX = {"N0": {"type": "fixed", "warping": "fixed"}, "N1": {"type": "fixed", "warping": "fixed"}}
HELD = {"N0": {"type": "fixed"}, "N1": {"type": "fixed"}}
CANT = {"N0": {"type": "fixed"}}
END_TORQUE = [{"type": "nodal", "node": "N1", "Mx": 5.0e6}]


def point(pos, value):
    return {"type": "memberPoint", "member": "M0", "kind": "moment", "direction": "x", "position": pos,
            "value": value}


def line(m1, m2=None, start=0.0, end=1.0):
    return {"type": "memberTorque", "member": "M0", "m1": m1, "m2": m1 if m2 is None else m2, "start": start,
            "end": end}


#: the nine boundary-value cases of the investigation (one member, L = 3000 mm, k L = 2.3)
NINE = {
    "cantilever, warping fixed at i, end torque":
        beam(1, loads=END_TORQUE, supports=CANT, warping={"M0": {"i": "fixed"}}),
    "cantilever, warping free at both ends (uniform torsion)":
        beam(1, loads=END_TORQUE, supports=CANT),
    "twist held at both ends, warping free, torque at 0.5 L":
        beam(1, loads=[point(0.5, 5.0e6)], supports=HELD),
    "twist and warping held at both ends, torque at 0.3 L":
        beam(1, loads=[point(0.3, 5.0e6)], supports=WFIX),
    "twist held at both ends, warping fixed at i only, torque at 0.7 L":
        beam(1, loads=[point(0.7, 5.0e6)], supports=HELD, warping={"M0": {"i": "fixed"}}),
    "twist and warping held at both ends, uniform torque":
        beam(1, loads=[line(2000.0)], supports=WFIX),
    "twist held at both ends, warping free, linear torque 0 -> m":
        beam(1, loads=[line(0.0, 2000.0)], supports=HELD),
    "cantilever, warping fixed at i, partial uniform torque 0.25 L - 0.6 L":
        beam(1, loads=[line(2000.0, start=0.25, end=0.6)], supports=CANT, warping={"M0": {"i": "fixed"}}),
    "imposed end twist, twist and warping held at both ends":
        beam(1, loads=[{"type": "supportDisplacement", "node": "N1", "rx": 0.01}], supports=WFIX),
}


def solve(doc):
    model = build_model(copy.deepcopy(doc))
    return model, analyze(model, strict=True)


def with_kl(doc, z):
    """The same model with E Cw chosen so that k L = z for its member(s) (a section given by properties)."""
    doc = copy.deepcopy(doc)
    L = 3000.0 / len(doc["members"])
    J = 2.0e5
    doc["sections"]["S"] = {"type": "properties", "A": 6000.0, "Iy": 5.0e6, "Iz": 9.0e7, "J": J,
                            "Cw": G * J * L * L / (E * z * z)}
    return doc


# ============================================================================== the joint rule, twice
def test_the_rule_reimplemented_in_the_verification_layer_gives_the_engines_conditions():
    docs = [beam(3, loads=TORQUE), beam(3, loads=TORQUE, reverse=(1,)), beam(2, loads=TORQUE, roll={"M1": 180.0}),
            beam(2, loads=TORQUE, roll={"M1": 90.0}), beam(2, loads=TORQUE, warping={"M0": {"j": "fixed"}}),
            beam(2, loads=TORQUE, releases={"M1": {"i": {"rx": {"spring": 1.0e9}}}}),
            beam(2, loads=[line(100.0)], supports={"N0": {"type": "fixed", "warping": "fixed"},
                                                   "N1": {"dofs": {"rx": "fixed"}, "warping": "fixed"},
                                                   "N2": {"type": "fixed"}})]
    d = beam(2, loads=TORQUE)
    d["sections"]["S2"] = {"type": "I", "d": 320.0, "bf": 150.0, "tf": 10.0, "tw": 7.0}
    d["members"]["M1"]["section"] = "S2"
    docs.append(d)
    d = beam(2, loads=TORQUE)
    d["members"]["M1"]["offsets"] = {"i": [100.0, 0.0, 0.0]}
    docs.append(d)
    d = beam(2, loads=TORQUE)
    d["members"]["M2"] = {"i": "N1", "j": "N2", "section": "S", "material": "steel"}
    docs.append(d)
    d = beam(2, loads=TORQUE)                          # a box member cannot warp: no entry at all
    d["sections"]["B"] = {"type": "box", "H": 200.0, "B": 150.0, "t": 8.0}
    d["members"]["M1"]["section"] = "B"
    docs.append(d)
    seen = set()
    for doc in docs:
        model = build_model(doc)
        mine = warping_conditions(model)
        theirs = {k: (v.condition, v.partner) for k, v in resolve(model).ends.items()}
        assert mine == theirs
        seen |= {c for c, _ in mine.values()}
    assert seen == {"free", "fixed", "continuous"}
    assert warping_conditions(build_model(beam(2, torsion="uniform", loads=TORQUE))) == {}


# ============================================================================== tier A
@pytest.mark.parametrize("name", list(NINE))
def test_tier_a_nine_boundary_value_cases(name):
    model, results = solve(NINE[name])
    tr = tier_a(model, results)
    assert tr.applies and tr.passed, tr.summary
    kinds = {row["what"] for row in tr.largest}
    assert "bimoment" in kinds and "rate of twist" in kinds
    assert max(row["value"] for row in tr.largest) < POLICY["A"]["relative"]


@pytest.mark.parametrize("z", [1e-6, 1e-3, 30.0, 300.0, 500.0])
@pytest.mark.parametrize("name", ["cantilever, warping fixed at i, end torque",
                                  "twist and warping held at both ends, uniform torque",
                                  "twist held at both ends, warping fixed at i only, torque at 0.7 L"])
def test_tier_a_at_the_extremes_of_kl(name, z):
    model, results = solve(with_kl(NINE[name], z))
    tr = tier_a(model, results)
    assert tr.applies and tr.passed, tr.summary
    assert max(row["value"] for row in tr.largest) < POLICY["A"]["relative"]


def test_tier_a_leaves_a_line_beyond_the_oracles_range_to_the_other_tiers():
    model, results = solve(with_kl(NINE["cantilever, warping fixed at i, end torque"], 5000.0))
    tr = tier_a(model, results)
    assert not tr.applies and "beyond the range" in tr.summary


def test_tier_a_continuous_line_with_mixed_conditions_second_order_and_reduction():
    doc = beam(3, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e6, "Fz": -2.0e4},
                         {"type": "nodal", "node": "N2", "Mx": -3.0e5, "Fx": -4.0e5},
                         {"type": "memberTorque", "member": "M1", "m1": 300.0, "m2": -100.0, "start": 0.1, "end": 0.8}],
               supports={"N0": {"type": "fixed", "warping": "fixed"}, "N3": {"type": "pinned", "dofs": {"rx": "fixed"}}},
               warping={"M2": {"i": "free"}})
    doc["combinations"] = {"C": {"factors": {"A": 1.0}}, "S": {"factors": {"A": 1.0}, "analysisType": "secondOrder"},
                           "R": {"factors": {"A": 1.0}, "stiffnessReduction": True}}
    doc["analysis"]["stiffnessReduction"] = {"tauB": 0.9}
    model, results = solve(doc)
    assert {(m, tuple(results.combinations["C"].members[m].torsion.warping)) for m in ("M0", "M1", "M2")} == {
        ("M0", ("fixed", "continuous")), ("M1", ("continuous", "free")), ("M2", ("free", "free"))}
    tr = tier_a(model, results)
    assert tr.applies and tr.passed, tr.summary
    assert set(tr.details["combinations"]) == {"C", "S", "R"}


def test_tier_a_detects_a_wrong_station_bimoment_and_a_wrong_condition():
    model, results = solve(NINE["twist and warping held at both ends, torque at 0.3 L"])
    t = results.combinations["C"].members["M0"].torsion
    t.B[4] *= 1.0 + 1.0e-4
    tr = tier_a(model, results)
    assert tr.passed is False and "bimoment" in tr.summary
    model, results = solve(NINE["twist and warping held at both ends, torque at 0.3 L"])
    results.combinations["C"].members["M0"].torsion.warping = ("fixed", "free")
    tr = tier_a(model, results)
    assert tr.passed is False and "warping condition" in tr.summary


# ============================================================================== tier D
FRAME_LINE = beam(3, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e6},
                            {"type": "memberTorque", "member": "M2", "m1": 200.0},
                            {"type": "memberPoint", "member": "M1", "kind": "moment", "direction": "x",
                             "position": 0.4, "value": -4.0e5}],
                  supports={"N0": {"type": "fixed", "warping": "fixed"}, "N3": {"type": "fixed"}},
                  reverse=(1,))


def test_tier_d_passes_and_reports_the_torsion_check():
    model, results = solve(FRAME_LINE)
    tr = tier_d(model, results)
    assert tr.passed, tr.summary
    st = tr.details["stationTorsion"]
    assert st["members"] == 3 and st["largest"]["value"] < 1e-9
    # the tolerance is the one of the station integration; nothing new in the policy
    assert st["largest"]["tolerance"] == POLICY["D"]["stationIntegration"]
    # uniform torsion: the check does not apply and leaves no entry
    model, results = solve(beam(2, torsion="uniform", loads=TORQUE))
    tr = tier_d(model, results)
    assert tr.passed and "stationTorsion" not in tr.details


@pytest.mark.parametrize("field, station", [("B", 5), ("psi", 5), ("B", 0), ("psi", -1), ("Tsv", 3), ("Tw", 7),
                                            ("rx", 4)])
def test_tier_d_fails_on_a_value_falsified_at_one_station(field, station):
    """Every node displacement, reaction and end force stays right; one station value of one member is
    changed by 1e-4 of the largest value of its kind."""
    model, results = solve(FRAME_LINE)
    assert tier_d(model, results).passed
    t = results.combinations["C"].members["M1"].torsion
    arr = getattr(t, field)
    arr[station] += 1.0e-4 * float(np.abs(arr).max())
    tr = tier_d(model, results)
    assert tr.passed is False
    assert any(f.startswith("warping torsion: ") for f in tr.details["failed"]), tr.details["failed"]


def test_tier_d_fails_on_a_wrong_end_bimoment_reaction_condition_or_stiffness():
    for change in ("end", "reaction", "condition", "ECw", "balance"):
        model, results = solve(FRAME_LINE)
        c = results.combinations["C"]
        if change == "end":
            c.members["M0"].torsion.end_bimoments[1] *= 1.001
        elif change == "reaction":
            c.bimoment_reactions["N0"]["M0:i"] *= 1.001
        elif change == "condition":
            c.members["M2"].torsion.warping = ("continuous", "fixed")
        elif change == "ECw":
            c.members["M2"].torsion.ECw *= 1.001
        else:
            # both the station bimoment and the end bimoment of one member moved together: only the balance
            # at the shared warping degree of freedom and the integration can see it
            t = c.members["M1"].torsion
            t.end_bimoments[1] *= 1.001
            t.B[-1] *= 1.001
        out = station_torsion(model, results, POLICY["D"]["stationIntegration"])
        assert not out["passed"], change
    model, results = solve(FRAME_LINE)
    del results.combinations["C"].bimoment_reactions["N0"]
    assert not station_torsion(model, results, 1e-6)["passed"]


def test_tier_d_station_statics_with_a_torque_line_load_under_uniform_torsion():
    doc = beam(1, torsion="uniform", loads=[line(100.0, 300.0, 0.2, 0.7), point(0.4, 1.0e5)], supports=HELD)
    model, results = solve(doc)
    tr = tier_d(model, results)
    assert tr.passed, tr.summary
    results.combinations["C"].members["M0"].forces[4, 3] *= 1.0 + 1.0e-6
    assert tier_d(model, results).passed is False


def test_tier_d_members_with_free_ends_are_checked_as_uniform_torsion():
    doc = beam(3, loads=TORQUE, warping={f"M{k}": {"i": "free", "j": "free"} for k in range(3)})
    model, results = solve(doc)
    assert tier_d(model, results).passed
    results.combinations["C"].members["M0"].torsion.psi[3] *= 1.0 + 1.0e-4
    out = station_torsion(model, results, 1e-6)
    assert not out["passed"] and any("uniform torsion" in f for f in out["failed"])


# ============================================================================== tier E
def test_split_document_keeps_the_stated_conditions_at_the_original_ends_only():
    doc = beam(1, loads=[line(100.0, 300.0, 0.2, 0.7)], supports=HELD, warping={"M0": {"i": "fixed", "j": "free"}})
    model = build_model(copy.deepcopy(doc))
    new, cuts, _ = split_document(doc, model)
    a, b = cuts["M0"]["pieces"]
    assert new["members"][a]["warping"] == {"i": "fixed"} and new["members"][b]["warping"] == {"j": "free"}
    conds = warping_conditions(build_model(copy.deepcopy(new)))
    assert conds[(a, "i")] == ("fixed", None) and conds[(a, "j")] == ("continuous", (b, "i"))
    assert conds[(b, "j")] == ("free", None)
    # the torque line load is divided at the cut with its intensity there
    loads = new["loadCases"]["A"]["loads"]
    assert [ld["member"] for ld in loads] == [a, b] and loads[0]["m2"] == pytest.approx(loads[1]["m1"])


@pytest.mark.parametrize("name", list(NINE) + ["frame line"])
def test_tier_e_member_split_invariance_with_warping_continuous_at_the_cut(name):
    doc = FRAME_LINE if name == "frame line" else NINE[name]
    model, results = solve(doc)
    tr = tier_e(doc, model, results)
    assert tr.passed, tr.summary
    split = tr.details["checks"]["memberSplit"]
    assert split["applies"] and split["passed"] and split["value"] <= POLICY["E"]["splitFirstOrder"]


def test_tier_e_design_variables_check_reads_the_torsion_arrays():
    from benchfea.verify.tier_e import _results_identical
    model, a = solve(FRAME_LINE)
    _, b = solve(FRAME_LINE)
    assert _results_identical(model, a, b) == (True, "")
    b.combinations["C"].members["M1"].torsion.B[3] = np.nextafter(b.combinations["C"].members["M1"].torsion.B[3], 1e300)
    same, why = _results_identical(model, a, b)
    assert not same and "torsion B" in why


# ============================================================================== tier C
def test_prepare_marks_what_a_solver_without_warping_can_represent():
    def issues(doc):
        return {f: (lvl, note) for f, lvl, note in prepare(build_model(copy.deepcopy(doc)), "C").issues}

    free = beam(3, loads=TORQUE, warping={f"M{k}": {"i": "free", "j": "free"} for k in range(3)})
    assert issues(free)["warpingTorsion"][0] == "exact"
    assert issues(beam(3, loads=TORQUE))["warpingTorsion"][0] == "unsupported"            # continuous pairs
    assert issues(NINE["cantilever, warping fixed at i, end torque"])["warpingTorsion"][0] == "unsupported"
    assert issues(NINE["twist held at both ends, warping free, torque at 0.5 L"])["warpingTorsion"][0] == "unsupported"
    both = issues(NINE["twist held at both ends, warping free, linear torque 0 -> m"])
    assert both["warpingTorsion"][0] == "unsupported" and both["loads.memberTorque"][0] == "unsupported"
    uniform = issues(beam(1, torsion="uniform", loads=[line(100.0)], supports=HELD))
    assert "warpingTorsion" not in uniform and uniform["loads.memberTorque"][0] == "unsupported"
    assert "warpingTorsion" not in issues(beam(2, torsion="uniform", loads=TORQUE))


@foreign
def test_a_model_with_free_warping_ends_is_cross_checked_and_verified():
    doc = beam(3, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e6, "Fz": -1.0e4}],
               warping={f"M{k}": {"i": "free", "j": "free"} for k in range(3)})
    rec = verify_model(doc, cache=ForeignCache())
    assert rec.status == "verified", rec.quarantine
    assert rec.tiers_passed == ["A", "C", "D", "E"]


@foreign
@pytest.mark.parametrize("doc", [beam(2, loads=TORQUE), NINE["cantilever, warping fixed at i, end torque"],
                                 NINE["twist held at both ends, warping free, linear torque 0 -> m"]],
                         ids=["continuous", "fixed end", "torque inside"])
def test_a_model_with_restrained_warping_is_not_representable_and_never_a_disagreement(doc):
    rec = verify_model(doc, cache=ForeignCache())
    assert rec.status == "quarantined" and rec.quarantine["category"] == "not-representable"
    assert rec.quarantine["tiers"] == ["C"]
    assert all(rec.tiers[t].passed for t in "ADE")
    assert "warpingTorsion" in rec.tiers["C"].summary


# ============================================================================== frames with other features
def _skew_frame():
    """The portal with an outrigger of tests/test_warping_frames.py, made skew, with a rigid end offset,
    a diaphragm, a torque line load and a concentrated torque (b1 and b2 are continuous at C)."""
    from test_warping_frames import frame
    doc = frame("warping")
    doc["nodes"]["F"] = {"x": 3900.0, "y": 2100.0, "z": 4600.0}
    doc["members"]["b2"]["offsets"] = {"j": [-150.0, 0.0, 0.0]}
    doc["members"]["out"]["section"] = "S"
    doc["members"]["out"]["orientation"] = {"roll": 25.0}
    doc["constraints"] = {"floor": {"type": "rigidDiaphragm", "master": "C", "slaves": ["B", "D"]}}
    doc["loadCases"]["A"]["loads"] += [
        {"type": "memberTorque", "member": "b1", "m1": 80.0, "m2": 20.0, "start": 0.1},
        {"type": "memberPoint", "member": "b2", "direction": "x", "kind": "moment", "value": 3.0e5, "position": 0.4},
        {"type": "memberDistributed", "member": "out", "direction": "Z", "w1": -4.0}]
    return doc


@pytest.mark.parametrize("second_order", [False, True])
def test_tiers_d_and_e_on_a_skew_frame_with_offsets_diaphragm_and_torque_loads(second_order):
    doc = _skew_frame()
    if second_order:
        # 0.3 x the loads (at full load the frame is beyond its elastic critical load and is refused).  The
        # load VALUES are scaled, not the combination factor: see the expected failure below
        doc["combinations"]["C"]["analysisType"] = "secondOrder"
        for ld in doc["loadCases"]["A"]["loads"]:
            for key in ("Fx", "Fz", "m1", "m2", "value", "w1"):
                if key in ld:
                    ld[key] = 0.3 * ld[key]
    model, results = solve(doc)
    assert tier_a(model, results).applies is False                       # a frame: no oracle
    d = tier_d(model, results)
    assert d.passed, d.summary
    assert d.details["stationTorsion"]["members"] == 5 and d.details["stationTorsion"]["largest"]["value"] < 1e-8
    e = tier_e(doc, model, results)
    assert e.passed, e.summary
    applied = {k for k, c in e.details["checks"].items() if c.get("applies")}
    assert applied == {"designVariables", "memberSplit", "rigidOffsets", "constraints"}
    # a bimoment falsified at one station of a continuous member of the frame fails tier D
    t = results.combinations["C"].members["b1"].torsion
    t.B[3] += 1.0e-4 * float(np.abs(t.B).max())
    assert tier_d(model, results).passed is False


def test_tier_e_offset_substitute_keeps_the_warping_condition_of_the_offset_end():
    """A member end with a rigid offset at a warping-fixed support is fixed.  The stub substitute moves
    the end to a new node without a support; the resolved condition is carried on the member, otherwise
    the substitute would be a different model (free end) and the check a false alarm."""
    from benchfea.verify.tier_e import offsets_document
    doc = beam(2, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e6, "Fz": -1.0e4}],
               supports={"N0": {"type": "fixed", "warping": "fixed"}, "N2": {"type": "fixed", "warping": "fixed"}})
    doc["members"]["M0"]["offsets"] = {"i": [120.0, 0.0, 0.0]}
    model, results = solve(doc)
    assert tuple(results.combinations["C"].members["M0"].torsion.warping) == ("fixed", "continuous")
    sub = offsets_document(doc, model, 1.0e3)
    assert sub["members"]["M0"]["warping"] == {"i": "fixed"}
    e = tier_e(doc, model, results)
    assert e.passed, e.summary
    assert e.details["checks"]["rigidOffsets"]["applies"] and e.details["checks"]["rigidOffsets"]["passed"]


@pytest.mark.parametrize("release", [{"M1": {"j": {"rx": True}}}, {"M1": {"i": {"ry": True}}}])
def test_tier_e_release_series_with_warping_members(release):
    doc = beam(2, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e6, "Fz": -1.0e4}], releases=release,
               supports={"N0": {"type": "fixed", "warping": "fixed"}, "N2": {"type": "fixed"}})
    model, results = solve(doc)
    e = tier_e(doc, model, results)
    assert e.passed, e.summary
    assert {"fullReleases", "fixedEnds"} <= {k for k, c in e.details["checks"].items() if c.get("applies")}
    assert tier_d(model, results).passed


@foreign
def test_diagnosis_of_an_unstable_model_with_warping_torsion_is_verified_as_before():
    """A line that can spin about its axis: warping stiffness removes no mechanism and adds none (the
    warping member has the same single zero-energy motion, rigid twist), so the diagnosis and its tiers
    are those of the uniform-torsion model."""
    sup = {"N0": {"dofs": {"ux": "fixed", "uy": "fixed", "uz": "fixed"}, "warping": "fixed"},
           "N2": {"dofs": {"uy": "fixed", "uz": "fixed"}}}
    rec = verify_model(beam(2, loads=[{"type": "nodal", "node": "N1", "Fz": -1.0e3}], supports=sup),
                       cache=ForeignCache())
    assert rec.kind == "diagnosis" and rec.status == "verified" and rec.tiers_passed == ["N", "K", "C", "E"]


def test_tier_d_superposition_on_a_warping_model_with_a_combination_factor_other_than_one():
    """In a warping member that carries no torsion the rates of twist are rounding errors; the
    superposition check of the engine measures them with a round-off floor (a torque scale / G J) like the
    force arrays.  Without the floor this test reported a ratio of two rounding errors (1.9 against 1e-9)."""
    from test_warping_frames import frame
    doc = frame("warping")
    doc["combinations"]["C"]["factors"] = {"A": 0.3}
    model, results = solve(doc)
    d = tier_d(model, results)
    assert d.passed, d.summary


@pytest.mark.parametrize("position", [0.0, 1.0])
@pytest.mark.parametrize("n", [1, 2])
def test_tier_d_concentrated_torque_exactly_at_a_member_end(position, n):
    """The end station of the member then holds the limit from outside the load; the torsion check
    accepts either limit there, as the station checks do at every point load."""
    sup = ({"N0": {"type": "fixed", "warping": "fixed"}} if n == 1
           else {"N0": {"type": "fixed", "warping": "fixed"}, "N2": {"type": "fixed"}})
    doc = beam(n, loads=[point(position, 3.0e5), {"type": "nodal", "node": "N1", "Mx": 1.0e5}], supports=sup)
    model, results = solve(doc)
    d = tier_d(model, results)
    assert d.passed, d.summary
    # the jump is in the results: the torque at that end differs from the next station by the load
    T = results.combinations["C"].members["M0"].forces[:, 3]
    k = (0, 1) if position == 0.0 else (-1, -2)
    assert abs(abs(T[k[0]] - T[k[1]]) - 3.0e5) < 1e-6
