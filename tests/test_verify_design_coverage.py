"""Tier F: the machine-readable coverage registry of the design limit states and the clause items."""
import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from benchfea.results import DesignCheck
from benchfea.verify import clause_items, coverage_registry, item_coverage
from benchfea.verify.tier_f import COVERAGE_FILE, tier_f
from benchfea.results import DesignMemberResult, DesignResults

ROOT = Path(__file__).resolve().parents[1]


def test_clause_items_identify_the_equations_tables_and_cases_used():
    c = {"clause": "AISC 360-22 E7, Eq. E7-1; E7.1, Eq. E7-2, E7-3, E7-5, Table E7.1; E3, Eq. E3-2, E3-4; E2; "
                   "B4.1, Table B4.1a; B3.1 Eq. B3-1",
         "details": {"lambda_r web (Table B4.1a Case 5)": 1, "lambda_r flange (Table B4.1a Case 2)": 2}}
    assert sorted(clause_items(c)) == sorted([
        "Eq. E7-1", "Eq. E7-2", "Eq. E7-3", "Eq. E7-5", "Table E7.1", "Eq. E3-2", "Eq. E3-4", "Sec. E2",
        "Table B4.1a", "Eq. B3-1", "Table B4.1a Case 5", "Table B4.1a Case 2"])
    assert clause_items({"clause": "AISC 360-22 D1 (User Note)"}) == ["Sec. D1"]
    assert clause_items({"clause": "AISC 360-22 H1.1, Eq. H1-1b; Chapter E; Chapter F"}) == ["Eq. H1-1b"]
    assert clause_items({"clause": "AISC 360-22 G5, Eq. G5-1, G5-2a, G5-2b; G1; B3.2 Eq. B3-2"}) == [
        "Eq. G5-1", "Eq. G5-2a", "Eq. G5-2b", "Sec. G1", "Eq. B3-2"]
    assert clause_items({"clause": "AISC 360-22 H3 (not implemented); engine screening rule"}) == [
        "Sec. H3", "engine rule: screening rule"]
    assert clause_items({"clause": "AISC 360-22 L1, L2 (the Specification sets no numeric limit: the limit is "
                                   "the user's)"}) == ["Sec. L1", "Sec. L2"]
    assert clause_items({"clause": "AISC 360-22 F2.2, Eq. F2-2, F2-5, F2-6, F2-7, F2-8a; F2.1, Eq. F2-1; B4.1, "
                                   "Table B4.1b; F1, Eq. F1-1; F1(a); B3.1 Eq. B3-1"})[:5] == [
        "Eq. F2-2", "Eq. F2-5", "Eq. F2-6", "Eq. F2-7", "Eq. F2-8a"]


