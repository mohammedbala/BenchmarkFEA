"""Reader for a USER-SUPPLIED AISC Shapes Database v16.0, used only for
sections given by standard shape name (``type: standard``).

The database is published by AISC.  It is not in this repository and none of
its values are: the file is read at run time from

* ``$BENCHFEA_SHAPES_DB`` = path of the ``.xlsx`` file (or of a ``.csv`` export
  of its database sheet), or
* ``data/user/aisc-shapes-database-v16.0.xlsx`` (or ``.csv``) under the current
  working directory or the repository root.

Layout of the file, as read from the file itself and from its "Readme" sheet
(docs/SHAPES_DATABASE.md records the reading; docs/REFERENCES.md, R13):

* two worksheets; the database sheet is found by its header row, not by its
  name or position: the first row that holds both ``Type`` and
  ``AISC_Manual_Label``;
* the header row holds the same column names TWICE: first a block in US
  customary units, then, after it, a block in SI units that starts at the
  second ``EDI_Std_Nomenclature``.  ``Type`` and ``T_F`` exist once.  The two
  blocks are split explicitly (``_split_blocks``) and a header that occurs
  twice inside one block is refused;
* a cell that does not apply to a shape holds a dash (an en dash in the
  file); a few numeric cells are stored as text; trailing rows are empty.

ONE block is the source of every number: the US customary block.  Reasons:
the shape designations of the AISC documents opened for this project are the
US ones, the AISC Design Examples print US customary values (so a printed
example value can be compared with what the engine reads without a second
rounding), and the SI block lists separately rounded values of the same
shapes.  The SI block is read for the metric shape labels and by
``tests/test_shapes_database.py``, which cross-checks the two blocks within
the rounding of the listed values; no engine number comes from it.

Units of the US customary block according to the Readme sheet (``UNITS``):
lengths in., areas in.^2, section moduli in.^3, moments of inertia and J
in.^4, Cw in.^6, nominal weight lb/ft, ratios dimensionless.  SI block: mm,
mm^2, 10^3 mm^3, 10^6 mm^4 (J: 10^3 mm^4), 10^9 mm^6, kg/m.  Conversion to
the engine's length unit uses the exact inch of ``benchfea.units``.

The file is opened with the standard library only (``zipfile`` and
``xml.etree``): an .xlsx file is a zip archive of XML parts, and this one has
plain cells (numbers, shared strings, no formula needed).  That keeps the
reader free of an optional dependency; ``tests/test_shapes_database.py``
compares every cell with ``openpyxl`` when that package is installed.
"""
from __future__ import annotations

import csv
import math
import os
import re
import zipfile
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree

from .sections import SectionProps
from .units import LENGTH_UNITS

ENV_DB = "BENCHFEA_SHAPES_DB"
DEFAULT_NAMES = ("aisc-shapes-database-v16.0.xlsx", "aisc-shapes-database-v16.0.csv")
DATABASE = "AISC Shapes Database v16.0"
#: provenance text carried into the design output for every tabulated value
PROVENANCE = f"tabulated: {DATABASE} (user-supplied file), US customary block"

TYPE, LABEL, EDI, NOTE = "Type", "AISC_Manual_Label", "EDI_Std_Nomenclature", "T_F"
TEXT_COLUMNS = (TYPE, LABEL, EDI, NOTE)

