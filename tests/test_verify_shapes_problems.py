"""Problems of the verification library that NAME standard shapes (``model.template.json`` instead of
``model.json``, ``"requires": ["shapes-database"]`` in problem.json).

The numbers of a named shape are not in the repository: the engine completes the model at run time from
the user's own copy of the AISC Shapes Database.  Without the database such a problem is "not-run":
neither passed nor failed, reported with the reason, and ``benchfea verify`` does not exit nonzero for it.

The first part uses a MADE-UP database (the invented rows of tests/test_shapes_reader.py) and needs
nothing else.  The second part checks the committed library (aisc-commentary, aisc-de): what is committed
needs no database and holds no section number; with the user's real database (fixture ``shapes_db``,
skipped without it) the statements of the READMEs and of quarantine.py are recomputed.
"""
import csv
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from benchfea import cli
from benchfea.model import build_model
from benchfea.solve import analyze
from benchfea.verify import ProblemError, find_problems, load_problem, verify_library, verify_problem
from benchfea.verify.problems import MODEL_FILE, TEMPLATE_FILE, database_absent, evaluate_targets
from test_shapes_reader import HEADER, ROWS

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "verification" / "problems"
DERIVED = LIBRARY / "derived"
COMMENTARY, DE = LIBRARY / "aisc-commentary", LIBRARY / "aisc-de"


# ============================================================================== made-up database
@pytest.fixture
def made_up_db(tmp_path, monkeypatch):
    """A database file of the real layout with INVENTED rows (shape 'WX10X1': A = 10, Ix = 170, ...)."""
    path = tmp_path / "made-up-shapes.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([HEADER, *ROWS])
    monkeypatch.setenv("BENCHFEA_SHAPES_DB", str(path))
    return path


def named_problem(tmp_path, shape="WX10X1", status="active", value=None):
    """A cantilever of the made-up shape WX10X1 (E = 29000, L = 100, tip load 1): tip deflection
    P L^3 / (3 E I) with the INVENTED Ix = 170 of tests/test_shapes_reader.py."""
    d = tmp_path / "lib" / "made-up" / "cantilever-named-shape"
    d.mkdir(parents=True)
    model = {"name": "t", "formatVersion": "1.0.0", "units": {"force": "kip", "length": "in"},
             "conventions": {"verticalAxis": "Z"},
             "nodes": {"a": {"x": 0.0, "y": 0.0, "z": 0.0}, "b": {"x": 100.0, "y": 0.0, "z": 0.0}},
             "supports": {"a": {"type": "fixed"}},
             "materials": {"M": {"E": 29000.0, "nu": 0.3}},
             "sections": {"S": {"type": "standard", "shape": shape}},
             "members": {"m": {"i": "a", "j": "b", "section": "S", "material": "M"}},
             "loadCases": {"L": {"loads": [{"type": "nodal", "node": "b", "Fz": -1.0}]}},
             "combinations": {"C": {"factors": {"L": 1.0}}}, "analysis": {"shearDeformation": False}}
    problem = {"id": d.name, "title": "cantilever of a named shape", "tier": "A", "basis": "derived-here",
               "source": {"work": "test"}, "requires": ["shapes-database"], "status": status,
               "targets": [{"extract": "nodeDisplacement", "node": "b", "dof": "uz",
                            "value": -(100.0 ** 3) / (3.0 * 29000.0 * 170.0) if value is None else value,
                            "unit": "in", "tolerance": {"rel": 1e-6}}]}
    if status == "quarantined":
        problem["quarantine"] = {"diagnosis": "test"}
    (d / TEMPLATE_FILE).write_text(json.dumps(model))
    (d / "problem.json").write_text(json.dumps(problem))
    return d


def test_without_a_database_the_problem_is_not_run_neither_passed_nor_failed(tmp_path, capsys):
    d = named_problem(tmp_path)
    spec = load_problem(d)
    assert spec.requires_shapes_database and spec.model_path.name == TEMPLATE_FILE
    assert "database absent" in database_absent()
    r = verify_problem(d, tiers="AD")
    assert r.outcome == "not-run" and "database absent" in r.not_run_reason and "BENCHFEA_SHAPES_DB" in r.not_run_reason
    assert r.targets == [] and r.model_record is None and not r.failures
    assert r.to_dict()["requires"] == ["shapes-database"] and r.to_dict()["notRunReason"] == r.not_run_reason
    lib = verify_library(tmp_path / "lib", tiers="AD")
    assert lib.ok and lib.counts() == {"passed": 0, "failed": 0, "quarantined": 0, "invalid": 0, "not-run": 1}
    assert cli.main(["verify", str(d), "--tiers", "AD"]) == 0
    out = capsys.readouterr().out
    assert "NOT RUN" in out and "database absent" in out and "PASSED" not in out
    assert cli.main(["verify", str(tmp_path / "lib"), "--tiers", "AD"]) == 0
    out = capsys.readouterr().out
    assert "0 passed, 0 FAILED, 0 quarantined, 0 invalid, 1 not run" in out
    assert "neither passed nor failed" in out


