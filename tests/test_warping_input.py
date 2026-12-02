"""Input format 1.1 (warping torsion): schema, semantic rules, model, defaults report."""
import copy
import json

import pytest

from benchfea import defaults as D
from benchfea.model import MemberDistributedTorque, build_model
from benchfea.problems import ModelInvalid
from benchfea.schema import SCHEMA_PATH, load_schema
from benchfea.sections import warping_capable
from benchfea.solve.analysis import analyze
from benchfea.validate import validate
from warping_reference import beam


def codes(doc):
    return [(p.code, p.path) for p in validate(doc) if p.severity == "error"]


def test_format_version_and_schema_files():
    assert D.FORMAT_VERSION == "1.1.0" and (D.SUPPORTED_MAJOR, D.SUPPORTED_MINOR) == (1, 1)
    assert SCHEMA_PATH.name == "benchfea-input-1.1.schema.json"
    old = json.loads(SCHEMA_PATH.with_name("benchfea-input-1.0.schema.json").read_text())
    new = load_schema()
    assert old["$id"].endswith(":1.0") and new["$id"].endswith(":1.1")

    # format 1.1 is purely additive: every property of the 1.0 schema is still there with the same
    # type, unit, default and allowed values (new enumeration values may be added)
    def walk(a, b, path):
        for key in ("properties", "$defs"):
            for name, sub in a.get(key, {}).items():
                assert name in b.get(key, {}), f"{path}/{name} was removed"
                walk(sub, b[key][name], f"{path}/{name}")
        for key in ("type", "x-unit", "default", "required", "minimum", "maximum", "exclusiveMinimum", "pattern"):
            if key in a and path != "#/analysis/stiffnessReduction/factor":
                assert a[key] == b.get(key), f"{path}: {key} changed"
        if "enum" in a:
            assert set(a["enum"]) <= set(b["enum"]), f"{path}: an allowed value was removed"
        for key in ("allOf", "anyOf"):
            for x, y in zip(a.get(key, ()), b.get(key, ())):
                if isinstance(x, dict) and isinstance(y, dict) and x.get("if") == y.get("if"):
                    walk(x.get("then", x), y.get("then", y), path + "/" + key)
        if isinstance(a.get("additionalProperties"), dict):
            walk(a["additionalProperties"], b["additionalProperties"], path + "/*")
    walk(old, new, "#")
    an = new["properties"]["analysis"]["properties"]["torsion"]
    assert an["enum"] == ["uniform", "warping"] and an["default"] == "uniform"
    member = new["$defs"]["member"]["properties"]["warping"]["properties"]
    assert member["i"]["enum"] == ["auto", "free", "fixed"] and member["i"]["default"] == "auto"
    assert new["$defs"]["support"]["properties"]["warping"]["default"] == "free"


def test_valid_fixture_builds_and_analyses(fixtures):
    path = fixtures / "valid" / "warping_beam.json"
    assert validate(path) == []
    model = build_model(path)
    assert model.analysis.torsion == "warping" and model.supports["A"].warping == "fixed"
    assert (model.members["M1"].warping_i, model.members["M2"].warping_j) == ("auto", "free")
    torques = [ld for ld in model.load_cases["D"].loads if isinstance(ld, MemberDistributedTorque)]
    # kN m / m = kN -> N mm / mm = N; positions relative -> mm
    assert (torques[0].m1, torques[0].m2, torques[0].x1, torques[0].x2) == (350.0, 350.0, 0.0, 4000.0)
    assert (torques[1].m1, torques[1].m2, torques[1].x2) == (350.0, 100.0, 2000.0)
    res = analyze(model)
    c = res.combinations["C1"]
    assert c.invariants.passed
    assert c.members["M1"].torsion.warping == ("fixed", "continuous")
    assert c.members["M2"].torsion.warping == ("continuous", "free")
    used = {x.path: x.value for x in model.defaults_used}
    assert used["/members/M1/warping/i"] == "auto" and used["/members/M2/warping/i"] == "auto"
    assert "/members/M2/warping/j" not in used and used["/supports/B/warping"] == "free"
    assert "/supports/A/warping" not in used


def test_defaults_of_format_1_1_are_not_reported_for_1_0_files_or_when_unused():
    old = build_model(beam(2, torsion=None, version="1.0.0"))
    assert not [x for x in old.defaults_used if x.path == "/analysis/torsion" or "warping" in x.path]
    uniform = build_model(beam(2, torsion="uniform"))
    assert not [x for x in uniform.defaults_used if "warping" in x.path]         # nothing reads them
    box = beam(1)
    box["sections"]["S"] = {"type": "box", "H": 200.0, "B": 150.0, "t": 8.0}
    assert not [x for x in build_model(box).defaults_used if "/members/" in x.path and "warping" in x.path]


def test_fields_of_1_1_in_a_1_0_file_are_refused_with_the_remedy():
    doc = beam(2, version="1.0.0")
    problems = [p for p in validate(doc)]
    assert [(p.code, p.path) for p in problems] == [("version.feature", "/analysis/torsion")]
    assert 'Set formatVersion to "1.1.0"' in problems[0].hint
    with pytest.raises(ModelInvalid):
        build_model(doc)
    doc["formatVersion"] = "1.1.0"
    assert validate(doc) == []