#: Column -> (power of the length unit, multiplier of the SI block), from the Readme sheet.
#: Power 0 = dimensionless ratio.  "W" (nominal weight, lb/ft; SI kg/m) is handled apart.
UNITS: dict[str, tuple[int, float]] = {
    "A": (2, 1.0),
    "d": (1, 1.0), "bf": (1, 1.0), "tw": (1, 1.0), "tf": (1, 1.0), "kdes": (1, 1.0), "k1": (1, 1.0),
    "T": (1, 1.0), "ho": (1, 1.0), "rts": (1, 1.0), "rx": (1, 1.0), "ry": (1, 1.0),
    "Ht": (1, 1.0), "B": (1, 1.0), "h": (1, 1.0), "b": (1, 1.0), "OD": (1, 1.0), "ID": (1, 1.0),
    "tnom": (1, 1.0), "tdes": (1, 1.0),
    "bf/2tf": (0, 1.0), "h/tw": (0, 1.0), "b/tdes": (0, 1.0), "h/tdes": (0, 1.0), "D/t": (0, 1.0),
    "Zx": (3, 1e3), "Sx": (3, 1e3), "Zy": (3, 1e3), "Sy": (3, 1e3),
    "Ix": (4, 1e6), "Iy": (4, 1e6), "J": (4, 1e3),
    "Cw": (6, 1e9),
    "C": (3, 1e3),                          # HSS torsional constant (AISC 360-22 H3.1)
}
WEIGHT = "W"                               # lb/ft (US block), kg/m (SI block)
NUMERIC_COLUMNS = (WEIGHT, *UNITS)

I_TYPES = ("W", "M", "S", "HP")            # doubly symmetric I-shapes: inside the design scope
HOLLOW_TYPES = ("HSS", "PIPE")             # inside the design scope
#: analysis properties only; the design checks report "outside the implemented scope"
ANALYSIS_ONLY_TYPES = ("C", "MC", "WT", "MT", "ST")
#: refused: the listed properties cannot be used by the engine as they stand (reason per type)
REFUSED_TYPES = {
    "L": "a single angle is listed with moments of inertia about its geometric axes, which are not its "
         "principal axes; the engine's member takes its local y and z as principal axes, so these values "
         "would give a wrong bending stiffness",
    "2L": "the database lists no torsion constant J for double angles, and the engine does not model the "
          "connection between the two angles",
}
DASHES = ("–", "-", "—", "−")   # the file uses the en dash

HINT = (f"Shape-name lookup needs your own copy of the {DATABASE} (published by AISC; not redistributable "
        f"with this project, so not shipped). Put the .xlsx file at data/user/{DEFAULT_NAMES[0]} or set "
        f"{ENV_DB} to its path; or define the section by `type: properties` or by parametric dimensions "
        "(I, box, pipe, rectangle).")


class ShapesDatabaseError(Exception):
    """Database absent, unreadable, or shape not found / not usable. ``hint`` says what to do."""

    def __init__(self, message: str, hint: str = HINT):
        super().__init__(message)
        self.hint = hint


@dataclass(frozen=True)
class ShapeRecord:
    """One row of the database: text fields and the numeric columns of both blocks, as listed
    (database units; ``None`` = dash, empty or column absent)."""
    type: str
    label: str                        # AISC_Manual_Label, US customary block
    edi: str | None                   # EDI_Std_Nomenclature, US customary block
    metric_label: str | None          # AISC_Manual_Label of the SI block
    metric_edi: str | None
    us: dict
    si: dict
    row: int                          # 1-based row in the sheet (for messages)


@dataclass(frozen=True)
class Database:
    path: Path
    records: tuple
    index: dict                       # normalised name -> position in ``records``
    #: normalised metric names that are ALSO a US customary name of a different row; such a name
    #: always means the US customary shape
    shadowed_metric_names: tuple
    has_si_block: bool


# ----------------------------------------------------------------------------------------- finding
def find_database() -> Path | None:
    env = os.environ.get(ENV_DB)
    if env:
        return Path(env)
    roots = [Path.cwd(), Path(__file__).resolve().parents[2]]
    for root in roots:
        for name in DEFAULT_NAMES:
            p = root / "data" / "user" / name
            if p.is_file():
                return p
    return None


def normalise(name: str) -> str:
    """Key of a shape name: upper case, all white space removed ("w14x48" = "W14X48" = "W 14 x 48")."""
    return re.sub(r"\s+", "", str(name)).upper()


# ----------------------------------------------------------------------------------- reading files
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
_MAX_PART_BYTES = 400 * 1024 * 1024       # refuse an archive member that unpacks to more than this


def _column_index(ref: str) -> int:
    """0-based column of a cell reference such as ``CH17``."""
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + (ord(ch.upper()) - 64)
    return n - 1


