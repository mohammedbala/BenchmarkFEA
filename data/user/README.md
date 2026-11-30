# data/user — files you supply yourself (never committed)

This directory is for data that this project may not distribute. Everything in it except this
README is ignored by Git (`.gitignore`), so a file placed here is not committed by accident.

## The AISC Shapes Database

Needed only if an input file names a section as a standard shape:

```json
"sections": {"col": {"type": "standard", "shape": "W14X90"}}
```

Without the database everything else works: sections given by dimensions (`I`, `box`, `pipe`,
`rectangle`) or by properties need no file, and neither do the examples (other than
`examples/with-shapes-database/`), the dataset or the test suite. A shape name is then refused with
a message that says what to do; it is never guessed.

What you do not get without it: the tests that need the file are skipped with the reason (among
them the AISC Design Examples run with the member given by its shape name,
`tests/test_design_endtoend.py`), and 42 problems of the verification library that name AISC shapes
(`verification/problems/aisc-commentary/`, `verification/problems/aisc-de/`) are reported by
`benchfea verify --all` as not run — neither passed nor failed.

**The database is published by AISC. It is not in this repository, no value of it is, and this
project gives you no right to it.** The copy read for this project contains a disclaimer (on its
`Readme` sheet) and no statement that permits copying or redistribution; none is assumed. Obtain
the file from AISC and check its terms yourself before you copy it or pass it on to anyone.

### Which file, and where to put it

The file is the **AISC Shapes Database v16.0**, the spreadsheet as AISC publishes it (an `.xlsx`
workbook with the sheets `Readme` and `Database v16.0`). Do not edit it. Put it at either of:

* `data/user/aisc-shapes-database-v16.0.xlsx` — rename your download to this name — in the folder
  you run `benchfea` from or in the repository;
* any path, named by the environment variable `BENCHFEA_SHAPES_DB`.

No extra package is needed. A `.csv` export of the database sheet, with its header row and all its
columns, is read too (`aisc-shapes-database-v16.0.csv`, or any path through the variable).

To see that it is found:

```
benchfea validate examples/with-shapes-database/named_shapes_frame.json
```

### What the reader expects

The layout of version 16.0, as found in the file
([docs/SHAPES_DATABASE.md](../../docs/SHAPES_DATABASE.md) describes it and what each column is
used for):

* a header row that holds `Type` and `AISC_Manual_Label` (found wherever it is in the workbook);
* a first block of columns in US customary units and, after it, a second block of the same column
  names in SI units. **Every number is taken from the US customary block**; the SI block gives the
  metric shape labels only;
* a dash in a cell that does not apply to the shape.

A file with another layout is refused with a message that names what is missing. There is no
setting to map other column names: a different table is a different source, and would have to be
read and recorded first ([docs/REFERENCES.md](../../docs/REFERENCES.md)).

### Names

A shape is found by its `AISC_Manual_Label` or `EDI_Std_Nomenclature`, in any letter case, with or
without spaces: `W14X48`, `W14x48`, `HSS6X4X1/4`, `HSS6.000X0.250`, `Pipe6STD`. The label of the
metric block is accepted too and gives the same shape. Two metric pipe labels are spelled like the
US customary labels of two other pipes; such a name always means the US customary shape.

### Shape types

| Type in the database | What you get |
|---|---|
| W, M, S, HP; rectangular, square and round HSS; pipe | analysis and AISC 360-22 design checks, with the values listed in the database |
| C, MC, WT, MT, ST | analysis only (the shear-centre offset is ignored); the design checks report these shapes as outside their scope |
| L, 2L | refused; give such a section by `type: properties` |

Shear areas are not in the database; for a shear-deformable analysis the engine uses simple
definitions from the listed dimensions and reports them as defaults
([LIMITS.md, sections 1.8 and 3.6](../../LIMITS.md#36-the-shapes-database-is-not-included)).

### Tests and the stored summary

With the file in place, `tests/test_shapes_database.py` runs on every row of it,
`tests/test_design_endtoend.py` and `tests/test_verify_shapes_problems.py` run as well (all three
are skipped otherwise), and `python3 tools/build_shapes_evidence.py --check` recomputes the summary
`verification/shapes_database_evidence.json` — counts and relative differences, no value of the
database. If your copy is not the one that summary was computed from (its SHA-256 is stored in the
summary), the comparison with the stored counts is skipped and
`python3 tools/build_shapes_evidence.py --list` shows what your copy gives.
