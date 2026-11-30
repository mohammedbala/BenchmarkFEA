"""Tests on the REAL AISC Shapes Database v16.0, which the user supplies (data/user/README.md).

Every test here is SKIPPED when the file is absent (fixture ``shapes_db`` of conftest.py), so the
suite stays green for a person, and on a build server, without it.  No value of the database is
written in this file: every number compared is read from the user's file while the test runs.

What is tested: the reader against openpyxl, cell by cell; the layout the reader relies on; the
names; the conversion to the engine's unit; the structural invariants of the rows inside the
design scope (tools/build_shapes_evidence.py), above all AISC 360-22 Eq. F2-7 against the listed
r_ts of every I-shape; and the optional example that names shapes.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from benchfea import shapes
from benchfea.cli import main
from benchfea.design import DesignSection
from benchfea.design.aisc360_22.f_flexure import rts_f2_7
from benchfea.model import build_model

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "verification" / "shapes_database_evidence.json"
EXAMPLE = ROOT / "examples" / "with-shapes-database" / "named_shapes_frame.json"
IN = 25.4


@pytest.fixture(scope="module")
def evidence_tool():
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import build_shapes_evidence
    finally:
        sys.path.pop(0)
    return build_shapes_evidence


@pytest.fixture
def db(shapes_db):
    return shapes.database()


def in_scope(db, evidence_tool):
    return [r for r in db.records if evidence_tool.family_of(r) is not None]


# ------------------------------------------------------------------------------- the reader
def test_the_reader_returns_what_openpyxl_returns_for_every_cell(shapes_db):
    """The standard-library reader of benchfea.shapes against openpyxl on the whole database sheet."""
    if shapes_db.suffix.lower() != ".xlsx":
        pytest.skip("the user's database is not an .xlsx file")
    openpyxl = pytest.importorskip("openpyxl")
    header, rows, header_row = shapes.read_sheet(shapes_db)
    wb = openpyxl.load_workbook(shapes_db, read_only=True, data_only=True)
    try:
        sheet = next(ws for ws in wb.worksheets
                     if shapes._is_header(next(ws.iter_rows(min_row=header_row, max_row=header_row,
                                                            values_only=True), ())))
        theirs = [list(r) for r in sheet.iter_rows(values_only=True)]
    finally:
        wb.close()
    assert header == [("" if c is None else str(c).strip()) for c in theirs[header_row - 1]]
    theirs = theirs[header_row:]
    assert len(rows) == len(theirs) > 2000
    cells = 0
    for k, (mine, ref) in enumerate(zip(rows, theirs)):
        mine = mine + [None] * (len(ref) - len(mine))
        assert len(mine) == len(ref), k
        for a, b in zip(mine, ref):
            assert a == b and (isinstance(a, str) == isinstance(b, str)), (k + header_row + 1, a, b)
            cells += 1
    assert cells > 300000


def test_layout_two_blocks_dash_and_text_numbers(shapes_db, db):
    """The layout the reader relies on, checked on the user's file: a US customary block followed by an
    SI block of the same names; the dash for "not applicable"; numbers stored as text are numbers."""
    header, rows, header_row = shapes.read_sheet(shapes_db)
    us, si = shapes._split_blocks(header, shapes_db)
    assert us[shapes.TYPE] == 0 and shapes.TYPE not in si and shapes.NOTE not in si
    assert set(si) == set(us) - {shapes.TYPE, shapes.NOTE}             # the same names, twice
    assert min(si.values()) == max(us.values()) + 1                    # the SI block follows the US block
    assert [n for n in shapes.NUMERIC_COLUMNS if n not in us] == []    # every column the reader uses exists
    assert db.has_si_block
    cells = [c for row in rows for c in row]
    assert any(c == shapes.DASHES[0] for c in cells)                   # the en dash
    texts = [c for row in rows for name in shapes.NUMERIC_COLUMNS for k in (us[name], si[name])
             if k < len(row) and isinstance(c := row[k], str) and c not in shapes.DASHES]
    for t in texts:
        float(t)                                                       # text in a numeric column is a number
    assert len(db.records) == sum(1 for r in rows if any(c is not None for c in r))


def test_every_row_has_a_type_the_reader_knows(db):
    known = set(shapes.I_TYPES + shapes.HOLLOW_TYPES + shapes.ANALYSIS_ONLY_TYPES) | set(shapes.REFUSED_TYPES)
    assert {r.type for r in db.records} <= known


# ------------------------------------------------------------------------------- names
def test_every_shape_is_found_by_each_of_its_names_whatever_the_case(db):
    shadowed = set(db.shadowed_metric_names)
    for pos, rec in enumerate(db.records):
        for name in (rec.label, rec.edi, rec.label.lower(), f" {rec.label[:2]} {rec.label[2:]} "):
            assert db.index[shapes.normalise(name)] == pos, name
        for name in (rec.metric_label, rec.metric_edi):
            if name is not None and shapes.normalise(name) not in shadowed:
                assert db.index[shapes.normalise(name)] == pos, name
    w = shapes.lookup_raw("W14X48")
    assert shapes.lookup_raw("W14x48") is w and shapes.lookup_raw("w14x48") is w
    assert shapes.lookup_raw(w.metric_label) is w


def test_metric_labels_that_are_us_labels_of_another_row_mean_the_us_shape(db):
    stored = json.loads(SUMMARY.read_text())["database"]
    for key in db.shadowed_metric_names:
        us_row = db.records[db.index[key]]
        assert key in (shapes.normalise(us_row.label), shapes.normalise(us_row.edi or ""))
        others = [r for r in db.records if r is not us_row
                  and key in (shapes.normalise(r.metric_label or ""), shapes.normalise(r.metric_edi or ""))]
        assert others and all(r.type == us_row.type for r in others)
    if _same_file(db):
        assert len(db.shadowed_metric_names) == stored["metricLabelsThatAreAlsoUsLabelsOfAnotherRow"]


# ------------------------------------------------------------------------------- lookup and units
def test_every_shape_inside_the_design_scope_is_read_and_converted_exactly(db, evidence_tool):
    """lookup() in the engine's internal length unit (mm) = the listed US customary number times the exact
    power of 25.4, for every row of the families in scope; engine axes x-x -> local z."""
    from fractions import Fraction
    inch = Fraction(254, 10)
    n = 0
    for rec in in_scope(db, evidence_tool):
        p = shapes.lookup(rec.label, "mm")
        native = shapes.lookup(rec.label, "in")
        us = rec.us
        for attr, col, power in (("A", "A", 2), ("Iz", "Ix", 4), ("Iy", "Iy", 4), ("J", "J", 4),
                                 ("Sz", "Sx", 3), ("Zz", "Zx", 3), ("Sy", "Sy", 3), ("Zy", "Zy", 3)):
            assert getattr(native, attr) == us[col], (rec.label, col)
            assert getattr(p, attr) == float(Fraction(us[col]) * inch ** power), (rec.label, col)
        for col, value in native.tabulated.items():
            if col in shapes.UNITS:
                assert value == us[col], (rec.label, col)
                assert p.tabulated[col] == float(Fraction(us[col]) * inch ** shapes.UNITS[col][0]), (rec.label, col)
        assert p.provenance == shapes.PROVENANCE and p.designation == rec.label
        assert p.Asy is not None and p.Asz is not None          # simple definitions, labelled
        assert any("NOT in the database" in a for a in p.approximations)
        n += 1
    assert n > 1000


def test_shape_types_outside_the_design_scope(db):
    """C, MC, WT, MT, ST: analysis properties only; single and double angles: refused with the reason."""
    seen = set()
    for rec in db.records:
        if rec.type in shapes.ANALYSIS_ONLY_TYPES:
            p = shapes.lookup(rec.label, "in")
            assert (p.family, p.Asy, p.Asz, p.dims) == (rec.type, None, None, {}), rec.label
            assert p.A == rec.us["A"] and p.Iz == rec.us["Ix"] and p.Iy == rec.us["Iy"] and p.J == rec.us["J"]
            seen.add(rec.type)
        elif rec.type in shapes.REFUSED_TYPES:
            with pytest.raises(shapes.ShapesDatabaseError) as e:
                shapes.lookup(rec.label, "in")
            assert "type: properties" in e.value.hint
            seen.add(rec.type)
    assert seen == set(shapes.ANALYSIS_ONLY_TYPES) | set(shapes.REFUSED_TYPES)


# ------------------------------------------------------------------------------- invariants
def test_columns_are_listed_with_at_most_three_significant_digits(db, evidence_tool):
    """The premise of the rounding bound: on every row in scope the compared columns are written with at
    most three significant digits."""
    for rec in in_scope(db, evidence_tool):
        for col in evidence_tool.ROUNDED_COLUMNS:
            v = rec.us.get(col)
            if v is not None:
                assert evidence_tool.listed_digits(v) <= evidence_tool.SIGNIFICANT_DIGITS, (rec.label, col)


def test_listed_rts_is_eq_f2_7_of_the_listed_iy_cw_sx_for_every_i_shape(db, evidence_tool):
    """AISC 360-22 Eq. F2-7 as implemented (``rts_f2_7``) against the r_ts listed by AISC, for every W, M,
    S and HP row: the range of the equation over the rounding ranges of Iy, Cw, Sx must overlap the
    rounding range of the listed r_ts.  No tolerance is chosen: the bound is half a unit of the third
    listed digit of each number (tools/build_shapes_evidence.py)."""
    Iv, rounded = evidence_tool.Iv, evidence_tool.rounded
    rows, outside, largest = 0, [], 0.0
    for rec in db.records:
        if rec.type not in shapes.I_TYPES:
            continue
        r = rec.us
        rows += 1
        central = rts_f2_7(r["Iy"], r["Cw"], r["Sx"])
        largest = max(largest, abs(central - r["rts"]) / r["rts"])
        iy, cw, sx = rounded(r["Iy"]), rounded(r["Cw"]), rounded(r["Sx"])
        # Eq. F2-7 rises with Iy and Cw and falls with Sx: its range is spanned by the corners
        rng = Iv(rts_f2_7(iy.lo, cw.lo, sx.hi), rts_f2_7(iy.hi, cw.hi, sx.lo))
        if not rng.overlaps(rounded(r["rts"])):
            outside.append(rec.label)
    assert rows > 300
    assert outside == [], f"{len(outside)} of {rows} rows outside rounding: {outside[:10]}"
    assert largest < 0.01            # not the criterion; only that the central values are of that order


def test_design_section_of_every_i_shape_carries_the_listed_rts_and_ho(db):
    """Through the model: the design view of a named W, M, S, HP shape holds the listed rts, ho, bf/2tf,
    h/tw (internal unit mm), with the database as source."""
    doc = {"formatVersion": "1.0.0", "units": {"force": "kip", "length": "in"},
           "conventions": {"verticalAxis": "Z"},
           "nodes": {"a": {"x": 0, "y": 0, "z": 0}, "b": {"x": 100, "y": 0, "z": 0}},
           "supports": {"a": {"type": "fixed"}}, "materials": {"s": {"E": 29000, "G": 11200, "Fy": 50}},
           "sections": {}, "members": {}, "loadCases": {"P": {"loads": [{"type": "nodal", "node": "b", "Fz": -1}]}},
           "combinations": {"U": {"factors": {"P": 1.0}}}}
    recs = [r for r in db.records if r.type in shapes.I_TYPES]
    for k, r in enumerate(recs):
        doc["sections"][f"s{k}"] = {"type": "standard", "shape": r.label}
    doc["members"]["m"] = {"i": "a", "j": "b", "section": "s0", "material": "s"}
    model = build_model(doc)
    for k, r in enumerate(recs):
        s = DesignSection.from_model(model.sections[f"s{k}"])
        assert s.dims["rts"] == pytest.approx(r.us["rts"] * IN, rel=1e-14), r.label
        assert s.dims["ho"] == pytest.approx(r.us["ho"] * IN, rel=1e-14), r.label
        assert s.elements["flange"].ratio == r.us["bf/2tf"] and s.elements["web"].ratio == r.us["h/tw"], r.label
        assert s.ry == pytest.approx(r.us["ry"] * IN, rel=1e-14) and "AISC Shapes Database v16.0" in s.source("rts")


def _same_file(db) -> bool:
    import hashlib
    stored = json.loads(SUMMARY.read_text())["database"]["sha256"]
    return hashlib.sha256(db.path.read_bytes()).hexdigest() == stored


def test_the_stored_summary_is_what_the_database_gives(db, evidence_tool):
    """verification/shapes_database_evidence.json (counts and relative differences, no database value) is
    what tools/build_shapes_evidence.py computes from the user's file -- including every count of rows
    OUTSIDE the rounding bound, which are reported, not hidden.  Skipped, with the reason, when the
    user's file is not the copy the summary was computed from."""
    if not _same_file(db):
        pytest.skip("the user's shapes database is not the copy (SHA-256) the stored summary was computed from; "
                    "run `python3 tools/build_shapes_evidence.py --list` to see what your copy gives")
    doc = evidence_tool.evaluate(db)
    stored = json.loads(SUMMARY.read_text())
    assert doc == stored
    by_id = {c["id"]: c for c in doc["rounding"]}
    # what the rounding of the listed values supports on every row (asserted, not merely recorded):
    for cid in ("rts-eq-F2-7", "ho", "Sx-I", "Sy-I", "bf-2tf", "h-flat", "b-flat", "h-tdes", "b-tdes",
                "rx-rect", "ry-rect", "Sx-rect", "J-round"):
        assert by_id[cid]["outsideRounding"] == 0 and by_id[cid]["rows"] > 200, cid
    # D/t is never (inside diameter)/t: the note of the Readme sheet on that column is not what the numbers are
    assert by_id["D-t-inside"]["withinRounding"] == 0 and by_id["D-t-inside"]["rows"] > 0
    # the web ratio of W-shapes is (d - 2 kdes)/tw on every row; M, S, HP are the rows outside
    assert "W" not in by_id["h-tw"]["outsideByType"]