def _xlsx_part(z: zipfile.ZipFile, name: str):
    try:
        info = z.getinfo(name)
    except KeyError:
        raise ShapesDatabaseError(f"{z.filename}: not a spreadsheet this reader understands (no part {name})",
                                  "Use the .xlsx file as supplied by AISC, or a .csv export of its database "
                                  "sheet.") from None
    if info.file_size > _MAX_PART_BYTES:
        raise ShapesDatabaseError(f"{z.filename}: part {name} is implausibly large ({info.file_size} bytes)")
    return z.open(info)


def _xlsx_shared_strings(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out = []
    with _xlsx_part(z, "xl/sharedStrings.xml") as f:
        for _, el in ElementTree.iterparse(f):
            if el.tag == _NS + "si":
                # plain text <t>, or rich text runs <r><t>; phonetic runs <rPh> are not part of the value
                out.append("".join(t.text or "" for t in el.iter(_NS + "t")
                                   if not _inside(el, t, _NS + "rPh")))
                el.clear()
    return out


def _inside(root, node, tag) -> bool:
    return any(node in list(p.iter()) for p in root.iter(tag))


def _xlsx_sheets(z: zipfile.ZipFile) -> list[tuple[str, str]]:
    """[(sheet name, archive part)] in workbook order."""
    with _xlsx_part(z, "xl/workbook.xml") as f:
        wb = ElementTree.parse(f).getroot()
    with _xlsx_part(z, "xl/_rels/workbook.xml.rels") as f:
        rels = {r.get("Id"): r.get("Target") for r in ElementTree.parse(f).getroot().iter(_PKG_REL)}
    out = []
    for s in wb.iter(_NS + "sheet"):
        target = rels.get(s.get(_REL), "")
        part = target.lstrip("/") if target.startswith("/") else "xl/" + target
        out.append((s.get("name", ""), part))
    return out


def _xlsx_rows(z: zipfile.ZipFile, part: str, strings: list[str]):
    """Rows of one worksheet as lists (cells placed by their reference; gaps are ``None``).
    Numbers are returned as float, text as str."""
    with _xlsx_part(z, part) as f:
        for _, el in ElementTree.iterparse(f):
            if el.tag != _NS + "row":
                continue
            row: list = []
            for k, c in enumerate(el.iter(_NS + "c")):
                ref, kind = c.get("r"), c.get("t", "n")
                col = _column_index(ref) if ref else k
                v = c.find(_NS + "v")
                if kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(_NS + "t"))
                elif v is None or v.text is None:
                    value = None
                elif kind == "s":
                    value = strings[int(v.text)]
                elif kind in ("str", "e"):
                    value = v.text
                elif kind == "b":
                    value = v.text == "1"
                else:
                    value = float(v.text)
                if col >= len(row):
                    row.extend([None] * (col + 1 - len(row)))
                row[col] = value
            yield row
            el.clear()


def _is_header(row) -> bool:
    cells = {str(c).strip() for c in row if c is not None}
    return TYPE in cells and LABEL in cells