def test_a_quarantined_problem_without_a_database_is_not_run_too(tmp_path):
    r = verify_problem(named_problem(tmp_path, status="quarantined"), tiers="AD")
    assert r.outcome == "not-run" and r.declared_status == "quarantined"


def test_with_a_database_the_model_is_completed_at_run_time_and_the_problem_is_judged(tmp_path, made_up_db):
    assert database_absent() is None
    d = named_problem(tmp_path)
    r = verify_problem(d, tiers="AD")
    assert r.outcome == "passed" and len(r.targets) == 1 and r.targets[0].passed
    wrong = named_problem(tmp_path / "w", value=-0.1)
    r = verify_problem(wrong, tiers="AD")
    assert r.outcome == "failed" and not r.targets[0].passed                 # run, and judged: not "not-run"


def test_a_database_that_lacks_the_shape_is_a_failure_not_a_skip(tmp_path, made_up_db):
    r = verify_problem(named_problem(tmp_path, shape="WX99X9"), tiers="AD")
    assert r.outcome == "failed" and "no results" in r.failures[0] and "WX99X9" in r.failures[0]


def test_a_database_file_that_cannot_be_read_is_a_failure_not_a_skip(tmp_path, monkeypatch):
    bad = tmp_path / "not-a-database.csv"
    bad.write_text("nothing,here\n1,2\n")
    monkeypatch.setenv("BENCHFEA_SHAPES_DB", str(bad))
    r = verify_problem(named_problem(tmp_path), tiers="AD")
    assert r.outcome == "failed"


def _edit(d, problem=None, model_file=None):
    if problem:
        data = json.loads((d / "problem.json").read_text())
        problem(data)
        (d / "problem.json").write_text(json.dumps(data))
    if model_file:
        model_file(d)
    return d


@pytest.mark.parametrize("change, message", [
    (dict(problem=lambda p: p.pop("requires")), "go together"),
    (dict(problem=lambda p: p.update(requires=["something-else"])), "'requires' must be absent or"),
    (dict(model_file=lambda d: shutil.copy(d / TEMPLATE_FILE, d / MODEL_FILE)), "holds both"),
    (dict(model_file=lambda d: (d / TEMPLATE_FILE).rename(d / MODEL_FILE)), "must not need it"),
    (dict(model_file=lambda d: (d / TEMPLATE_FILE).unlink()), "missing"),
    (dict(model_file=lambda d: (d / TEMPLATE_FILE).write_text(
        (d / TEMPLATE_FILE).read_text().replace('"type": "standard", "shape": "WX10X1"',
                                                 '"type": "properties", "A": 1, "Iy": 1, "Iz": 1, "J": 1'))),
     "names no standard shape"),
])
def test_loader_keeps_model_json_free_of_the_database_and_templates_declared(tmp_path, change, message):
    d = _edit(named_problem(tmp_path), **change)
    with pytest.raises(ProblemError) as e:
        load_problem(d)
    assert message in str(e.value)
    assert verify_problem(d).outcome == "invalid"


def test_a_model_json_that_names_a_shape_is_refused_even_without_requires(tmp_path):
    d = tmp_path / "lib" / "derived" / "beam-point-load"
    shutil.copytree(DERIVED / "beam-point-load", d)
    data = json.loads((d / MODEL_FILE).read_text())
    sid = next(iter(data["sections"]))
    data["sections"][sid] = {"type": "standard", "shape": "WX10X1"}
    (d / MODEL_FILE).write_text(json.dumps(data))
    with pytest.raises(ProblemError) as e:
        load_problem(d)
    assert "must not need it" in str(e.value) and TEMPLATE_FILE in str(e.value)


# ============================================================================== the committed library
def test_every_problem_of_the_library_loads_without_the_database():
    dirs = find_problems()
    assert len(dirs) >= 173
    for d in dirs:
        load_problem(d)                                                    # raises ProblemError otherwise