def test_evidence_tool_check_mode(shapes_db):
    env = dict(os.environ, BENCHFEA_SHAPES_DB=str(shapes_db))
    p = subprocess.run([sys.executable, str(ROOT / "tools" / "build_shapes_evidence.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT, env=env)
    if "out of date" in p.stdout and not _same_file(shapes.database()):
        pytest.skip("the user's shapes database is not the copy the stored summary was computed from")
    assert p.returncode == 0, p.stdout + p.stderr


# ------------------------------------------------------------------------------- the Design Examples
#: key of ``inputs`` in tests/design_examples/*.json (values PRINTED by the AISC Design Examples v16.0 for
#: the example's shape, with their page in the same file) -> column of the database
PRINTED = {"Ag": "A", "d": "d", "bf": "bf", "tf": "tf", "tw": "tw", "kdes": "kdes", "rx": "rx", "ry": "ry",
           "Ix": "Ix", "Iy": "Iy", "Zx": "Zx", "Zy": "Zy", "Sx": "Sx", "Sy": "Sy", "J": "J", "Cw": "Cw",
           "rts": "rts", "ho": "ho", "bf_2tf": "bf/2tf", "h_tw": "h/tw", "b_t": "b/tdes", "h_t": "h/tdes",
           "D_t": "D/t", "t": "tdes", "H": "Ht", "B": "B", "D": "OD", "I": "Ix", "Z": "Zx", "S": "Sx", "r": "rx"}
#: shapes the example titles spell in words
SPELLED = {"Pipe 10 Std.": "Pipe10STD", "Pipe 8 x-Strong": "Pipe8XS"}


def _shape_named_in(title: str) -> str | None:
    import re
    for words, label in SPELLED.items():
        if words in title:
            return label
    m = re.search(r"\b(?:W|HSS|WT|L)\d[\w./-]*(?:x[\w./-]+)+", title)
    return m.group(0).rstrip(",.") if m else None


def test_section_values_printed_by_the_design_examples_are_the_values_of_the_database(db):
    """Every section value that the stored cases of the AISC Design Examples v16.0 print for a named
    shape (tests/design_examples/*.json: the examples' own printed data, with page references) is the
    value the reader returns for that shape and column.  Equality, no tolerance: both are the same
    three-digit listing.  This ties the columns of the database (and the reader's mapping) to a second
    opened AISC source, including r_ts, h_o, the width-to-thickness ratios and the design thickness."""
    compared, shapes_seen, columns = 0, set(), set()
    for path in sorted((ROOT / "tests" / "design_examples").glob("*.json")):
        for eid, ex in json.loads(path.read_text())["examples"].items():
            name = _shape_named_in(ex["title"])
            if name is None:
                continue                                   # a built-up section, or no shape in the title
            rec = shapes.lookup_raw(name)
            for key, value in ex["inputs"].items():
                col = PRINTED.get(key)
                if col is None or rec.us.get(col) is None:
                    continue
                assert rec.us[col] == value, (path.name, eid, name, key)
                compared += 1
                shapes_seen.add(rec.label)
                columns.add(col)
    assert compared >= 100 and len(shapes_seen) >= 20       # that the comparison is not empty
    assert {"rts", "ho", "bf/2tf", "h/tw", "b/tdes", "h/tdes", "D/t", "tdes", "kdes", "J", "Zx", "Sx"} <= columns


# ------------------------------------------------------------------------------- the optional example
def test_optional_example_with_named_shapes(shapes_db, tmp_path, capsys):
    """examples/with-shapes-database/: validates, runs and is designed; every section value in the design
    output is the listed one and names the database."""
    assert main(["validate", str(EXAMPLE)]) == 0
    out, res = tmp_path / "d.json", tmp_path / "r.json"
    code = main(["design", str(EXAMPLE), "-o", str(out), "--results", str(res)])
    capsys.readouterr()
    assert code == 0
    doc = json.loads(out.read_text())
    assert doc["status"] in ("pass", "conditional")
    model = json.loads(EXAMPLE.read_text())
    beam = shapes.lookup_raw(model["sections"]["beam"]["shape"])
    ltb = next(c for c in doc["members"]["BM"]["checks"] if "lateral-torsional" in c["name"])
    for name, col in (("rts", "rts"), ("ho", "ho"), ("J", "J"), ("Sx", "Sx"), ("Zx", "Zx"), ("ry", "ry"),
                      ("lambda flange", "bf/2tf"), ("lambda web", "h/tw")):
        entry = ltb["inputs"][name]
        assert entry["value"] == pytest.approx(beam.us[col], rel=1e-12), name
        assert entry["source"] == f"section:beam = {beam.label}; {shapes.PROVENANCE}", name
    for mid, section in (("CA", "column-W"), ("CB", "column-HSS"), ("X1", "brace")):
        rec = shapes.lookup_raw(model["sections"][section]["shape"])
        check = next(c for c in doc["members"][mid]["checks"] if "flexural buckling about the major" in c["name"])
        assert check["inputs"]["rx"]["value"] == pytest.approx(rec.us["rx"], rel=1e-12)
        assert check["inputs"]["Ag"]["value"] == pytest.approx(rec.us["A"], rel=1e-12)
        assert shapes.DATABASE in check["inputs"]["rx"]["source"]
    used = {d["path"] for d in json.loads(res.read_text())["defaultsUsed"]}
    assert "/sections/beam/overrides/Asy" in used


def test_optional_example_is_refused_without_the_database(capsys):
    """No ``shapes_db`` fixture here: the database is hidden (conftest), as for a user without it."""
    assert main(["validate", str(EXAMPLE)]) == 1
    text = capsys.readouterr()
    assert "data/user/aisc-shapes-database-v16.0.xlsx" in text.out + text.err