def read_sheet(path: Path) -> tuple[list[str], list[list], int]:
    """(header, data rows, 1-based sheet row of the header) of the database sheet of ``path``.

    The database sheet is the first sheet with a header row (a row holding ``Type`` and
    ``AISC_Manual_Label``) among its first 50 rows; rows above the header are ignored."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            with path.open(newline="", encoding="utf-8-sig") as f:
                candidates = [("csv", list(csv.reader(f)))]
        elif suffix in (".xlsx", ".xlsm"):
            with zipfile.ZipFile(path) as z:
                strings = _xlsx_shared_strings(z)
                candidates = []
                for name, part in _xlsx_sheets(z):
                    rows, found = [], False
                    for k, row in enumerate(_xlsx_rows(z, part, strings)):
                        rows.append(row)
                        found = found or _is_header(row)
                        if k >= 50 and not found:
                            break
                    if found:
                        candidates.append((name, rows))
                        break
        else:
            raise ShapesDatabaseError(
                f"unsupported shapes database file type: {path.suffix!r} ({path})",
                "Use the .xlsx file as supplied by AISC, or a .csv export of its database sheet.")
    except (zipfile.BadZipFile, ElementTree.ParseError, UnicodeDecodeError, ValueError, IndexError) as e:
        raise ShapesDatabaseError(f"shapes database {path} cannot be read: {e}",
                                  "Use the .xlsx file as supplied by AISC, unchanged, or a .csv export "
                                  "(UTF-8) of its database sheet.") from None
    for _, rows in candidates:
        for k, row in enumerate(rows[:51]):
            if _is_header(row):
                header = ["" if c is None else str(c).strip() for c in row]
                return header, rows[k + 1:], k + 1
    raise ShapesDatabaseError(
        f"shapes database {path}: no header row found (a row holding the column names {TYPE!r} and "
        f"{LABEL!r})",
        f"The file must be the {DATABASE} as supplied by AISC, or a .csv export of its database sheet "
        "with the header row kept.")


def _split_blocks(header: list[str], path: Path) -> tuple[dict[str, int], dict[str, int]]:
    """Column positions of the US customary block and of the SI block.

    The SI block starts at the SECOND occurrence of ``EDI_Std_Nomenclature`` or
    ``AISC_Manual_Label`` (whichever comes first) and runs to the end.  Within one block a
    name must be unique; an SI block must not hold a name the US block lacks."""
    start = len(header)
    for name in (EDI, LABEL):
        positions = [k for k, h in enumerate(header) if h == name]
        if len(positions) > 2:
            raise ShapesDatabaseError(f"shapes database {path}: header {name!r} occurs {len(positions)} times")
        if len(positions) == 2:
            start = min(start, positions[1])
    blocks: list[dict[str, int]] = [{}, {}]
    for k, h in enumerate(header):
        if not h:
            continue
        block = blocks[1 if k >= start else 0]
        if h in block:
            raise ShapesDatabaseError(
                f"shapes database {path}: header {h!r} occurs twice in the "
                f"{'SI' if k >= start else 'US customary'} block (columns {block[h] + 1} and {k + 1})",
                "The reader expects the layout of the file as supplied by AISC: one block of columns in "
                "US customary units followed by one block of the same names in SI units.")
        block[h] = k
    us, si = blocks
    extra = [h for h in si if h not in us]
    if extra:
        raise ShapesDatabaseError(f"shapes database {path}: the second (SI) block has columns the first "
                                  f"block lacks: {extra}")
    return us, si


def _number(value, path: Path, row: int, column: str):
    """A numeric cell: float; ``None`` for a dash or an empty cell.  Numbers stored as text are
    accepted; any other text is an error (the cell is named)."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ShapesDatabaseError(f"shapes database {path}: row {row}, column {column!r}: unexpected value "
                                  f"{value!r}")
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text == "" or text in DASHES:
        return None
    try:
        number = float(text)
    except ValueError:
        raise ShapesDatabaseError(f"shapes database {path}: row {row}, column {column!r}: {text!r} is "
                                  "neither a number nor the dash used for 'not applicable'") from None
    if not math.isfinite(number):
        raise ShapesDatabaseError(f"shapes database {path}: row {row}, column {column!r}: {text!r}")
    return number


def _text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return None if text == "" or text in DASHES else text