def _named(source):
    return sorted(d for d in source.iterdir() if (d / "problem.json").is_file())


def test_problems_that_name_shapes_commit_a_template_and_no_number_of_the_shape():
    """aisc-commentary (32) and aisc-de (10): a template that names the shape, no model.json, and in the
    template the section is ONLY its name - no property, no override, nothing copied from the database."""
    dirs = _named(COMMENTARY) + _named(DE)
    assert len(_named(COMMENTARY)) == 32 and len(_named(DE)) == 10
    for d in dirs:
        assert (d / TEMPLATE_FILE).is_file() and not (d / MODEL_FILE).exists(), d
        spec = load_problem(d)
        assert spec.requires_shapes_database and "Shapes Database" in spec.limits_note
        sections = json.loads((d / TEMPLATE_FILE).read_text())["sections"]
        named = {k: v for k, v in sections.items() if v["type"] == "standard"}
        assert named
        for v in named.values():
            assert set(v) == {"type", "shape", "description"} and v["shape"] in ("W14X48", "W360X72", "W12X65",
                                                                                 "W18X40")
    # every other problem of the library has a model.json and needs no database
    others = [d for d in find_problems() if d.parent.name not in ("aisc-commentary", "aisc-de")]
    assert others and all((d / MODEL_FILE).is_file() and not load_problem(d).requires for d in others)


def test_the_library_without_the_database_reports_these_problems_as_not_run():
    rep = verify_library(only=["aisc-commentary/case-1-us-without-shear-p150", "aisc-de/c1b-first-order-lrfd",
                               "derived/beam-point-load"], tiers="D")
    by = {r.id: r.outcome for r in rep.problems}
    assert by == {"case-1-us-without-shear-p150": "not-run", "c1b-first-order-lrfd": "not-run",
                  "beam-point-load": "passed"}
    assert rep.ok and rep.counts()["not-run"] == 2 and rep.counts()["passed"] == 1


def _targets(d, shear=None):
    spec = load_problem(d)
    raw = json.loads(spec.model_path.read_text())
    if shear is not None:
        raw["analysis"]["shearDeformation"] = shear
    model = build_model(raw)
    return spec, evaluate_targets(spec, analyze(model).to_document(model))


def test_commentary_benchmarks_with_the_database_properties_meet_every_target(shapes_db):
    """All 64 targets at the Commentary's own 3 % / 5 %, with the listed A and Ix of the named shape and
    nothing calibrated: the six P = 0 targets that used to be reproduced by construction are comparisons
    now and pass on their own.  The largest difference is quoted in the README."""
    worst, p0 = 0.0, 0
    for d in _named(COMMENTARY):
        spec, rows = _targets(d)
        assert spec.status == "active" and len(rows) == 2
        for r in rows:
            assert r.passed and r.tolerance["rel"] in (0.03, 0.05), (d.name, r.label)
            worst = max(worst, r.relative)
        p0 += d.name.endswith("-p0")
    assert p0 == 8
    assert worst < 0.0045                              # README: at most 0.40 % (the tolerance is 3 % / 5 %)


def test_design_example_frames_stay_quarantined_and_their_diagnosis_is_what_the_numbers_show(shapes_db):
    """aisc-de: on the model as the source states it (no shear deformation) every problem misses printed
    targets -> quarantined.  The diagnosis (quarantine.py) says: with shear deformation and the engine's
    labelled shear areas the six first-order problems reproduce all 42 targets, the four second-order
    problems do not.  Recomputed here; the diagnosis is not a way to pass and changes no status."""
    spec = importlib.util.spec_from_file_location("aisc_de_quarantine", DE / "quarantine.py")
    q = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(q)
    for d in _named(DE):
        spec_, stated = _targets(d)
        _, with_shear = _targets(d, shear=True)
        assert spec_.status == "quarantined" and d.name in q.QUARANTINE
        assert json.loads(spec_.model_path.read_text())["analysis"]["shearDeformation"] is False
        missed = sum(not r.passed for r in stated)
        assert missed >= 4 and f"{missed} of 7 printed targets are missed" in spec_.quarantine["diagnosis"]
        missed_shear = sum(not r.passed for r in with_shear)
        if "first-order" in d.name:
            assert missed_shear == 0
        else:
            assert missed_shear >= 2 and f"still misses {missed_shear} of 7" in spec_.quarantine["diagnosis"]