def test_registry_refers_only_to_tests_that_exist_and_cites_the_examples():
    reg = coverage_registry()
    assert reg["format"] == "benchfea-design-coverage" and len(reg["items"]) >= 70
    names = {}
    for f in (ROOT / "tests").glob("test_design_*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        names[f"tests/{f.name}"] = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    examples = {}
    for f in (ROOT / "tests" / "design_examples").glob("*.json"):
        examples.update(json.loads(f.read_text(encoding="utf-8"))["examples"])
    for item, e in reg["items"].items():
        for test in e["a"]:
            file, func = test.split("::")
            assert func.split("[")[0] in names[file] and func.startswith("test_hand_"), (item, test)
        for b in e["b"]:
            file, func = b["test"].split("::")
            assert func.split("[")[0] in names[file], (item, b["test"])
            assert b["level"] in ("strength", "detail", "function") and b["examples"], (item, b)
            for x in b["examples"]:
                assert x["example"] in examples and x["pages"], (item, x)


def test_coverage_of_known_items():
    full = item_coverage("Eq. E3-2")
    assert full["status"] == "covered" and full["a"] and full["b"] == "strength" and "E.1D" in full["examples"]
    assert item_coverage("Eq. F2-2")["status"] == "covered" and "F.1-2B" in item_coverage("Eq. F2-2")["examples"]
    h = coverage_registry()["items"]["Eq. H1-1a"]                # H.1B: by the equation function (no database
    assert {b["level"] for b in h["b"] if not b["needsShapesDatabase"]} == {"function"}      # needed) ...
    assert item_coverage("Eq. H1-1a")["b"] == "strength" and h["bNeedsShapesDatabase"] is False   # ... and end to end
    tb = item_coverage("Eq. E4-1")                               # the examples print only the elastic stress
    assert tb["status"] == "partial" and tb["b"] == "detail" and {"E.2", "E.3"} <= set(tb["examples"])
    assert item_coverage("Eq. F8-3")["status"] == "partial" and item_coverage("Eq. F8-3")["b"] is None
    assert full["needsShapesDatabase"] is False                  # E.1D is also reproduced from its printed properties
    none = item_coverage("Eq. Z9-9")
    assert none["status"] == "none" and not none["a"] and none["b"] is None


def test_items_whose_design_examples_evidence_needs_the_users_shapes_database():
    """Stored facts of the registry (no database needed to read them): which items are covered only by
    Design Examples tests that build the member from its shape name."""
    reg = coverage_registry()
    needs = sorted(k for k, e in reg["items"].items() if e["bNeedsShapesDatabase"])
    assert needs == ["Eq. F2-7", "Eq. F6-2", "Eq. G2-3", "Sec. F3.1"]
    for k in needs:
        cov = item_coverage(k)
        assert cov["status"] == "covered" and cov["needsShapesDatabase"] is True
        assert all(b["test"].startswith("tests/test_design_endtoend.py::") for b in reg["items"][k]["b"]
                   if b["level"] == "strength")
    for e in reg["items"].values():
        full = [b for b in e["b"] if b["level"] in ("strength", "function")]
        assert e["bNeedsShapesDatabase"] == (bool(full) and all(b["needsShapesDatabase"] for b in full))
        for b in e["b"]:
            assert b["needsShapesDatabase"] == b["test"].startswith("tests/test_design_endtoend.py::")
    # Eq. F2-7: credited by the tests in which the engine COMPUTES r_ts (the check cites the equation), not by
    # the tests that use the listed r_ts
    f27 = {b["test"].split("::")[1].split("[")[0] for b in reg["items"]["Eq. F2-7"]["b"]}
    assert f27 == {"test_f1_ltb_with_rts_computed_by_eq_f2_7_from_the_listed_iy_cw_sx",
                   "test_f1_ltb_with_a_parametric_i_section_of_the_listed_dimensions"}
    assert set(item_coverage("Eq. F2-7")["examples"]) == {"F.1-2B", "F.1-3B"}
    # the engine's torsion screening rule is not an item of the Specification and is never credited
    assert not any(k.startswith("engine rule") for k in reg["items"])
    covered = [k for k in reg["items"] if item_coverage(k)["status"] == "covered"]
    assert len(reg["items"]) == 80 and len(covered) == 65


def _check(name, clause, ratio=0.5, status="ok", demand=10.0, **kw):
    return DesignCheck(name=name, clause=clause, demand=demand, capacity=None if status != "ok" else demand / ratio,
                       ratio=None if status != "ok" else ratio, passed=None if status != "ok" else True,
                       combination="U", status=status, reason="out of scope" if status != "ok" else "", **kw)


def _design(checks):
    m = DesignMemberResult("m", checks, True, by_combination={"U": checks}, status="pass")
    return DesignResults("AISC 360-22", {"m": m}, status="pass")


def test_tier_f_rules():
    ok = _check("compression: flexural buckling", "AISC 360-22 E3, Eq. E3-2, E3-4; B3.1 Eq. B3-1")
    assert tier_f(_design([ok])).passed is True
    # a limit state with partial (b) coverage, used: not publishable, and the record says which
    tors = _check("compression: torsional buckling", "AISC 360-22 E4, Eq. E4-1, E4-2; B3.1 Eq. B3-1")
    t = tier_f(_design([ok, tors]))
    assert t.passed is False and t.category == "not-covered" and set(t.details["lacking"]) == {"Eq. E4-1", "Eq. E4-2"}
    assert "only an intermediate value" in t.details["lacking"]["Eq. E4-1"]["lacking"]
    assert "torsional buckling" in t.details["lacking"]["Eq. E4-1"]["checks"][0]
    # the same limit state with a zero demand is not used: it does not block, and it is counted
    idle = _check("compression: torsional buckling", "AISC 360-22 E4, Eq. E4-1, E4-2; B3.1 Eq. B3-1", ratio=1e-16,
                  demand=1e-13)
    t = tier_f(_design([ok, idle]))
    assert t.passed is True and t.details["zeroDemandChecksNotCovered"] == 1
    # notChecked with a demand blocks; without a demand it does not
    nc = _check("shear along local y", "AISC 360-22 Chapter G", status="notChecked", demand=5.0)
    t = tier_f(_design([ok, nc]))
    assert t.passed is False and "notChecked (out of scope)" in t.details["notCheckedOrRefused"][0]
    nc0 = _check("shear along local y", "AISC 360-22 Chapter G", status="notChecked", demand=0.0)
    assert tier_f(_design([ok, nc0])).passed is True
    # an item nobody has tested
    new = _check("something new", "AISC 360-22 J4, Eq. J4-1")
    t = tier_f(_design([new]))
    assert t.passed is False and "no hand calculation (a); no Design Examples reproduction (b)" in \
        t.details["lacking"]["Eq. J4-1"]["lacking"]
    # a missing registry never passes
    assert tier_f(_design([ok]), {"items": {}, "missing": True}).passed is False


def test_registry_is_up_to_date_with_the_design_tests():
    """Without the user's shapes database (the tests hide it): everything that does not need it is re-derived
    and compared; the entries that need it are reported as not recomputed."""
    assert COVERAGE_FILE.is_file()
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "build_design_coverage.py"), "--check"],
                         capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stdout[-2000:] + out.stderr[-2000:]
    assert "NOT recomputed" in out.stdout and "does not need the shapes database" in out.stdout