@lru_cache(maxsize=2)
def _load(path_str: str, mtime: float, size: int) -> Database:
    path = Path(path_str)
    header, rows, header_row = read_sheet(path)
    us_cols, si_cols = _split_blocks(header, path)
    missing = [n for n in (TYPE, LABEL, "A") if n not in us_cols]
    if missing:
        raise ShapesDatabaseError(f"shapes database {path}: the header row lacks the column(s) {missing}")
    records: list[ShapeRecord] = []
    for k, row in enumerate(rows):
        n = header_row + 1 + k

        def cell(col):
            return row[col] if col is not None and col < len(row) else None

        label, typ = _text(cell(us_cols[LABEL])), _text(cell(us_cols[TYPE]))
        if label is None and typ is None:
            continue                                               # empty row (the file ends with some)
        if label is None or typ is None:
            raise ShapesDatabaseError(f"shapes database {path}: row {n} has no {LABEL if label is None else TYPE}")
        us = {c: _number(cell(us_cols.get(c)), path, n, c) for c in NUMERIC_COLUMNS}
        si = {c: _number(cell(si_cols.get(c)), path, n, c + " (SI block)") for c in NUMERIC_COLUMNS} \
            if si_cols else {}
        records.append(ShapeRecord(typ.upper(), label, _text(cell(us_cols.get(EDI))),
                                   _text(cell(si_cols.get(LABEL))), _text(cell(si_cols.get(EDI))), us, si, n))
    if not records:
        raise ShapesDatabaseError(f"shapes database {path} has a header row but no shape rows")
    index: dict[str, int] = {}
    for pos, rec in enumerate(records):                            # US customary names first
        for name in (rec.label, rec.edi):
            if name is None:
                continue
            key = normalise(name)
            if index.setdefault(key, pos) != pos:
                raise ShapesDatabaseError(
                    f"shapes database {path}: the name {name!r} (row {rec.row}) is also the name of the "
                    f"shape in row {records[index[key]].row}")
    shadowed = []
    metric: dict[str, int] = {}
    for pos, rec in enumerate(records):                            # then the metric names
        for name in (rec.metric_label, rec.metric_edi):
            if name is None:
                continue
            key = normalise(name)
            if key in index:
                if index[key] != pos:
                    shadowed.append(key)                           # a US customary name wins
                continue
            if metric.setdefault(key, pos) != pos:
                raise ShapesDatabaseError(
                    f"shapes database {path}: the metric name {name!r} (row {rec.row}) is also the metric "
                    f"name of the shape in row {records[metric[key]].row}")
    index.update(metric)
    return Database(path, tuple(records), index, tuple(sorted(set(shadowed))), bool(si_cols))


def database() -> Database:
    """The user's database, loaded once per file state. Raises ShapesDatabaseError."""
    path = find_database()
    if path is None:
        raise ShapesDatabaseError("no AISC shapes database found")
    if not path.is_file():
        raise ShapesDatabaseError(f"shapes database file {path} does not exist")
    st = path.stat()
    return _load(str(path), st.st_mtime, st.st_size)


def lookup_raw(name: str) -> ShapeRecord:
    """The database row of a shape, by ``AISC_Manual_Label`` or ``EDI_Std_Nomenclature`` of the
    US customary block or, where it is not also a US customary name, by the label of the SI
    block.  Letter case and white space do not matter.  Raises ShapesDatabaseError."""
    try:
        db = database()
    except ShapesDatabaseError as e:
        raise ShapesDatabaseError(f"{e}, cannot look up shape {name!r}", e.hint) from None
    pos = db.index.get(normalise(name))
    if pos is None:
        raise ShapesDatabaseError(
            f"shape {name!r} is not in the shapes database {db.path}",
            "Use the designation of the database's label columns (AISC_Manual_Label or "
            "EDI_Std_Nomenclature), for example W14X90, HSS6X4X1/4, HSS6.000X0.250, Pipe6STD; letter case "
            "and spaces do not matter.")
    return db.records[pos]


def _length_factor(length_unit: str) -> Fraction:
    return Fraction(LENGTH_UNITS["in"]) / Fraction(LENGTH_UNITS[length_unit])


def convert(column: str, value: float | None, length_unit: str) -> float | None:
    """A value of the US customary block in ``length_unit`` (exact inch; ratios unchanged)."""
    if value is None:
        return None
    power = UNITS[column][0]
    # the listed number times the exact factor, rounded once to a float
    return value if power == 0 else float(Fraction(value) * _length_factor(length_unit) ** power)


