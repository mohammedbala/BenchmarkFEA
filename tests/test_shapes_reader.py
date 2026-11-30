"""The reader of the user-supplied AISC Shapes Database (``benchfea.shapes``), tested on MADE-UP files
that have the layout of the real one: two sheets, a header row with a US customary block followed by
an SI block of the same names, the dash for "not applicable", numbers stored as text, empty rows at
the end.  Every number below is invented for the test; none is a value of the database.  These tests
need neither the database nor openpyxl.  The tests on the real file are in test_shapes_database.py.
"""
import json
import zipfile
from fractions import Fraction
from xml.sax.saxutils import escape

import pytest

from benchfea import shapes
from benchfea.cli import main
from benchfea.design import DesignSection
from benchfea.model import build_model
from benchfea.problems import ModelInvalid

IN = 25.4
DASH = "–"

US = ["Type", "EDI_Std_Nomenclature", "AISC_Manual_Label", "T_F", "W", "A", "d", "Ht", "h", "OD", "bf", "B", "b",
      "ID", "tw", "tf", "tnom", "tdes", "kdes", "k1", "bf/2tf", "b/tdes", "h/tw", "h/tdes", "D/t", "Ix", "Zx",
      "Sx", "rx", "Iy", "Zy", "Sy", "ry", "J", "Cw", "rts", "ho", "T"]
SI = US[1:3] + US[4:]                                    # the SI block repeats the names; no Type, no T_F


def _row(typ, edi, label, metric, **v):
    """One sheet row: US block values from ``v``; the SI block holds the metric label and DELIBERATELY
    WRONG numbers (-1), so that a reader that took a number from the SI block would be caught."""
    us = [typ, edi, label, DASH] + [v.get(c, DASH) for c in US[4:]]
    si = [metric, metric] + [(-1.0 if c in v else DASH) for c in SI[2:]]
    return us + si


ROWS = [
    # an I-shape whose listed rts, ho, ratios and radii are NOT what the formulas give from the other
    # numbers (so the test can tell "listed" from "computed")
    _row("W", "WX10X1", "WX10X1", "WX250X1.5", W=40.0, A=10.0, d=10.0, bf=8.0, tw=0.3, tf=0.5, kdes=0.9, k1=0.75,
         T=8.25, Ix=170.0, Zx=38.0, Sx=34.0, rx=4.5, Iy=43.0, Zy=16.0, Sy=10.75, ry=2.5, J=0.6, Cw=1000.0,
         rts=2.75, ho=9.25, **{"bf/2tf": 7.5, "h/tw": 30.0}),
    _row("HSS", "HSSX6X4X.250", "HSSX6X4X1/4", "HSSX152X102X6", W=15.0, A=4.0, Ht=6.0, B=4.0, h=5.25, b="3.25",
         tnom=0.25, tdes=0.2, Ix=20.0, Zx=8.0, Sx=6.7, rx=2.3, Iy=10.0, Zy=6.0, Sy=5.0, ry=1.6, J=22.0,
         **{"h/tdes": 26.0, "b/tdes": 16.0}),
    _row("HSS", "HSSX5X.250", "HSSX5.000X0.250", "HSSX127X6", W=12.0, A=3.0, OD=5.0, tnom=0.25, tdes=0.2,
         Ix=7.0, Zx=3.0, Sx=2.5, rx=1.5, Iy=7.0, Zy=3.0, Sy=2.5, ry=1.5, J=14.0, **{"D/t": 24.0}),
    # a pipe whose METRIC label of the next row is this row's US label (as happens in the real file)
    _row("PIPE", "PipeX20SCH40", "PipeX20STD", "PipeX500STD", W=100.0, A=30.0, OD=20.0, ID=19.0, tnom=0.4,
         tdes=0.35, Ix=1400.0, Zx=180.0, Sx=140.0, rx=6.9, Iy=1400.0, Zy=180.0, Sy=140.0, ry=6.9, J=2800.0,
         **{"D/t": 57.0}),
    _row("PIPE", "PipeX3/4SCH40", "PipeX3/4STD", "PipeX20STD", W=1.0, A=0.3, OD=1.0, ID=0.8, tnom=0.11, tdes=0.1,
         Ix=0.03, Zx=0.09, Sx=0.07, rx=0.33, Iy=0.03, Zy=0.09, Sy=0.07, ry=0.33, J=0.06, **{"D/t": 10.0}),
    _row("C", "CX10X30", "CX10X30", "CX250X45", W=30.0, A=9.0, d=10.0, bf=3.0, tw=0.7, tf=0.4, kdes=1.0,
         Ix=100.0, Zx=27.0, Sx=21.0, rx=3.4, Iy=4.0, Zy=3.8, Sy=1.7, ry=0.67, J=1.2, Cw=80.0, **{"h/tw": 12.0}),
    _row("L", "LX4X4X1/2", "LX4X4X1/2", "LX102X102X12.7", W=13.0, A=3.75, d=4.0, b=4.0, Ix=5.5, Zx=3.5, Sx=2.0,
         rx=1.2, Iy=5.5, Zy=3.5, Sy=2.0, ry=1.2, J=0.3, Cw=0.4),
    _row("2L", "2LX4X4X1/2", "2LX4X4X1/2", "2LX102X102X12.7", W=26.0, A=7.5, d=4.0, b=4.0, Ix=11.0, Zx=7.0,
         Sx=4.0, rx=1.2, Iy=21.0, Zy=9.0, Sy=5.0, ry=1.7),
]
HEADER = US + SI


