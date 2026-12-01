#!/usr/bin/env python3
"""Consistency of the user-supplied AISC Shapes Database v16.0 with the formulas the engine uses.

    python3 tools/build_shapes_evidence.py            # recompute (needs the database) and write the summary
    python3 tools/build_shapes_evidence.py --check    # exit 1 if the stored summary is out of date
    python3 tools/build_shapes_evidence.py --list     # also print the designations of the rows outside
                                                      # the rounding bound (to the terminal only)

What is compared, for EVERY row of the shape families inside the design scope (W, M, S, HP; rectangular
and round HSS; pipe): a listed value against the value a formula gives from OTHER listed values of the
same row -- for example the listed r_ts against AISC 360-22 Eq. F2-7 evaluated with the listed Iy, Cw
and Sx.  The comparisons are in ``CHECKS`` below.

The rounding bound is not a tolerance chosen here.  The file lists these columns with at most three
significant digits (``test_shapes_database.py`` checks that on every row), so a listed value v stands
for some number between v - u/2 and v + u/2, u = one unit of its third significant digit (a value
written with more digits -- some diameters and nominal thicknesses -- is taken as written).  The formula
is evaluated with interval arithmetic on those ranges; a row is "within rounding" when the range of the
formula and the range of the listed result overlap, and "outside" otherwise.  Rows outside are counted
and reported, never dropped.  For the comparisons with the engine's parametric section formulas (kind
"model") there is no such bound, because the idealised outline is not the rolled outline; only the
distribution of the differences is recorded.

What is written (``verification/shapes_database_evidence.json`` and the generated block of
``docs/SHAPES_DATABASE.md``): counts and relative differences.  NO value of the database is written.

Without the database ``--check`` cannot recompute; it then checks only that the generated block of the
document is the stored summary, says so, and exits 0.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchfea import sections, shapes  # noqa: E402

OUT = ROOT / "verification" / "shapes_database_evidence.json"
DOC = ROOT / "docs" / "SHAPES_DATABASE.md"
MARK = re.compile(r"(<!-- generated: shapes-evidence -->\n).*?(<!-- /generated: shapes-evidence -->)", re.S)
SIGNIFICANT_DIGITS = 3
#: columns listed with at most three significant digits on every row of the families in scope (every
#: numeric column the reader uses except OD, ID, k1, T, tnom and the weight, which are also listed as
#: decimals of fractions of an inch or to more digits).  The HSS torsional constant ``C`` (read for
#: AISC 360-22 H3.1) was added to the reader after this evidence was computed and is not part of it.
ROUNDED_COLUMNS = tuple(c for c in shapes.UNITS if c not in ("OD", "ID", "k1", "T", "tnom", "C"))


# ------------------------------------------------------------------------------------ intervals
class Iv:
    """Closed interval of positive numbers with the four operations and the square root."""

    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi=None):
        self.lo, self.hi = float(lo), float(lo if hi is None else hi)

    @staticmethod
    def of(x):
        return x if isinstance(x, Iv) else Iv(x)

    def __add__(self, o):
        o = Iv.of(o)
        return Iv(self.lo + o.lo, self.hi + o.hi)

    __radd__ = __add__

    def __sub__(self, o):
        o = Iv.of(o)
        return Iv(self.lo - o.hi, self.hi - o.lo)

    def __rsub__(self, o):
        return Iv.of(o) - self

    def __mul__(self, o):
        o = Iv.of(o)
        p = (self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi)
        return Iv(min(p), max(p))

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = Iv.of(o)
        if o.lo <= 0.0 <= o.hi:
            raise ZeroDivisionError("interval division by an interval that contains zero")
        return self * Iv(1.0 / o.hi, 1.0 / o.lo)

    def __rtruediv__(self, o):
        return Iv.of(o) / self

    def sqrt(self):
        return Iv(math.sqrt(max(self.lo, 0.0)), math.sqrt(max(self.hi, 0.0)))

    @property
    def mid(self):
        return 0.5 * (self.lo + self.hi)

    def overlaps(self, o, slack=1e-12):
        s = slack * max(abs(self.hi), abs(o.hi))
        return self.lo <= o.hi + s and o.lo <= self.hi + s


def listed_digits(v: float) -> int:
    """Number of significant digits needed to write ``v`` (binary noise beyond 12 digits ignored)."""
    text = f"{abs(v):.11e}"
    mantissa = text.split("e")[0].replace(".", "").rstrip("0")
    return max(len(mantissa), 1)


def unit_last_place(v: float, digits: int = SIGNIFICANT_DIGITS) -> float:
    """One unit of the ``digits``-th significant digit of ``v``."""
    return 10.0 ** (math.floor(math.log10(abs(v))) - (digits - 1))


def rounded(v: float) -> Iv:
    """The numbers a listed value can stand for: v -+ half a unit of its third significant digit;
    a value written with MORE than three significant digits (some diameters and thicknesses, listed
    as decimals of fractions of an inch) is taken as written."""
    if listed_digits(v) > SIGNIFICANT_DIGITS:
        return Iv(v)
    u = unit_last_place(v)
    return Iv(v - u / 2.0, v + u / 2.0)


# ------------------------------------------------------------------------------------ the checks
def _sqrt(x):
    return x.sqrt() if isinstance(x, Iv) else math.sqrt(x)


def _rts(r):            # AISC 360-22 Eq. F2-7: rts^2 = sqrt(Iy Cw) / Sx
    return _sqrt(_sqrt(r["Iy"] * r["Cw"]) / r["Sx"])


I, RECT, ROUND = "I-shapes (W, M, S, HP)", "rectangular HSS", "round HSS and pipe"

#: (id, family, listed column, columns used, formula, description).  Kind "rounding".
CHECKS = [
    ("rts-eq-F2-7", I, "rts", ("Iy", "Cw", "Sx"), _rts,
     "listed r_ts against AISC 360-22 Eq. F2-7, r_ts^2 = sqrt(Iy Cw)/Sx, with the listed Iy, Cw, Sx"),
    ("ho", I, "ho", ("d", "tf"), lambda r: r["d"] - r["tf"],
     "listed h_o against d - t_f (distance between the flange centroids)"),
    ("rx-I", I, "rx", ("Ix", "A"), lambda r: _sqrt(r["Ix"] / r["A"]), "listed r_x against sqrt(Ix/A)"),
    ("ry-I", I, "ry", ("Iy", "A"), lambda r: _sqrt(r["Iy"] / r["A"]), "listed r_y against sqrt(Iy/A)"),
    ("Sx-I", I, "Sx", ("Ix", "d"), lambda r: r["Ix"] / (r["d"] / 2.0), "listed S_x against Ix/(d/2)"),
    ("Sy-I", I, "Sy", ("Iy", "bf"), lambda r: r["Iy"] / (r["bf"] / 2.0), "listed S_y against Iy/(bf/2)"),
    ("bf-2tf", I, "bf/2tf", ("bf", "tf"), lambda r: r["bf"] / (2.0 * r["tf"]),
     "listed b_f/2t_f against bf/(2 tf)"),
    ("h-tw", I, "h/tw", ("d", "kdes", "tw"), lambda r: (r["d"] - 2.0 * r["kdes"]) / r["tw"],
     "listed h/t_w against (d - 2 k_des)/t_w (AISC 360-22 B4.1b(a))"),
    ("h-flat", RECT, "h", ("Ht", "tdes"), lambda r: r["Ht"] - 3.0 * r["tdes"],
     "listed flat depth h against Ht - 3 t_des (AISC 360-22 B4.1b(d))"),
    ("b-flat", RECT, "b", ("B", "tdes"), lambda r: r["B"] - 3.0 * r["tdes"],
     "listed flat width b against B - 3 t_des (AISC 360-22 B4.1b(d))"),
    ("h-tdes", RECT, "h/tdes", ("Ht", "tdes"), lambda r: (r["Ht"] - 3.0 * r["tdes"]) / r["tdes"],
     "listed h/t_des against (Ht - 3 t_des)/t_des"),
    ("b-tdes", RECT, "b/tdes", ("B", "tdes"), lambda r: (r["B"] - 3.0 * r["tdes"]) / r["tdes"],
     "listed b/t_des against (B - 3 t_des)/t_des"),
    ("rx-rect", RECT, "rx", ("Ix", "A"), lambda r: _sqrt(r["Ix"] / r["A"]), "listed r_x against sqrt(Ix/A)"),
    ("ry-rect", RECT, "ry", ("Iy", "A"), lambda r: _sqrt(r["Iy"] / r["A"]), "listed r_y against sqrt(Iy/A)"),
    ("Sx-rect", RECT, "Sx", ("Ix", "Ht"), lambda r: r["Ix"] / (r["Ht"] / 2.0), "listed S_x against Ix/(Ht/2)"),
    ("D-t-outside", ROUND, "D/t", ("OD", "tdes"), lambda r: r["OD"] / r["tdes"],
     "listed D/t against (outside diameter)/t_des"),
    ("D-t-inside", ROUND, "D/t", ("ID", "tdes"), lambda r: r["ID"] / r["tdes"],
     "listed D/t against (inside diameter)/t_des (rows that list an inside diameter: pipes)"),
    ("r-round", ROUND, "rx", ("Ix", "A"), lambda r: _sqrt(r["Ix"] / r["A"]), "listed r against sqrt(I/A)"),
    ("S-round", ROUND, "Sx", ("Ix", "OD"), lambda r: r["Ix"] / (r["OD"] / 2.0), "listed S against I/(OD/2)"),
    ("J-round", ROUND, "J", ("Ix",), lambda r: 2.0 * r["Ix"], "listed J against 2 I"),
    ("tdes-0.93", "rectangular and round HSS, pipe", "tdes", ("tnom",), lambda r: 0.93 * r["tnom"],
     "listed t_des against 0.93 t_nom (AISC 360-22 B4.2)"),
]


def _i_model(r):        # the engine's parametric I-shape; fillet radius taken as kdes - tf
    return sections.i_shape(r["d"], r["bf"], r["tf"], r["tw"], max(r["kdes"] - r["tf"], 0.0))


def _box_model(r):
    return sections.box(r["Ht"], r["B"], r["tdes"])


def _pipe_model(r):
    return sections.pipe(r["OD"], r["tdes"])


#: (id, family, listed column, needed columns, model, attribute of SectionProps, description). Kind "model".
MODEL_CHECKS = [
    (f"model-I-{col}", I, col, ("d", "bf", "tf", "tw", "kdes"), _i_model, attr,
     f"listed {col} against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): {what}")
    for col, attr, what in (("A", "A", "area with fillets"), ("Ix", "Iz", "with fillets"),
                            ("Zx", "Zz", "with fillets"), ("Iy", "Iy", "with fillets"),
                            ("Zy", "Zy", "with fillets"),
                            ("J", "J", "thin-wall sum of b t^3/3, fillets ignored"),
                            ("Cw", "Cw", "thin-wall, web and fillets ignored"))
] + [
    (f"model-box-{col}", RECT, col, ("Ht", "B", "tdes"), _box_model, attr,
     f"listed {col} against benchfea.sections.box(Ht, B, t_des): sharp corners{what}")
    for col, attr, what in (("A", "A", ""), ("Ix", "Iz", ""), ("Zx", "Zz", ""), ("Iy", "Iy", ""),
                            ("J", "J", ", single-cell formula"))
] + [
    (f"model-pipe-{col}", ROUND, col, ("OD", "tdes"), _pipe_model, attr,
     f"listed {col} against benchfea.sections.pipe(OD, t_des)")
    for col, attr in (("A", "A"), ("Ix", "Iz"), ("Zx", "Zz"), ("Sx", "Sz"))
]


def family_of(rec) -> str | None:
    if rec.type in shapes.I_TYPES:
        return I
    if rec.type in shapes.HOLLOW_TYPES:
        if rec.us.get("Ht") is not None and rec.us.get("B") is not None:
            return RECT
        if rec.us.get("OD") is not None:
            return ROUND
    return None


def _in_family(rec, family) -> bool:
    fam = family_of(rec)
    return fam == family or (family.startswith("rectangular and round") and fam in (RECT, ROUND))


def _quantile(values, q):
    """Value below which the fraction q of ``values`` lies (nearest rank)."""
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))] if s else None


def _fmt(x):
    return None if x is None else float(f"{x:.2e}")


def _stats(diffs):
    return {"maxRelativeDifference": _fmt(max(diffs)) if diffs else None,
            "p99RelativeDifference": _fmt(_quantile(diffs, 0.99)),
            "medianRelativeDifference": _fmt(_quantile(diffs, 0.5))}


def evaluate(db, with_labels=False):
    """The summary document.  ``with_labels`` adds, per check, the designations outside the bound
    (never written to a file of the repository)."""
    out = {"rounding": [], "model": [], "blocks": []}
    labels = {}
    for cid, family, col, used, formula, text in CHECKS:
        diffs, outside, rows, by_type = [], [], 0, {}
        for rec in db.records:
            r = rec.us
            if not _in_family(rec, family) or r.get(col) is None or any(r.get(c) is None for c in used):
                continue
            rows += 1
            central = formula({c: r[c] for c in used})
            diffs.append(abs(central - r[col]) / abs(r[col]))
            rng = formula({c: rounded(r[c]) for c in used})
            ok = Iv.of(rng).overlaps(rounded(r[col]))
            t = by_type.setdefault(rec.type, [0, 0])
            t[0] += 1
            if not ok:
                t[1] += 1
                outside.append((rec.label, diffs[-1]))
        out["rounding"].append({"id": cid, "family": family, "comparison": text, "rows": rows,
                                "withinRounding": rows - len(outside), "outsideRounding": len(outside),
                                "outsideByType": {k: v[1] for k, v in sorted(by_type.items()) if v[1]},
                                "maxRelativeDifferenceOutside": _fmt(max((d for _, d in outside), default=None))
                                if outside else None,
                                **_stats(diffs)})
        labels[cid] = outside
    for cid, family, col, used, model, attr, text in MODEL_CHECKS:
        per_type = {}
        for rec in db.records:
            r = rec.us
            if not _in_family(rec, family) or r.get(col) is None or any(r.get(c) is None for c in used):
                continue
            value = getattr(model(r), attr)
            per_type.setdefault(rec.type, []).append((value - r[col]) / r[col])
        for typ, signed in sorted(per_type.items()):
            out["model"].append({"id": cid, "family": family, "type": typ, "comparison": text,
                                 "rows": len(signed), **_stats([abs(s) for s in signed]),
                                 "modelLargerInRows": sum(s > 0 for s in signed)})
    # --- US customary block against the SI block, column by column, both within their rounding
    if db.has_si_block:
        for col in ROUNDED_COLUMNS:
            power, mult = shapes.UNITS[col]
            f = 25.4 ** power
            rows, outside, diffs = 0, [], []
            for rec in db.records:
                if family_of(rec) is None or rec.us.get(col) is None or rec.si.get(col) is None:
                    continue
                rows += 1
                us, si = rec.us[col], rec.si[col]
                diffs.append(abs(us * f - si * mult) / (si * mult))
                if not (rounded(us) * f).overlaps(rounded(si) * mult):
                    outside.append((rec.label, diffs[-1]))
            out["blocks"].append({"column": col, "lengthPower": power, "siMultiplier": mult, "rows": rows,
                                  "withinRounding": rows - len(outside), "outsideRounding": len(outside),
                                  "maxRelativeDifferenceOutside": _fmt(max((d for _, d in outside), default=None))
                                  if outside else None, **_stats(diffs)})
            labels["blocks:" + col] = outside
    counts = {}
    for rec in db.records:
        counts[rec.type] = counts.get(rec.type, 0) + 1
    digits = {}
    for col in ROUNDED_COLUMNS:
        n = [listed_digits(rec.us[col]) for rec in db.records if family_of(rec) and rec.us.get(col) is not None]
        digits[col] = max(n) if n else None
    doc = {
        "what": "Consistency of the user-supplied AISC Shapes Database v16.0 with formulas, computed by "
                "tools/build_shapes_evidence.py from the user's file. Counts and relative differences only; "
                "no value of the database.",
        "meaning": "A row is within rounding when the formula, evaluated on the ranges that three listed "
                   "significant digits allow, overlaps the range of the listed result. This is a statement "
                   "about the file and the formulas; nobody has reviewed it.",
        "database": {"sha256": _sha256(db.path), "shapeRows": len(db.records), "rowsByType": dict(sorted(counts.items())),
                     "metricLabelsThatAreAlsoUsLabelsOfAnotherRow": len(db.shadowed_metric_names),
                     "maxSignificantDigitsListed": digits},
        **out,
    }
    return (doc, labels) if with_labels else doc


def _sha256(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(doc) -> str:
    lines = ["Listed value against a formula of other listed values (relative differences of the listed "
             "numbers as written):", "",
             "| Comparison | Family | Rows | Within rounding | Outside | Largest difference, all rows | "
             "99th percentile | Largest difference among the rows outside |",
             "|---|---|---|---|---|---|---|---|"]
    for c in doc["rounding"]:
        lines.append(f"| {c['comparison']} | {c['family']} | {c['rows']} | {c['withinRounding']} | "
                     f"{c['outsideRounding']}{_by_type(c)} | {_pct(c['maxRelativeDifference'])} | "
                     f"{_pct(c['p99RelativeDifference'])} | {_pct(c['maxRelativeDifferenceOutside'])} |")
    lines += ["", "Engine formula against the listed value (no rounding bound applies):", "",
              "| Comparison | Type | Rows | Median | 99th percentile | Largest | Rows where the formula gives more |",
              "|---|---|---|---|---|---|---|"]
    for c in doc["model"]:
        lines.append(f"| {c['comparison']} | {c['type']} | {c['rows']} | {_pct(c['medianRelativeDifference'])} | "
                     f"{_pct(c['p99RelativeDifference'])} | {_pct(c['maxRelativeDifference'])} | "
                     f"{c['modelLargerInRows']} |")
    lines += ["", "US customary block against SI block, same row and column:", "",
              "| Column | Rows | Within rounding | Outside | Largest relative difference |", "|---|---|---|---|---|"]
    for c in doc["blocks"]:
        lines.append(f"| `{c['column']}` | {c['rows']} | {c['withinRounding']} | {c['outsideRounding']} | "
                     f"{_pct(c['maxRelativeDifference'])} |")
    return "\n".join(lines) + "\n"


def _by_type(c):
    return (" (" + ", ".join(f"{k}: {v}" for k, v in c["outsideByType"].items()) + ")") if c["outsideByType"] else ""


def _pct(x):
    return "–" if x is None else f"{100 * x:.2g} %"


def _document_with(table: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    if not MARK.search(text):
        raise SystemExit(f"{DOC} has no generated block 'shapes-evidence'")
    return MARK.sub(lambda m: m.group(1) + table + m.group(2), text)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    check, listing = "--check" in args, "--list" in args
    try:
        db = shapes.database()
    except shapes.ShapesDatabaseError as e:
        if not check:
            print(f"cannot recompute: {e}\n{e.hint}", file=sys.stderr)
            return 2
        stored = json.loads(OUT.read_text(encoding="utf-8"))
        if _document_with(render(stored)) != DOC.read_text(encoding="utf-8"):
            print(f"{DOC.name}: the generated block is not the stored summary {OUT.name}")
            return 1
        print(f"shapes database absent ({e}): the stored summary was NOT recomputed; "
              f"the generated block of {DOC.name} matches {OUT.name}")
        return 0
    doc, labels = evaluate(db, with_labels=True)
    if listing:
        for cid, rows in labels.items():
            if rows:
                print(f"{cid}: {len(rows)} outside rounding")
                for label, diff in sorted(rows, key=lambda x: -x[1]):
                    print(f"    {label:24s} {100 * diff:.3g} %")
    text = json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
    new_doc = _document_with(render(doc))
    if check:
        stale = [p.name for p, new in ((OUT, text), (DOC, new_doc))
                 if not p.is_file() or p.read_text(encoding="utf-8") != new]
        if stale:
            print("out of date (run tools/build_shapes_evidence.py): " + ", ".join(stale))
            return 1
        print(f"{OUT.name} and the generated block of {DOC.name} are what the database gives")
        return 0
    OUT.write_text(text, encoding="utf-8")
    DOC.write_text(new_doc, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} and the generated block of {DOC.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