def lookup(name: str, length_unit: str) -> SectionProps:
    """Section properties of a standard shape in ``length_unit``, from the US customary block.

    Engine axes: AISC x-x -> local z (``Iz, Sz, Zz``); AISC y-y -> local y.  Every listed
    quantity the design checks use is carried in ``SectionProps.tabulated`` (names as in the
    database; see docs/SHAPES_DATABASE.md).  The database has no shear areas: the simple
    definitions of ``benchfea.sections`` are used for the shapes in the design scope and are
    labelled as such; the other types get none (no shear deformation).
    """
    rec = lookup_raw(name)
    typ = rec.type
    if typ in REFUSED_TYPES:
        raise ShapesDatabaseError(
            f"shape {rec.label!r} (database type {typ}) cannot be used as a section: {REFUSED_TYPES[typ]}",
            "Define the section by `type: properties` with the properties about the member's principal axes.")
    if typ not in I_TYPES + HOLLOW_TYPES + ANALYSIS_ONLY_TYPES:
        raise ShapesDatabaseError(f"shape {rec.label!r}: unknown database type {typ!r}",
                                  "Define the section by `type: properties`.")

    def g(column):
        return convert(column, rec.us.get(column), length_unit)

    need = ["A", "Ix", "Iy", "J"]
    if typ in I_TYPES:
        need += ["d", "bf", "tf", "tw", "Cw"]
    missing = [c for c in need if rec.us.get(c) is None]
    if missing:
        raise ShapesDatabaseError(
            f"shape {rec.label!r} (row {rec.row}): the database lists no value for {missing}",
            "Check that the file is the database as supplied by AISC, or define the section by properties.")
    tab = {c: g(c) for c in UNITS if rec.us.get(c) is not None}
    if rec.us.get(WEIGHT) is not None:
        tab["W [lb/ft]"] = rec.us[WEIGHT]                          # nominal weight, as listed (information)
    approximations = [f"A, I, S, Z, J, Cw: {PROVENANCE}"]
    dims, asy, asz, family = {}, None, None, typ
    if typ in I_TYPES:
        d, bf, tf, tw = g("d"), g("bf"), g("tf"), g("tw")
        family, dims = "I", {"d": d, "bf": bf, "tf": tf, "tw": tw}
        if "kdes" in tab:                  # distance from the outer flange face to the web toe of the fillet
            dims["k"] = tab["kdes"]
        asy, asz = d * tw, (5.0 / 6.0) * 2.0 * bf * tf
        approximations.append("shear areas are NOT in the database: Asy = d tw; Asz = (5/6) 2 bf tf "
                              "(simple definitions of benchfea.sections, from the listed dimensions)")
    elif typ == "HSS" and None not in (g("Ht"), g("B"), g("tdes")):
        H, B, t = g("Ht"), g("B"), g("tdes")
        family, dims = "box", {"H": H, "B": B, "t": t}
        asy, asz = 2.0 * H * t, 2.0 * B * t
        approximations.append("shear areas are NOT in the database: Asy = 2 Ht tdes; Asz = 2 B tdes "
                              "(simple definitions of benchfea.sections, from the listed dimensions)")
    elif typ in HOLLOW_TYPES and None not in (g("OD"), g("tdes")):
        family, dims = "pipe", {"D": g("OD"), "t": g("tdes")}
        asy = asz = g("A") / 2.0
        approximations.append("shear areas are NOT in the database: Asy = Asz = A/2 (simple definition of "
                              "benchfea.sections, from the listed area)")
    elif typ in HOLLOW_TYPES:
        raise ShapesDatabaseError(
            f"shape {rec.label!r} (row {rec.row}): the database lists neither Ht, B, tdes nor OD, tdes",
            "Check that the file is the database as supplied by AISC, or define the section by properties.")
    else:
        approximations += [
            "no shear areas (not in the database): no shear deformation for this section",
            "the centroid is used as the member axis and as the shear centre: the offset of the shear "
            "centre of this singly symmetric shape is ignored",
            "warping constant not used by the analysis (uniform torsion with J only)"]
    return SectionProps(
        family, g("A"), g("Iy"), g("Ix"), g("J"), asy, asz, g("Cw") or 0.0,
        Sy=g("Sy"), Sz=g("Sx"), Zy=g("Zy"), Zz=g("Zx"), dims=dims,
        approximations=tuple(approximations), tabulated=tab, provenance=PROVENANCE,
        designation=rec.label)