def test_registry_is_up_to_date_in_full_with_the_users_shapes_database(shapes_db):
    """With the database (skipped without it): the whole registry is re-derived, byte for byte."""
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "build_design_coverage.py"), "--check"],
                         capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stdout[-2000:] + out.stderr[-2000:]
    assert "recomputed with the user's shapes database" in out.stdout


def test_check_without_the_database_still_detects_a_stale_registry(tmp_path, monkeypatch):
    """The part that needs no database is really compared: the projection used by ``--check`` differs when a
    database-free entry of the stored registry is changed, and does not when only a database entry is."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_design_coverage", ROOT / "tools" / "build_design_coverage.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    stored = json.loads(COVERAGE_FILE.read_text(encoding="utf-8"))
    base = tool.dump(tool.without_database(stored))
    assert "test_design_endtoend" not in base and "Eq. E3-2" in base
    changed = json.loads(json.dumps(stored))
    free = next(b for b in changed["items"]["Eq. E3-2"]["b"] if not b["needsShapesDatabase"])
    free["level"] = "detail"
    assert tool.dump(tool.without_database(changed)) != base
    changed = json.loads(json.dumps(stored))
    changed["items"]["Eq. F2-7"]["b"] = []
    assert tool.dump(tool.without_database(changed)) == base
    # writing without the database keeps the stored database entries; a vanished test is refused
    merged = tool.merge_stored_database_entries(tool.without_database(stored) | {
        "comparedValuesNotAttributedToACheck": 0}, stored)
    assert tool.dump(merged) == COVERAGE_FILE.read_text(encoding="utf-8")
    broken = json.loads(json.dumps(stored))
    broken["items"]["Eq. F2-7"]["b"][0]["test"] = "tests/test_design_endtoend.py::test_that_was_removed"
    with pytest.raises(SystemExit, match="no longer exists"):
        tool.merge_stored_database_entries(tool.without_database(stored), broken)
