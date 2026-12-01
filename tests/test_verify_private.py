"""Private validation sets (docs/VERIFICATION.md, "Private validation sets"): problem directories outside the
repository, run with the loader, tolerance policy and quarantine mechanism of the published library, only
when asked for, reported separately, and never written into a generated document of the repository.

The private problem used here is INVENTED for the test (a cantilever with an end load, target P L^3 / 3 E I
worked out in the test) and is created in a temporary directory.  No test reads the real
``verification/private`` directory of a checkout."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

from benchfea import cli
from benchfea import verify as V
from benchfea.verify import private as PV
from benchfea.verify.record import LibraryReport

ROOT = Path(__file__).resolve().parents[1]
E, I, L, P = 200.0e6, 4.0e-5, 3.0, 12.0                      # kN/m^2, m^4, m, kN
TIP = P * L ** 3 / (3.0 * E * I)                             # 0.0135 m


def tiny_problem(directory: Path, *, value=-TIP, status="active", tolerance=None, quarantine=None) -> Path:
    directory.mkdir(parents=True)
    model = {"formatVersion": "1.0.0", "units": {"force": "kN", "length": "m"}, "conventions": {"verticalAxis": "Z"},
             "nodes": {"A": {"x": 0, "y": 0, "z": 0}, "B": {"x": L, "y": 0, "z": 0}},
             "supports": {"A": {"type": "fixed"}},
             "materials": {"M": {"E": E, "nu": 0.3}},
             "sections": {"S": {"type": "properties", "A": 0.01, "Iy": I, "Iz": I, "J": I}},
             "members": {"m": {"i": "A", "j": "B", "section": "S", "material": "M"}},
             "loadCases": {"Q": {"loads": [{"type": "nodal", "node": "B", "Fz": -P}]}},
             "combinations": {"C": {"factors": {"Q": 1.0}}},
             "analysis": {"shearDeformation": False}}
    problem = {"id": directory.name, "title": "Invented cantilever with an end load", "tier": "A",
               "source": {"work": "invented for the tests of the private-set mechanism; derived here"},
               "basis": "derived-here", "analysis": "tip deflection P L^3 / (3 E I)",
               "targets": [{"extract": "nodeDisplacement", "node": "B", "dof": "uz", "value": value, "unit": "m",
                            "tolerance": tolerance or {"rel": 1e-6}}],
               "status": status}
    if quarantine:
        problem["quarantine"] = {"diagnosis": quarantine}
    (directory / "model.json").write_text(json.dumps(model), encoding="utf-8")
    (directory / "problem.json").write_text(json.dumps(problem), encoding="utf-8")
    return directory


@pytest.fixture
def private_set(tmp_path):
    """<tmp>/verification/private/vendor-x/cantilever, next to an empty <tmp>/verification/problems."""
    (tmp_path / "verification" / "problems").mkdir(parents=True)
    root = tmp_path / "verification" / "private"
    tiny_problem(root / "vendor-x" / "cantilever")
    return root


@pytest.fixture
def no_real_private(monkeypatch, tmp_path):
    """The default search starts in a temporary tree, so that a private set of this checkout is not read."""
    monkeypatch.delenv(PV.ENV_PRIVATE, raising=False)
    monkeypatch.setattr(PV, "library_root", lambda start=None: tmp_path / "verification" / "problems")


# ============================================================================== where private sets are found
def test_private_roots_default_directory_and_environment_variable(tmp_path, private_set, no_real_private, monkeypatch):
    assert PV.private_roots() == [private_set]                         # verification/private next to the library
    other = tmp_path / "elsewhere"
    tiny_problem(other / "client-y" / "cantilever")
    monkeypatch.setenv(PV.ENV_PRIVATE, os.pathsep.join([str(other), str(tmp_path / "missing"), str(private_set)]))
    assert PV.private_roots() == [other, private_set]                  # missing ignored, no duplicate
    assert PV.count_private_problems() == 2


def test_no_private_directory_means_no_private_roots(tmp_path, no_real_private):
    (tmp_path / "verification" / "problems").mkdir(parents=True)
    assert PV.private_roots() == [] and PV.count_private_problems() == 0


def test_is_private(tmp_path, private_set, no_real_private, monkeypatch):
    assert PV.is_private(private_set / "vendor-x" / "cantilever")
    assert PV.is_private(Path("/somewhere/else/verification/private/set/p"))     # by its place alone
    assert not PV.is_private(ROOT / "verification" / "problems" / "derived" / "beam-point-load")
    other = tmp_path / "elsewhere"
    other.mkdir()
    assert not PV.is_private(other / "p")
    monkeypatch.setenv(PV.ENV_PRIVATE, str(other))
    assert PV.is_private(other / "p")


def test_the_private_directory_of_a_checkout_is_git_ignored():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "verification/private/" in lines


# ============================================================================== same loader, policy, quarantine
def test_private_problem_runs_with_the_same_loader_and_policy(private_set):
    [report] = V.verify_private([private_set], tiers="AD")
    [r] = report.problems
    assert r.outcome == "passed" and r.targets[0].relative < 1e-9
    assert r.targets[0].expected == pytest.approx(-TIP)


def test_private_problem_with_a_wrong_target_fails_and_a_loose_tolerance_is_refused(tmp_path):
    root = tmp_path / "verification" / "private"
    tiny_problem(root / "s" / "wrong", value=-TIP * 1.001)
    tiny_problem(root / "s" / "loose", tolerance={"rel": 1e-9})          # below the floor of the policy
    tiny_problem(root / "s" / "held", value=-TIP * 1.001, status="quarantined",
                 quarantine="invented: the target is wrong on purpose")
    [report] = V.verify_private([root], tiers="AD")
    outcome = {r.id: r.outcome for r in report.problems}
    assert outcome == {"wrong": "failed", "loose": "invalid", "held": "quarantined"}
    assert not report.ok and report.counts()["passed"] == 0


# ============================================================================== never part of the published library
def test_published_library_holds_no_private_problem_even_when_a_private_set_exists(private_set, monkeypatch):
    monkeypatch.setenv(PV.ENV_PRIVATE, str(private_set))
    lib = V.library_root(ROOT)
    assert lib == ROOT / "verification" / "problems"
    dirs = V.find_problems(lib)
    assert dirs and not any(PV.is_private(d) for d in dirs)
    assert not any("private" in d.relative_to(lib).parts for d in dirs)


def test_assert_public_refuses_a_report_with_a_private_problem(private_set, tmp_path):
    [report] = V.verify_private([private_set], tiers="D")
    with pytest.raises(V.PrivateContentError, match="private validation set"):
        V.assert_public(report)
    public = tmp_path / "lib"
    tiny_problem(public / "src" / "cantilever")
    V.assert_public(V.verify_library(public, tiers="D"))                 # an ordinary library is accepted


def _report_tool():
    spec = importlib.util.spec_from_file_location("build_verification_report_private_test",
                                                  ROOT / "tools" / "build_verification_report.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


def test_report_tool_reads_the_published_library_only_and_refuses_private_content(private_set, monkeypatch):
    tool = _report_tool()
    seen = {}

    def fake(root=None, **kw):
        seen["root"] = root
        return LibraryReport(str(root), [])

    monkeypatch.setattr(tool.V, "verify_library", fake)
    tool.published_library(1.0)
    assert Path(seen["root"]) == ROOT / "verification" / "problems"       # explicit root: the published library
    monkeypatch.undo()
    # were the generator ever pointed at a private set, it stops before a line of the document is written
    monkeypatch.setattr(tool.V, "library_root", lambda start=None: private_set)
    with pytest.raises(V.PrivateContentError):
        tool.published_library(5.0, tiers="D")


def test_report_tool_main_goes_through_the_guarded_function(monkeypatch, tmp_path):
    tool = _report_tool()

    class Reached(Exception):
        pass

    def stop(*a, **k):
        raise Reached

    monkeypatch.setattr(tool, "published_library", stop)
    monkeypatch.setattr(tool, "OUT", tmp_path / "report.md")
    with pytest.raises(Reached):
        tool.main(["--no-bank"])
    assert not (tmp_path / "report.md").exists()


# ============================================================================== command line
def test_cli_private_block_exit_codes_and_json(private_set, tmp_path, capsys):
    assert cli.main(["verify", "--private", str(private_set), "--tiers", "AD"]) == 0
    out = capsys.readouterr().out
    assert "PRIVATE validation set(s)" in out and "vendor-x/cantilever" in out
    assert "not part of what 'verified' means for the published library" in out
    assert cli.main(["verify", "--private", str(private_set), "--tiers", "AD", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["library"] is None and payload["private"][0]["counts"]["passed"] == 1
    tiny_problem(private_set / "vendor-x" / "wrong", value=-TIP * 1.01)
    assert cli.main(["verify", "--private", str(private_set), "--tiers", "AD"]) == 5      # an active one fails
    capsys.readouterr()
    assert cli.main(["verify", "--private", str(tmp_path / "missing")]) == 2
    assert cli.main(["verify", str(private_set / "vendor-x" / "cantilever"), "--private"]) == 2
    assert "--private" in capsys.readouterr().err
    # one private problem is run like any problem directory
    assert cli.main(["verify", str(private_set / "vendor-x" / "cantilever"), "--tiers", "AD"]) == 0


def test_cli_all_never_runs_a_private_set_unless_asked(private_set, monkeypatch, capsys):
    calls = []

    def fake(root=None, **kw):
        calls.append(root)
        return LibraryReport(str(root or "published"), [])

    monkeypatch.setenv(PV.ENV_PRIVATE, str(private_set))
    monkeypatch.setattr(V, "verify_library", fake)
    monkeypatch.setattr(PV, "verify_library", fake)
    cli.main(["verify", "--all"])
    assert calls == [None]                                   # the default root: verification/problems, nothing else
    calls.clear()
    cli.main(["verify", "--all", "--private", str(private_set)])
    assert calls == [None, private_set]                      # published library first, then the private block
    out = capsys.readouterr().out
    assert out.index("Published library") < out.index("PRIVATE validation set(s)")


def test_cli_private_without_directory_uses_the_default_places(private_set, no_real_private, capsys):
    assert cli.main(["verify", "--private", "--tiers", "AD"]) == 0
    assert "vendor-x/cantilever" in capsys.readouterr().out


def test_cli_private_without_any_set_is_a_usage_error(tmp_path, no_real_private, capsys):
    (tmp_path / "verification" / "problems").mkdir(parents=True)
    assert cli.main(["verify", "--private"]) == 2
    assert "no private validation set found" in capsys.readouterr().err