def write_xlsx(path, sheets):
    """A minimal .xlsx written by hand: text as shared strings, numbers as numbers, ``None`` = no cell."""
    strings, index = [], {}

    def sid(text):
        if text not in index:
            index[text] = len(strings)
            strings.append(text)
        return index[text]

    def col(n):
        s = ""
        n += 1
        while n:
            n, r = divmod(n - 1, 26)
            s = chr(65 + r) + s
        return s

    parts = {}
    for k, (_, rows) in enumerate(sheets, 1):
        xml = ['<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/'
               'spreadsheetml/2006/main"><sheetData>']
        for r, row in enumerate(rows, 1):
            xml.append(f'<row r="{r}">')
            for c, v in enumerate(row):
                if v is None:
                    continue
                ref = f"{col(c)}{r}"
                if isinstance(v, str):
                    xml.append(f'<c r="{ref}" t="s"><v>{sid(v)}</v></c>')
                else:
                    xml.append(f'<c r="{ref}"><v>{v!r}</v></c>')
            xml.append("</row>")
        xml.append("</sheetData></worksheet>")
        parts[f"xl/worksheets/sheet{k}.xml"] = "".join(xml)
    ns = "http://schemas.openxmlformats.org"
    parts["xl/sharedStrings.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="{ns}/spreadsheetml/2006/main">'
        + "".join(f"<si><t>{escape(s)}</t></si>" for s in strings) + "</sst>")
    parts["xl/workbook.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="{ns}/spreadsheetml/2006/main" '
        f'xmlns:r="{ns}/officeDocument/2006/relationships"><sheets>'
        + "".join(f'<sheet name="{escape(name)}" sheetId="{k}" r:id="rId{k}"/>'
                  for k, (name, _) in enumerate(sheets, 1)) + "</sheets></workbook>")
    parts["xl/_rels/workbook.xml.rels"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{ns}/package/2006/relationships">'
        + "".join(f'<Relationship Id="rId{k}" Type="{ns}/officeDocument/2006/relationships/worksheet" '
                  f'Target="worksheets/sheet{k}.xml"/>' for k in range(1, len(sheets) + 1)) + "</Relationships>")
    ct = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    parts["[Content_Types].xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="{ns}/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{ct}.sheet.main+xml"/>'
        f'<Override PartName="/xl/sharedStrings.xml" ContentType="{ct}.sharedStrings+xml"/>'
        + "".join(f'<Override PartName="/xl/worksheets/sheet{k}.xml" ContentType="{ct}.worksheet+xml"/>'
                  for k in range(1, len(sheets) + 1)) + "</Types>")
    parts["_rels/.rels"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{ns}/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{ns}/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(name, text)
    return path


def make_db(tmp_path, monkeypatch, rows=None, header=None, name="made-up.xlsx"):
    readme = [["A made-up file for the tests"], [], ["Type"], ["column notes", "AISC_Manual_Label"]]
    sheet = [HEADER if header is None else header] + (ROWS if rows is None else rows) + [[], [None, None]]
    path = write_xlsx(tmp_path / name, [("Readme", readme), ("Database", sheet)])
    monkeypatch.setenv(shapes.ENV_DB, str(path))
    return path


# ------------------------------------------------------------------------------- never committed
@pytest.mark.parametrize("name", [
    "data/user/aisc-shapes-database-v16.0.xlsx", "data/user/aisc-shapes-database-v16.0.csv",
    "data/user/anything-else.xlsx", "aisc-shapes-database-v16.0.xlsx", "docs/aisc-shapes-database-v16.0.csv",
    "SHAPE160.xlsx", "tests/fixtures/shape160.xlsx", "verification/AISC Shapes Database v16.0.xlsx"])
def test_git_ignores_the_database_wherever_it_is_put(name):
    import subprocess
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    try:
        p = subprocess.run(["git", "check-ignore", "-q", name], cwd=root, capture_output=True)
    except FileNotFoundError:
        pytest.skip("git is not installed")
    if p.returncode == 128:
        pytest.skip("not a git checkout")
    assert p.returncode == 0, f"{name} is not ignored by .gitignore"


# ------------------------------------------------------------------------------- layout
def test_the_database_sheet_is_found_by_its_header_row_and_both_blocks_are_read(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch)
    db = shapes.database()
    assert db.has_si_block and len(db.records) == len(ROWS)          # the empty rows at the end are not shapes
    rec = shapes.lookup_raw("WX10X1")
    assert (rec.type, rec.label, rec.edi, rec.metric_label, rec.row) == ("W", "WX10X1", "WX10X1", "WX250X1.5", 2)
    assert rec.us["Ix"] == 170.0 and rec.si["Ix"] == -1.0           # same header name, two different columns
    assert rec.us["Ht"] is None and rec.us["OD"] is None             # the dash: not applicable
    assert shapes.lookup_raw("HSSX6X4X1/4").us["b"] == 3.25         # a number stored as text


def test_the_two_header_blocks_are_split_explicitly():
    us, si = shapes._split_blocks(HEADER, "x")
    assert us["Type"] == 0 and "Type" not in si and "T_F" not in si
    assert us["Ix"] == US.index("Ix") and si["Ix"] == len(US) + SI.index("Ix")
    assert si["AISC_Manual_Label"] == len(US) + 1 and us["AISC_Manual_Label"] == 2
    one_block, none = shapes._split_blocks(US, "x")                  # an export of the first block only
    assert one_block == us and none == {}
    with pytest.raises(shapes.ShapesDatabaseError, match="occurs twice in the US customary block"):
        shapes._split_blocks(US + ["Ix"], "x")
    with pytest.raises(shapes.ShapesDatabaseError, match="occurs twice in the SI block"):
        shapes._split_blocks(HEADER + ["Ix"], "x")
    with pytest.raises(shapes.ShapesDatabaseError, match="columns the first block lacks"):
        shapes._split_blocks(HEADER + ["extra"], "x")
    with pytest.raises(shapes.ShapesDatabaseError, match="occurs 3 times"):
        shapes._split_blocks(HEADER + ["AISC_Manual_Label"], "x")


def test_numbers_come_from_the_us_customary_block_only_and_are_converted_exactly(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch)
    p = shapes.lookup("WX10X1", "mm")
    assert p.family == "I" and p.designation == "WX10X1" and "US customary block" in p.provenance
    eq = lambda x: pytest.approx(x, rel=4e-16, abs=0)           # noqa: E731  (the last bit of a float)
    assert p.A == eq(10.0 * IN**2) and p.Iz == eq(170.0 * IN**4) and p.Iy == eq(43.0 * IN**4)   # x-x -> local z
    assert p.Sz == eq(34.0 * IN**3) and p.Zz == eq(38.0 * IN**3) and p.Sy == eq(10.75 * IN**3)
    assert p.Zy == eq(16.0 * IN**3) and p.J == eq(0.6 * IN**4) and p.Cw == eq(1000.0 * IN**6)
    assert p.dims == {"d": 254.0, "bf": 203.2, "tf": 12.7, "tw": eq(0.3 * IN), "k": eq(0.9 * IN)}
    assert p.A == float(Fraction(10) * Fraction(254, 10) ** 2)      # exactly: listed number x exact inch^2
    assert p.Cw == float(Fraction(1000) * Fraction(254, 10) ** 6)
    t = p.tabulated
    assert t["rts"] == eq(2.75 * IN) and t["ho"] == eq(9.25 * IN) and t["rx"] == eq(4.5 * IN)
    assert t["ry"] == eq(2.5 * IN) and t["bf/2tf"] == 7.5 and t["h/tw"] == 30.0     # ratios are not converted
    assert t["k1"] == eq(0.75 * IN) and t["T"] == eq(8.25 * IN) and t["W [lb/ft]"] == 40.0
    assert all(v > 0 for v in t.values())                           # nothing from the SI block (-1 there)
    native = shapes.lookup("WX10X1", "in")
    assert native.A == 10.0 and native.tabulated["rts"] == 2.75 and native.Cw == 1000.0
    assert shapes.lookup("WX10X1", "ft").Iz == pytest.approx(170.0 / 12**4, rel=1e-15)


def test_shear_areas_are_not_in_the_database_and_are_labelled(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch)
    w = shapes.lookup("WX10X1", "in")
    assert w.Asy == 10.0 * 0.3 and w.Asz == pytest.approx(5 / 6 * 2 * 8.0 * 0.5)
    assert any("shear areas are NOT in the database" in a for a in w.approximations)
    hss = shapes.lookup("HSSX6X4X1/4", "in")
    assert (hss.family, hss.dims) == ("box", {"H": 6.0, "B": 4.0, "t": 0.2})          # t = tdes, not tnom
    assert hss.Asy == pytest.approx(2 * 6.0 * 0.2) and hss.Asz == pytest.approx(2 * 4.0 * 0.2)
    assert hss.tabulated["h"] == 5.25 and hss.tabulated["h/tdes"] == 26.0 and hss.tabulated["tnom"] == 0.25
    rnd = shapes.lookup("HSSX5.000X0.250", "in")
    assert (rnd.family, rnd.dims, rnd.Asy) == ("pipe", {"D": 5.0, "t": 0.2}, 1.5) and rnd.tabulated["D/t"] == 24.0
    for p in (hss, rnd):
        assert any("shear areas are NOT in the database" in a for a in p.approximations)


# ------------------------------------------------------------------------------- names
@pytest.mark.parametrize("name", ["WX10X1", "wx10x1", "Wx10x1", " W X10 X1 ", "WX250X1.5", "wx250x1.5"])
def test_lookup_ignores_case_and_spaces_and_accepts_the_metric_label(tmp_path, monkeypatch, name):
    make_db(tmp_path, monkeypatch)
    assert shapes.lookup_raw(name).label == "WX10X1"


def test_lookup_by_either_us_label_column(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch)
    assert shapes.lookup_raw("HSSX6X4X.250").label == "HSSX6X4X1/4"        # EDI_Std_Nomenclature
    assert shapes.lookup_raw("hssx6x4x1/4").edi == "HSSX6X4X.250"          # AISC_Manual_Label
    assert shapes.lookup_raw("pipex20sch40").label == "PipeX20STD"


def test_a_metric_label_that_is_also_a_us_label_means_the_us_shape(tmp_path, monkeypatch):
    """In the made-up file (as in the real one) the metric label of a small pipe is the US customary
    label of a large one.  The name then always means the US customary shape; the small pipe is
    reached by its own US labels, and the reader records the shadowed name."""
    make_db(tmp_path, monkeypatch)
    assert shapes.lookup_raw("PipeX20STD").us["OD"] == 20.0
    assert shapes.lookup_raw("PipeX3/4STD").us["OD"] == 1.0
    assert shapes.database().shadowed_metric_names == ("PIPEX20STD",)
    assert shapes.lookup_raw("PipeX500STD").us["OD"] == 20.0                # an unshadowed metric label


def test_unknown_shape_is_refused_with_a_hint(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch)
    with pytest.raises(shapes.ShapesDatabaseError) as e:
        shapes.lookup("W99X999", "in")
    assert "not in the shapes database" in str(e.value) and "AISC_Manual_Label" in e.value.hint


def test_two_rows_with_the_same_us_name_are_refused(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch, rows=ROWS + [_row("W", "WX10X1", "WX10X1B", "M1", A=1.0)])
    with pytest.raises(shapes.ShapesDatabaseError, match="is also the name of the shape in row 2"):
        shapes.database()


# ------------------------------------------------------------------------------- shape types
def test_shapes_outside_the_design_scope(tmp_path, monkeypatch):
    """Channels and tees: analysis properties only, labelled, no shear areas; the design view says
    "outside the implemented scope".  Single and double angles are refused with the reason."""
    make_db(tmp_path, monkeypatch)
    c = shapes.lookup("CX10X30", "in")
    assert (c.family, c.A, c.Iz, c.Iy, c.J, c.Asy, c.Asz, c.dims) == ("C", 9.0, 100.0, 4.0, 1.2, None, None, {})
    assert any("shear centre" in a for a in c.approximations)
    with pytest.raises(shapes.ShapesDatabaseError) as e:
        shapes.lookup("LX4X4X1/2", "in")
    assert "principal axes" in str(e.value) and "type: properties" in e.value.hint
    with pytest.raises(shapes.ShapesDatabaseError, match="no torsion constant J for double angles"):
        shapes.lookup("2LX4X4X1/2", "in")
    assert shapes.lookup_raw("LX4X4X1/2").type == "L"                       # the row itself is readable


MODEL = {
    "formatVersion": "1.0.0", "units": {"force": "kip", "length": "in"}, "conventions": {"verticalAxis": "Z"},
    "nodes": {"a": {"x": 0, "y": 0, "z": 0}, "b": {"x": 120, "y": 0, "z": 0}},
    "supports": {"a": {"type": "fixed"}},
    "materials": {"s": {"E": 29000, "G": 11200, "Fy": 50, "Fu": 65}},
    "sections": {"sec": {"type": "standard", "shape": "wx10x1"}},
    "members": {"m": {"i": "a", "j": "b", "section": "sec", "material": "s"}},
    "loadCases": {"P": {"loads": [{"type": "nodal", "node": "b", "Fz": -2.0}]}},
    "combinations": {"U": {"factors": {"P": 1.0}}},
    "design": {"members": {"m": {"members": ["m"], "Cb": 1.0}}},
}


def _model(tmp_path, shape="wx10x1", **section):
    doc = json.loads(json.dumps(MODEL))
    doc["sections"]["sec"] = {"type": "standard", "shape": shape, **section}
    path = tmp_path / "model.json"
    path.write_text(json.dumps(doc))
    return path


def test_a_refused_shape_type_is_a_validation_error_of_the_model(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch)
    with pytest.raises(ModelInvalid) as e:
        build_model(_model(tmp_path, "LX4X4X1/2"))
    (p,) = e.value.errors
    assert p.code == "section.shapes-db" and "principal axes" in p.message and "properties" in p.hint


# ------------------------------------------------------------------------------- design
def test_the_design_view_uses_the_listed_values_and_says_where_they_come_from(tmp_path, monkeypatch):
    """THE design decision: a section given by shape name carries the values LISTED in the database to
    the checks (rts, ho, bf/2tf, h/tw, rx, ry, J, Cw, Zx, Sx, ...) -- not values recomputed from the
    dimensions -- and every one of them is reported with the database as its source."""
    make_db(tmp_path, monkeypatch)
    m = build_model(_model(tmp_path))
    s = DesignSection.from_model(m.sections["sec"])
    src = s.source("A")
    assert src == "section:sec = WX10X1; tabulated: AISC Shapes Database v16.0 (user-supplied file), US customary block"
    assert (s.shape, s.fabrication) == ("I", "rolled")
    assert s.dims["rts"] == pytest.approx(2.75 * IN) and s.dims["ho"] == pytest.approx(9.25 * IN)
    assert s.dims["rts"] != pytest.approx(((43.0 * 1000.0) ** 0.5 / 34.0) ** 0.5 * IN, rel=1e-3)   # not Eq. F2-7
    assert s.rx == pytest.approx(4.5 * IN) and s.ry == pytest.approx(2.5 * IN)       # not sqrt(I/A)
    flange, web = s.elements["flange"], s.elements["web"]
    assert (flange.ratio, flange.source, flange.definition) == (7.5, src, "bf/(2 tf) as given")
    assert (web.ratio, web.source) == (30.0, src)
    assert web.width == pytest.approx(30.0 * 0.3 * IN)              # h = (listed h/tw) tw, not d - 2 kdes
    assert s.J == pytest.approx(0.6 * IN**4) and s.Cw == pytest.approx(1000 * IN**6)
    assert s.Zx == pytest.approx(38 * IN**3) and s.Sx == pytest.approx(34 * IN**3)
    for name in ("Ix", "Iy", "J", "Cw", "Zx", "Sx", "Zy", "Sy", "rts", "ho", "d", "tw"):
        assert s.source(name) == src, name

    m = build_model(_model(tmp_path, "HSSX6X4X1/4"))
    s = DesignSection.from_model(m.sections["sec"])
    assert s.shape == "rectHSS" and s.dims["t"] == pytest.approx(0.2 * IN)           # design thickness
    wy, wz = s.elements["wall_y"], s.elements["wall_z"]
    assert (wy.ratio, wz.ratio) == (26.0, 16.0) and wy.source == wz.source == s.source("A")
    assert wy.width == pytest.approx(5.25 * IN) and wz.width == pytest.approx(3.25 * IN)   # listed flats
    assert s.rx == pytest.approx(2.3 * IN) and any("tdes" in n for n in s.notes)

    m = build_model(_model(tmp_path, "PipeX20STD"))
    s = DesignSection.from_model(m.sections["sec"])
    wall = s.elements["wall"]
    assert s.shape == "roundHSS" and (wall.ratio, wall.definition) == (57.0, "D/t as given")
    assert "AISC Shapes Database v16.0" in wall.source and s.rx == pytest.approx(6.9 * IN)

    m = build_model(_model(tmp_path, "CX10X30"))
    s = DesignSection.from_model(m.sections["sec"])
    assert s.shape is None and "database shape type 'C'" in s.reason and "outside the implemented scope" in s.reason
    assert s.A == pytest.approx(9.0 * IN**2)                          # tension yielding still needs the area


def test_an_override_replaces_a_listed_value_and_drops_what_depended_on_it(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch)
    m = build_model(_model(tmp_path, overrides={"Cw": 900.0, "J": 0.7}))
    s = DesignSection.from_model(m.sections["sec"])
    assert s.Cw == pytest.approx(900 * IN**6) and s.source("Cw") == "section:sec: overrides of the input file"
    assert s.source("J").endswith("overrides of the input file") and "Database" in s.source("Sx")
    assert "rts" not in s.dims and s.dims["ho"] == pytest.approx(9.25 * IN)          # rts depends on Cw
    assert any("listed rts" in n and "overrides Cw" in n for n in s.notes)
    assert s.ry == pytest.approx(2.5 * IN)                           # ry does not depend on Cw: still listed


def test_design_output_names_the_database_and_reports_the_shear_areas_as_not_listed(tmp_path, monkeypatch, capsys):
    make_db(tmp_path, monkeypatch)
    out, res = tmp_path / "d.json", tmp_path / "r.json"
    code = main(["design", str(_model(tmp_path)), "-o", str(out), "--results", str(res)])
    capsys.readouterr()
    assert code in (0, 4)
    doc = json.loads(out.read_text())
    ltb = [c for c in doc["members"]["m"]["checks"] if "lateral-torsional" in c["name"]]
    assert ltb, [c["name"] for c in doc["members"]["m"]["checks"]]
    inputs = ltb[0]["inputs"]
    for name in ("rts", "ho", "J", "Sx", "ry", "lambda flange", "lambda web"):
        assert "tabulated: AISC Shapes Database v16.0 (user-supplied file)" in inputs[name]["source"], name
    assert inputs["rts"]["value"] == pytest.approx(2.75) and "F2-7" not in ltb[0]["clause"]
    used = {d["path"]: d for d in json.loads(res.read_text())["defaultsUsed"]}
    asy = used["/sections/sec/overrides/Asy"]
    assert asy["value"] == pytest.approx(3.0) and "not in the shapes database" in asy["reason"]


# ------------------------------------------------------------------------------- refusals
def test_without_the_database_a_named_shape_is_refused_and_the_hint_says_where_to_put_it(tmp_path, capsys):
    code = main(["validate", str(_model(tmp_path))])
    text = capsys.readouterr()
    assert code == 1
    assert "section.shapes-db" in text.out + text.err
    for needle in ("data/user/aisc-shapes-database-v16.0.xlsx", "BENCHFEA_SHAPES_DB", "not redistributable",
                   "type: properties"):
        assert needle in text.out + text.err, needle
    assert main(["run", str(_model(tmp_path)), "-o", str(tmp_path / "r.json")]) == 1
    assert not (tmp_path / "r.json").exists()


def test_unreadable_files_are_refused_with_the_reason(tmp_path, monkeypatch):
    bad = tmp_path / "bad.xlsx"
    bad.write_text("this is not a zip archive")
    monkeypatch.setenv(shapes.ENV_DB, str(bad))
    with pytest.raises(shapes.ShapesDatabaseError, match="cannot be read"):
        shapes.lookup("X", "in")
    other = tmp_path / "db.ods"
    other.write_text("x")
    monkeypatch.setenv(shapes.ENV_DB, str(other))
    with pytest.raises(shapes.ShapesDatabaseError, match="unsupported shapes database file type"):
        shapes.lookup("X", "in")
    path = write_xlsx(tmp_path / "noheader.xlsx", [("Readme", [["notes"]]), ("Data", [["name", "area"], ["X", 1.0]])])
    monkeypatch.setenv(shapes.ENV_DB, str(path))
    with pytest.raises(shapes.ShapesDatabaseError, match="no header row found"):
        shapes.lookup("X", "in")


def test_text_in_a_numeric_cell_is_an_error_that_names_the_cell(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch, rows=[_row("W", "WQ", "WQ", "WQM", A="about ten")])
    with pytest.raises(shapes.ShapesDatabaseError, match=r"row 2, column 'A': 'about ten'"):
        shapes.database()


def test_a_row_without_a_needed_value_is_refused_not_guessed(tmp_path, monkeypatch):
    make_db(tmp_path, monkeypatch, rows=[_row("W", "WQ", "WQ", "WQM", A=10.0, d=10.0, bf=8.0, tw=0.3, tf=0.5,
                                              Ix=170.0, Iy=43.0, J=0.6)])
    with pytest.raises(shapes.ShapesDatabaseError, match=r"lists no value for \['Cw'\]"):
        shapes.lookup("WQ", "in")


def test_csv_export_of_the_database_sheet(tmp_path, monkeypatch):
    """A .csv export of the database sheet (header row kept, both blocks) reads like the .xlsx."""
    import csv
    path = tmp_path / "export.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([HEADER] + ROWS + [[]])
    monkeypatch.setenv(shapes.ENV_DB, str(path))
    xlsx_free = shapes.lookup("WX250X1.5", "mm")
    make_db(tmp_path, monkeypatch)
    assert xlsx_free == shapes.lookup("WX250X1.5", "mm")


def test_the_reader_agrees_with_openpyxl_on_the_made_up_file(tmp_path, monkeypatch):
    openpyxl = pytest.importorskip("openpyxl")
    path = make_db(tmp_path, monkeypatch)
    header, rows, header_row = shapes.read_sheet(path)
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["Database"]
    theirs = [list(r) for r in ws.iter_rows(values_only=True)]
    assert header_row == 1 and header == theirs[0]
    for mine, ref in zip(rows, theirs[1:]):
        mine = mine + [None] * (len(ref) - len(mine))
        assert mine == ref