def test_warping_entries_need_the_option_and_a_section_that_can_warp():
    doc = beam(2, torsion="uniform", warping={"M0": {"i": "free"}})
    assert codes(doc) == [("warping.option-off", "/members/M0/warping")]
    doc = beam(2, torsion=None, supports={"N0": {"type": "fixed", "warping": "fixed"}, "N2": {"type": "fixed"}})
    assert codes(doc) == [("warping.option-off", "/supports/N0/warping")]
    doc = beam(2, warping={"M0": {"i": "fixed", "j": "auto"}})
    doc["sections"]["S"] = {"type": "box", "H": 200.0, "B": 150.0, "t": 8.0}
    problems = [p for p in validate(doc) if p.severity == "error"]
    assert [(p.code, p.path) for p in problems] == [("warping.section", "/members/M0/warping/i")]
    assert "Cw = 0" in problems[0].message and "properties" in problems[0].hint
    # "auto" on a member that cannot warp is not an error (it is the default): the member keeps uniform torsion
    doc["members"]["M0"]["warping"] = {"i": "auto"}
    assert codes(doc) == []
    # properties section: Cw > 0 can warp, Cw absent cannot
    props = {"type": "properties", "A": 5000.0, "Iy": 1e7, "Iz": 8e7, "J": 2e5}
    doc = beam(2, warping={"M0": {"i": "fixed"}}, section={**props, "Cw": 1.2e11})
    assert codes(doc) == []
    doc = beam(2, warping={"M0": {"i": "fixed"}}, section=props)
    assert codes(doc) == [("warping.section", "/members/M0/warping/i")]


def test_support_warping_without_a_member_that_can_warp_is_a_warning():
    doc = beam(2, supports={"N0": {"type": "fixed", "warping": "fixed"}, "N2": {"type": "fixed"}})
    doc["sections"]["S"] = {"type": "box", "H": 200.0, "B": 150.0, "t": 8.0}
    got = [(p.code, p.path, p.severity) for p in validate(doc)]
    assert got == [("warping.support-unused", "/supports/N0/warping", "warning")]


def test_which_sections_can_warp():
    assert warping_capable("I", 1.0e9) == (True, "")
    assert warping_capable("general", 1.0e9) == (True, "")
    assert not warping_capable("general", 0.0)[0] and not warping_capable("I", 0.0)[0]
    for family in ("box", "pipe", "rectangle"):
        assert not warping_capable(family, 0.0)[0]
    for family in ("C", "MC", "WT", "MT", "ST"):                 # singly symmetric database shapes with a Cw
        ok, why = warping_capable(family, 1.0e9)
        assert not ok and "shear centre" in why


def test_channel_from_the_shapes_database_keeps_uniform_torsion(shapes_db):
    doc = beam(2, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e5}])
    doc["sections"]["S"] = {"type": "standard", "shape": "C10X20"}
    model = build_model(doc)
    c = analyze(model).combinations["C"]
    assert all(m.torsion is None for m in c.members.values())
    assert "shear centre" in c.torsion["uniform"]["M0"]
    doc["members"]["M0"]["warping"] = {"j": "fixed"}
    assert codes(doc) == [("warping.section", "/members/M0/warping/j")]
    doc = beam(2, loads=[{"type": "nodal", "node": "N1", "Mx": 1.0e5}])
    doc["sections"]["S"] = {"type": "standard", "shape": "W10X49"}
    c = analyze(build_model(doc)).combinations["C"]
    assert c.members["M0"].torsion.warping == ("free", "continuous")


def test_unknown_values_are_refused_by_the_schema():
    doc = beam(1)
    doc["analysis"]["torsion"] = "vlasov"
    assert ("schema.enum", "/analysis/torsion") in codes(doc)
    doc = beam(1, warping={"M0": {"i": "pinned"}})
    assert ("schema.enum", "/members/M0/warping/i") in codes(doc)
    doc = beam(1, loads=[{"type": "memberTorque", "member": "M0", "m1": 1.0, "direction": "x"}])
    assert ("schema.unknown-property", "/loadCases/A/loads/0/direction") in codes(doc)


def test_member_torque_units_and_positions():
    doc = beam(1, L=2000.0, torsion="uniform",
               loads=[{"type": "memberTorque", "member": "M0", "m1": 3.0, "m2": 5.0, "start": 400.0, "end": 1200.0,
                       "positionType": "absolute"}])
    kip = copy.deepcopy(doc)
    kip["units"] = {"force": "kip", "length": "in"}
    ld = build_model(doc).load_cases["A"].loads[0]
    assert (ld.m1, ld.m2, ld.x1, ld.x2) == (3.0, 5.0, 400.0, 1200.0)
    for n in kip["nodes"].values():
        n["x"] /= 25.4
    kip["loadCases"]["A"]["loads"][0].update(start=400.0 / 25.4, end=1200.0 / 25.4)
    lk = build_model(kip).load_cases["A"].loads[0]
    # torque per length: kip*in/in = kip -> N
    assert lk.m1 == pytest.approx(3.0 * 4448.2216152605, rel=1e-15) and lk.x2 == pytest.approx(1200.0, rel=1e-14)
