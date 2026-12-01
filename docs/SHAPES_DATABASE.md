# The AISC Shapes Database: what is read, and how it is used

A section may be given by the name of a standard shape:

```json
"sections": {"col": {"type": "standard", "shape": "W14X90"}}
```

The numbers of that shape then come from the **AISC Shapes Database v16.0**, a spreadsheet published
by AISC. **The database is not in this repository and none of its values are.** Each user obtains
it from AISC and puts it where the reader looks ([../data/user/README.md](../data/user/README.md)).
Without it a shape name is refused with a message that says where to put the file; everything else
works.

This document records how the file was read for this project (reference R13 of
[REFERENCES.md](REFERENCES.md)), which column becomes which engine quantity, which values the
design checks take from the file and which they compute, and what a comparison of the file with the
formulas of the engine shows. Descriptions of columns are in this project's words; the wording of
the file's own "Readme" sheet is not reproduced.

Nothing here has been reviewed by AISC or by anyone outside the project.

## 1. The file

The file supplied by the project owner is an `.xlsx` workbook with two sheets:

* **`Readme`** (161 rows): a title block dated August 2023; a disclaimer (rows 8–9); a statement
  that the version is consistent with the shapes of the AISC *Steel Construction Manual*, 16th
  edition, first printing, and holds some properties the Manual does not (row 21); a table that
  gives, for every column, its letter in the sheet for US customary and (in parentheses) for metric
  data, its name, and its meaning with the unit (rows 27–135); a footnote that the parenthesised
  entries are the metric ones (row 136); three figures; a list of the shapes that are new in this
  version (rows 153–161).
* **`Database v16.0`**: one header row and one row per shape. The header row holds **the same
  column names twice**: a first block of 84 columns in US customary units, then a second block of
  82 columns in SI units that starts at the second `EDI_Std_Nomenclature` (`Type` and `T_F` exist
  only in the first block). The metric block has its own shape labels (for example a label built
  from millimetres and kilograms per metre).

What the reader had to deal with, found in the file and covered by tests on a made-up file of the
same layout (`tests/test_shapes_reader.py`):

* a cell that does not apply to a shape holds a **dash** (an en dash), not an empty cell;
* a few numeric cells are stored as text;
* the sheet ends with empty rows;
* two metric labels of small pipes are spelled exactly like the US customary labels of two large
  pipes. Such a name always means the US customary shape (section 4).

The reader (`src/benchfea/shapes.py`) opens the workbook with the Python standard library (an
`.xlsx` file is a zip archive of XML parts), so no extra package is needed. It finds the database
sheet by its header row — the first row that holds both `Type` and `AISC_Manual_Label` — not by the
name or position of the sheet. `tests/test_shapes_database.py` compares every cell the reader
returns with what the package `openpyxl` returns, when that package is installed. A `.csv` export
of the database sheet with its header row is read the same way.

**Terms of use.** The `Readme` sheet contains a disclaimer of warranty and liability (rows 8–9: the
information is to be used only with examination by a licensed professional, and AISC accepts no
liability). Neither sheet, nor the properties of the workbook, contains a copyright notice, a
licence, or any statement that permits or forbids copying or passing the file on; the only image
with text is the AISC seal. The terms under which AISC distributes the file on its web site were
**not seen** by this project (the site could not be opened). Permission to redistribute is
therefore **not assumed**: the file and anything copied from it stay out of the repository
(`.gitignore`), and each user obtains the file from AISC and checks its terms.

**Identity of the copy.** The properties of the supplied workbook say it was last saved in October
2026, three years after the date on its `Readme` sheet. Whether it is identical to the file AISC
distributes could not be checked. `verification/shapes_database_evidence.json` stores the SHA-256
of the copy the evidence of section 6 was computed from, so that a user can tell whether their copy
is the same.

## 2. One block is the source: US customary

Every number the engine uses comes from the **US customary block**. Reasons:

* the shape names of the AISC documents opened for this project are the US customary ones;
* the AISC Design Examples print US customary values, so that a value printed there can be compared
  with what the reader returns without a second rounding;
* the SI block is a second, separately rounded listing of the same shapes. In the comparison of
  section 6 one SI value of one shape disagrees with its US customary value by more than rounding;
  for that shape the US customary value is the one that agrees with the section formula.

The SI block is read for the metric labels only. It is used in one test, which checks that both
blocks state the same quantity within the rounding of both, column by column — a check of the units
and multipliers below.

Units, as the `Readme` sheet states them:

| Quantity | Columns | US customary block | SI block |
|---|---|---|---|
| lengths | `d`, `bf`, `tw`, `tf`, `kdes`, `k1`, `T`, `ho`, `rts`, `rx`, `ry`, `Ht`, `B`, `h`, `b`, `OD`, `ID`, `tnom`, `tdes` | in. | mm |
| area | `A` | in.² | mm² |
| section moduli | `Zx`, `Sx`, `Zy`, `Sy` | in.³ | 10³ mm³ |
| HSS torsional constant | `C` | in.³ | 10³ mm³ |
| moments of inertia | `Ix`, `Iy` | in.⁴ | 10⁶ mm⁴ |
| torsion constant | `J` | in.⁴ | 10³ mm⁴ |
| warping constant | `Cw` | in.⁶ | 10⁹ mm⁶ |
| width-to-thickness ratios | `bf/2tf`, `h/tw`, `b/tdes`, `h/tdes`, `D/t` | – | – |
| nominal weight | `W` | lb/ft | kg/m |

A listed US customary value is multiplied by the exact power of the inch (25.4 mm, the factor of
`benchfea.units`) and rounded once to a floating-point number; ratios are not converted. The
nominal weight is carried as listed, in lb/ft, as information; the engine computes self weight from
the area and the unit weight of the material.

## 3. Column → engine quantity → where it is used

Engine axes: the AISC x-x axis is the member's local z (`Iz`, `Sz`, `Zz`), the y-y axis is local y
([CONVENTIONS.md](CONVENTIONS.md) section 3). "Analysis" means the stiffness of the member;
"design" means the AISC 360-22 checks, cited by section.

| Column | Meaning according to the `Readme` sheet (in this project's words) | Engine quantity | Where it is used |
|---|---|---|---|
| `Type` | kind of shape: W, M, S, HP, C, MC, L, WT, MT, ST, 2L, HSS, PIPE | shape family | decides the design scope (section 5) |
| `AISC_Manual_Label`, `EDI_Std_Nomenclature` | the designation as in the Manual, and the designation of the AISC naming convention for electronic data interchange | name of the shape | lookup (section 4) |
| `W` | nominal weight per length | – | carried as information only |
| `A` | cross-sectional area | `A` | analysis; design: D2, E3, E7, G5, H1 |
| `d` | overall depth | `dims.d` | design: G2.1 (web area d·t_w); shear area of the analysis (see below) |
| `bf`, `tf` | flange width and thickness | `dims.bf`, `dims.tf` | design: G6; shear area |
| `tw` | web thickness | `dims.tw` | design: G2.1, E7; shear area |
| `kdes` | distance from the outer face of the flange to the web toe of the fillet, design value | `dims.k` | design: web depth h = d − 2·k_des only when `h/tw` is not listed (it always is in the file) |
| `k1`, `T` | detailing distance from the web centre line to the flange toe of the fillet; distance between the web toes of the fillets | – | carried, not used |
| `bf/2tf` | slenderness of the flange of W, M, S, HP | flange ratio | design: Table B4.1a Case 1, Table B4.1b Case 10 and 13, F3, F6 |
| `h/tw` | slenderness of the web of W, M, S, HP | web ratio; web depth h = (`h/tw`)·t_w | design: Table B4.1a Case 5, Table B4.1b Case 15, G2.1, E7 |
| `Ix`, `Iy` | moments of inertia about x and y | `Iz`, `Iy` | analysis; design: E4 |
| `Zx`, `Zy` | plastic section moduli | `Zz`, `Zy` | design: F2, F6, F7, F8 |
| `Sx`, `Sy` | elastic section moduli | `Sz`, `Sy` | design: F2, F3, F6, F7, F8 |
| `rx`, `ry` | radii of gyration | design `rx`, `ry` | design: E2, E3, D1, F2 (L_p), F7 |
| `J` | torsion constant | `J` | analysis (uniform torsion); design: F2, F7, E4 |
| `Cw` | warping constant | `Cw` | design: E4; Eq. F2-7 only if `rts` is not used |
| `C` | HSS torsional constant | design `C` (HSS and pipe only) | design: H3.1 (Eq. H3-1). Read since Section H3 was implemented; not part of the comparison of section 6 |
| `rts` | effective radius of gyration | design `rts` | design: F2.2 (Eq. F2-4, F2-6) |
| `ho` | distance between the flange centroids | design `ho` | design: F2.2 |
| `Ht`, `B` | overall depth (longer wall) and overall width (shorter wall) of a rectangular HSS | `dims.H`, `dims.B` | design: F7, G4; shear area |
| `h`, `b` | depth and width of the flat part of the longer and of the shorter wall | flat widths of the walls | design: G4, E7, F7 |
| `h/tdes`, `b/tdes` | slenderness of the longer and of the shorter wall | wall ratios | design: Table B4.1a Case 6, Table B4.1b Case 17 and 19, G4, F7 |
| `tnom` | nominal wall thickness of HSS and pipe | – | carried, not used |
| `tdes` | design wall thickness of HSS and pipe | `dims.t` | design: B4.2 — every wall check; shear area |
| `OD` | outside diameter of round HSS and pipe | `dims.D` | design: G5, F8 |
| `ID` | inside diameter of pipe | – | carried, not used |
| `D/t` | slenderness of round HSS and pipe | wall ratio | design: Table B4.1a Case 9, Table B4.1b Case 20, E7, F8, G5 |

Not read at all: the detailing dimensions, the centroid and shear-centre positions, the properties
of angles, the warping statical moments, the perimeters and the gages.

**Shear areas are not in the database.** For a shear-deformable analysis the engine uses the simple
definitions of `benchfea.sections`, evaluated with the listed dimensions: I-shapes A_sy = d·t_w and
A_sz = (5/6)·2·b_f·t_f; rectangular HSS A_sy = 2·Ht·t_des and A_sz = 2·B·t_des; round HSS and pipe
A/2. They are reported in `defaultsUsed` of the results file as "not in the shapes database", and
can be replaced with `overrides` in the input file. The other shape types get no shear area (no
shear deformation).

## 4. Names

A shape is found by its `AISC_Manual_Label` or its `EDI_Std_Nomenclature` of the US customary block
(the two differ for most hollow sections). Letter case and spaces do not matter: `W14X48`,
`W14x48` and `w 14 x 48` are the same shape.

The label of the SI block is accepted too, and gives the same row and the same US customary
numbers. Exception: a metric label that is also the US customary label of *another* row means the
US customary shape. The file has two such labels, both of pipes; the reader records them
(`Database.shadowed_metric_names`). Use the US customary labels for those two small pipes.

A name that is not in the file is refused; nothing is guessed from the name.

## 5. Which values the design checks use

**A section given by shape name is checked with the values listed in the database, as the AISC
Design Examples do — not with values recomputed from its dimensions.** The provenance of every such
input in the design output reads `section:<id> = <label>; tabulated: AISC Shapes Database v16.0
(user-supplied file), US customary block`.

| Shape | Taken as listed | Computed from listed values |
|---|---|---|
| W, M, S, HP (checked as rolled doubly symmetric I-shapes) | `A`, `Ix`, `Iy`, `Zx`, `Zy`, `Sx`, `Sy`, `rx`, `ry`, `J`, `Cw`, `rts`, `ho`, `bf/2tf`, `h/tw`, `d`, `bf`, `tf`, `tw` | web depth h = (`h/tw`)·t_w; web area d·t_w |
| rectangular and square HSS | `A`, `Ix`, `Iy`, `Zx`, `Zy`, `Sx`, `Sy`, `rx`, `ry`, `J`, `C`, `Ht`, `B`, `tdes`, the flat widths `h`, `b`, `h/tdes`, `b/tdes` | – |
| round HSS, pipe | `A`, `Ix`, `Zx`, `Sx`, `rx`, `J`, `C`, `OD`, `tdes`, `D/t` | – |

Consequences worth knowing:

* With the listed `rts` the lateral-torsional buckling check does not evaluate Eq. F2-7; the clause
  of the check then does not name that equation. Section 6 shows that the listed `rts` is Eq. F2-7
  of the listed `Iy`, `Cw`, `Sx` within rounding for every I-shape of the file.
* The design wall thickness of hollow sections is the listed `tdes`. The engine never applies the
  0.93 factor of B4.2 itself.
* The outside diameter of a round HSS is listed with three significant digits, which can be fewer
  than its designation carries; the listed value is the one used (the listed `D/t` is used for the
  wall slenderness, not a ratio recomputed from it).
* If the input file replaces a property with `overrides`, the replaced value is used and reported
  as an override, and a listed value that was derived from it is dropped: `rx` (from `A`, `Ix`),
  `ry` (from `A`, `Iy`), `rts` (from `Iy`, `Cw`, `Sx`) are then computed.
* M, S and HP shapes are checked as I-shapes with the listed properties and the listed flange
  thickness. The file marks the M-shapes that have sloped flanges; the engine does not treat them
  differently. For M, S and HP shapes the listed `h/tw` is not (d − 2·k_des)/t_w (section 6); the
  listed ratio is used. See [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) Q97.

Shape types outside the design scope ([../LIMITS.md](../LIMITS.md) section 3.2):

| Type | What the engine does |
|---|---|
| C, MC, WT, MT, ST | **analysis properties only**: `A`, `Ix`, `Iy`, `J`. No shear areas. The member axis is the centroid; the offset of the shear centre of these singly symmetric shapes is ignored. Design: compression, flexure and shear are `notChecked` ("outside the implemented scope"), tension yielding is checked |
| L (single angle) | **refused.** The listed moments of inertia are about the geometric axes, which are not the principal axes; the engine's member takes its local axes as principal, so the bending stiffness would be wrong. Give the section by `type: properties` with principal-axis values |
| 2L (double angle) | **refused.** The file lists no torsion constant for double angles, and the engine does not model the connection between the two angles |

## 6. The file compared with the formulas

`python3 tools/build_shapes_evidence.py` compares, for every row of the shape families inside the
design scope, a listed value with the value a formula gives from other listed values of the same
row. The table below is written by that tool (`--check` tells whether it is up to date; without the
database `--check` only compares the table with the stored summary). It holds counts and relative
differences, no value of the database.

The bound is not a tolerance chosen for the purpose. On every row of these families the columns
compared are written with at most three significant digits (the tests check this), so a listed
value stands for some number within half a unit of its third digit; a value written with more
digits is taken as written. The formula is evaluated on those ranges (interval arithmetic). A row
is **within rounding** when the range of the formula overlaps the range of the listed result, and
**outside** otherwise. Rows outside are counted and shown, never dropped.

<!-- generated: shapes-evidence -->
Listed value against a formula of other listed values (relative differences of the listed numbers as written):

| Comparison | Family | Rows | Within rounding | Outside | Largest difference, all rows | 99th percentile | Largest difference among the rows outside |
|---|---|---|---|---|---|---|---|
| listed r_ts against AISC 360-22 Eq. F2-7, r_ts^2 = sqrt(Iy Cw)/Sx, with the listed Iy, Cw, Sx | I-shapes (W, M, S, HP) | 355 | 355 | 0 | 0.43 % | 0.35 % | – |
| listed h_o against d - t_f (distance between the flange centroids) | I-shapes (W, M, S, HP) | 355 | 355 | 0 | 0.49 % | 0.38 % | – |
| listed r_x against sqrt(Ix/A) | I-shapes (W, M, S, HP) | 355 | 347 | 8 (HP: 1, W: 7) | 0.58 % | 0.51 % | 0.51 % |
| listed r_y against sqrt(Iy/A) | I-shapes (W, M, S, HP) | 355 | 351 | 4 (W: 4) | 0.5 % | 0.43 % | 0.45 % |
| listed S_x against Ix/(d/2) | I-shapes (W, M, S, HP) | 355 | 355 | 0 | 0.63 % | 0.6 % | – |
| listed S_y against Iy/(bf/2) | I-shapes (W, M, S, HP) | 355 | 355 | 0 | 0.75 % | 0.64 % | – |
| listed b_f/2t_f against bf/(2 tf) | I-shapes (W, M, S, HP) | 355 | 355 | 0 | 0.81 % | 0.6 % | – |
| listed h/t_w against (d - 2 k_des)/t_w (AISC 360-22 B4.1b(a)) | I-shapes (W, M, S, HP) | 355 | 302 | 53 (HP: 11, M: 16, S: 26) | 8.8 % | 6.8 % | 8.8 % |
| listed flat depth h against Ht - 3 t_des (AISC 360-22 B4.1b(d)) | rectangular HSS | 525 | 525 | 0 | 0.43 % | 0.42 % | – |
| listed flat width b against B - 3 t_des (AISC 360-22 B4.1b(d)) | rectangular HSS | 525 | 525 | 0 | 0.43 % | 0.42 % | – |
| listed h/t_des against (Ht - 3 t_des)/t_des | rectangular HSS | 525 | 525 | 0 | 0.71 % | 0.42 % | – |
| listed b/t_des against (B - 3 t_des)/t_des | rectangular HSS | 525 | 525 | 0 | 0.71 % | 0.43 % | – |
| listed r_x against sqrt(Ix/A) | rectangular HSS | 525 | 525 | 0 | 0.54 % | 0.4 % | – |
| listed r_y against sqrt(Iy/A) | rectangular HSS | 525 | 525 | 0 | 0.55 % | 0.45 % | – |
| listed S_x against Ix/(Ht/2) | rectangular HSS | 525 | 525 | 0 | 0.66 % | 0.48 % | – |
| listed D/t against (outside diameter)/t_des | round HSS and pipe | 240 | 239 | 1 (PIPE: 1) | 0.76 % | 0.63 % | 0.66 % |
| listed D/t against (inside diameter)/t_des (rows that list an inside diameter: pipes) | round HSS and pipe | 51 | 0 | 51 (PIPE: 51) | 38 % | 38 % | 38 % |
| listed r against sqrt(I/A) | round HSS and pipe | 240 | 227 | 13 (PIPE: 13) | 1.5 % | 1 % | 1.5 % |
| listed S against I/(OD/2) | round HSS and pipe | 240 | 236 | 4 (PIPE: 4) | 2.1 % | 0.86 % | 2.1 % |
| listed J against 2 I | round HSS and pipe | 240 | 240 | 0 | 0.5 % | 0.48 % | – |
| listed t_des against 0.93 t_nom (AISC 360-22 B4.2) | rectangular and round HSS, pipe | 765 | 755 | 10 (PIPE: 10) | 0.62 % | 0.48 % | 0.62 % |

Engine formula against the listed value (no rounding bound applies):

| Comparison | Type | Rows | Median | 99th percentile | Largest | Rows where the formula gives more |
|---|---|---|---|---|---|---|
| listed A against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): area with fillets | HP | 22 | 0.12 % | 2.2 % | 2.2 % | 16 |
| listed A against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): area with fillets | M | 16 | 1.6 % | 4.7 % | 4.7 % | 16 |
| listed A against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): area with fillets | S | 28 | 2.9 % | 6.1 % | 6.1 % | 28 |
| listed A against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): area with fillets | W | 289 | 0.073 % | 0.62 % | 0.73 % | 154 |
| listed Ix against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | HP | 22 | 0.1 % | 2.9 % | 2.9 % | 14 |
| listed Ix against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | M | 16 | 2.2 % | 7 % | 7 % | 16 |
| listed Ix against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | S | 28 | 4.2 % | 6.9 % | 6.9 % | 28 |
| listed Ix against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | W | 289 | 0.24 % | 0.93 % | 0.97 % | 159 |
| listed Zx against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | HP | 22 | 0.17 % | 2.8 % | 2.8 % | 15 |
| listed Zx against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | M | 16 | 2.2 % | 6.3 % | 6.3 % | 16 |
| listed Zx against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | S | 28 | 3.9 % | 6.8 % | 6.8 % | 28 |
| listed Zx against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | W | 289 | 0.2 % | 0.78 % | 1 % | 153 |
| listed Iy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | HP | 22 | 0.093 % | 1.2 % | 1.2 % | 10 |
| listed Iy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | M | 16 | 0.37 % | 0.97 % | 0.97 % | 12 |
| listed Iy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | S | 28 | 21 % | 24 % | 24 % | 28 |
| listed Iy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | W | 289 | 0.26 % | 1.3 % | 1.4 % | 171 |
| listed Zy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | HP | 22 | 0.16 % | 0.79 % | 0.79 % | 12 |
| listed Zy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | M | 16 | 0.82 % | 2.9 % | 2.9 % | 16 |
| listed Zy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | S | 28 | 12 % | 14 % | 14 % | 28 |
| listed Zy against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): with fillets | W | 289 | 0.2 % | 1 % | 1.1 % | 165 |
| listed J against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall sum of b t^3/3, fillets ignored | HP | 22 | 12 % | 30 % | 30 % | 0 |
| listed J against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall sum of b t^3/3, fillets ignored | M | 16 | 10 % | 50 % | 50 % | 0 |
| listed J against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall sum of b t^3/3, fillets ignored | S | 28 | 19 % | 27 % | 27 % | 0 |
| listed J against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall sum of b t^3/3, fillets ignored | W | 289 | 4.2 % | 15 % | 19 % | 76 |
| listed Cw against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall, web and fillets ignored | HP | 22 | 0.26 % | 1.5 % | 1.5 % | 6 |
| listed Cw against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall, web and fillets ignored | M | 16 | 0.54 % | 1.4 % | 1.4 % | 3 |
| listed Cw against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall, web and fillets ignored | S | 28 | 19 % | 23 % | 23 % | 28 |
| listed Cw against benchfea.sections.i_shape(d, bf, tf, tw, r = k_des - t_f): thin-wall, web and fillets ignored | W | 289 | 0.46 % | 1.7 % | 2 % | 108 |
| listed A against benchfea.sections.box(Ht, B, t_des): sharp corners | HSS | 525 | 2.7 % | 9.2 % | 14 % | 525 |
| listed Ix against benchfea.sections.box(Ht, B, t_des): sharp corners | HSS | 525 | 5 % | 19 % | 26 % | 525 |
| listed Zx against benchfea.sections.box(Ht, B, t_des): sharp corners | HSS | 525 | 4.1 % | 15 % | 21 % | 525 |
| listed Iy against benchfea.sections.box(Ht, B, t_des): sharp corners | HSS | 525 | 3.8 % | 17 % | 26 % | 525 |
| listed J against benchfea.sections.box(Ht, B, t_des): sharp corners, single-cell formula | HSS | 525 | 1.8 % | 2.8 % | 3 % | 2 |
| listed A against benchfea.sections.pipe(OD, t_des) | HSS | 189 | 0.1 % | 0.68 % | 0.71 % | 111 |
| listed A against benchfea.sections.pipe(OD, t_des) | PIPE | 51 | 0.37 % | 3.4 % | 3.4 % | 24 |
| listed Ix against benchfea.sections.pipe(OD, t_des) | HSS | 189 | 0.12 % | 1.7 % | 1.9 % | 125 |
| listed Ix against benchfea.sections.pipe(OD, t_des) | PIPE | 51 | 0.12 % | 3.2 % | 3.2 % | 23 |
| listed Zx against benchfea.sections.pipe(OD, t_des) | HSS | 189 | 0.1 % | 1.2 % | 1.3 % | 124 |
| listed Zx against benchfea.sections.pipe(OD, t_des) | PIPE | 51 | 0.089 % | 3.2 % | 3.2 % | 25 |
| listed Sx against benchfea.sections.pipe(OD, t_des) | HSS | 189 | 0.12 % | 1.1 % | 1.1 % | 116 |
| listed Sx against benchfea.sections.pipe(OD, t_des) | PIPE | 51 | 0.11 % | 3.4 % | 3.4 % | 20 |

US customary block against SI block, same row and column:

| Column | Rows | Within rounding | Outside | Largest relative difference |
|---|---|---|---|---|
| `A` | 1120 | 1120 | 0 | 0.46 % |
| `d` | 355 | 355 | 0 | 0.43 % |
| `bf` | 355 | 355 | 0 | 0.41 % |
| `tw` | 355 | 355 | 0 | 0.45 % |
| `tf` | 355 | 355 | 0 | 0.45 % |
| `kdes` | 355 | 355 | 0 | 0.35 % |
| `ho` | 355 | 355 | 0 | 0.4 % |
| `rts` | 355 | 355 | 0 | 0.43 % |
| `rx` | 1120 | 1120 | 0 | 0.45 % |
| `ry` | 1120 | 1120 | 0 | 0.45 % |
| `Ht` | 525 | 525 | 0 | 0.39 % |
| `B` | 525 | 525 | 0 | 0.39 % |
| `h` | 525 | 525 | 0 | 0.39 % |
| `b` | 525 | 525 | 0 | 0.39 % |
| `tdes` | 765 | 765 | 0 | 0.37 % |
| `bf/2tf` | 355 | 355 | 0 | 0 % |
| `h/tw` | 355 | 355 | 0 | 0 % |
| `b/tdes` | 525 | 525 | 0 | 0 % |
| `h/tdes` | 525 | 525 | 0 | 0 % |
| `D/t` | 240 | 240 | 0 | 0 % |
| `Zx` | 1120 | 1119 | 1 | 0.74 % |
| `Sx` | 1120 | 1120 | 0 | 0.47 % |
| `Zy` | 1120 | 1120 | 0 | 0.54 % |
| `Sy` | 1120 | 1120 | 0 | 0.46 % |
| `Ix` | 1120 | 1120 | 0 | 0.46 % |
| `Iy` | 1120 | 1120 | 0 | 0.46 % |
| `J` | 1120 | 1120 | 0 | 0.46 % |
| `Cw` | 355 | 355 | 0 | 0.48 % |
<!-- /generated: shapes-evidence -->

What the tables show:

* **Eq. F2-7.** The listed `rts` equals AISC 360-22 Eq. F2-7 evaluated with the listed `Iy`, `Cw`
  and `Sx` within rounding on every I-shape row. This is a comparison of the equation as
  implemented (`rts_f2_7` in `src/benchfea/design/aisc360_22/f_flexure.py`) with a source published
  by AISC; `tests/test_shapes_database.py` repeats it with that function whenever the database is
  present. It is evidence about the equation; it is not one of the two tests the tier F rule asks
  for (a hand calculation and a reproduced value of the AISC Design Examples), and the rule was not
  changed.
* **h_o, S_x, S_y, b_f/2t_f** of I-shapes and **every comparison of rectangular HSS** are within
  rounding on every row.
* **r_x, r_y of I-shapes:** a few rows are outside, by the small amounts shown. The listed radius
  and the listed I and A of those rows are not consistent to the last digit. The design uses the
  listed radius.
* **h/t_w:** within rounding on every W-shape; outside on most M, S and HP rows. For those types
  the file's ratio is not built from d − 2·k_des. The `Readme` sheet does not say how it is built.
* **D/t:** the listed ratio is (outside diameter)/t_des within rounding on nearly every row, and is
  (inside diameter)/t_des on none of the rows that list an inside diameter. The `Readme` sheet's note on this column names the inside
  diameter; the numbers do not follow that note.
* **Pipes** are less consistent than the other families: the listed radius of gyration, section
  modulus and design thickness of several pipes differ from the formula by more than rounding (the
  amounts are in the table). The engine uses the listed values as they are.
* **Engine formulas against listed values** (second table): for W and HP shapes the parametric
  I-shape of the engine with the fillet radius taken as k_des − t_f reproduces `A`, `Ix`, `Zx`,
  `Iy`, `Zy` to the percentages shown; its thin-wall `J` differs by the larger amounts shown, and
  its `Cw` is close. For S and M shapes the idealised outline fits much less well. For rectangular
  HSS the sharp-cornered box of the engine gives a larger `A`, `Ix`, `Iy` and `Zx` on every row.
  This is the size of the approximations stated in [../LIMITS.md](../LIMITS.md) section 1.8,
  measured on the file. The last column counts the rows where the engine formula gives more than
  the listed value.
* **US customary against SI:** in the copy read, every column agrees within the rounding of both
  blocks on every row, except one plastic modulus of one shape. The units and multipliers of
  section 2 are therefore the ones the file uses.

**Against the AISC Design Examples.** Every section value that the cases of the AISC Design
Examples v16.0 stored in `tests/design_examples/` print for a named shape — areas, dimensions,
radii, moduli, inertias, J, r_ts, h_o, the width-to-thickness ratios and the design wall thickness
— is equal to the value the reader returns for that shape and column
(`tests/test_shapes_database.py`; more than a hundred values of more than twenty shapes, compared
when the database is present). The database and the Design Examples are two listings by the same
publisher, so this shows that the reader takes each quantity from the right column and that the
supplied copy carries the values the examples use; it is not an independent derivation of them.

To see which rows are outside: `python3 tools/build_shapes_evidence.py --list` prints their
designations to the terminal.

## 7. Without the database

* A model that names a shape is refused by `benchfea validate`, `run` and `design` with the problem
  code `section.shapes-db` and a hint that names `data/user/aisc-shapes-database-v16.0.xlsx` and
  the environment variable `BENCHFEA_SHAPES_DB`.
* The examples of `examples/` other than `examples/with-shapes-database/`, the dataset in `data/`
  and the generated models use no shape name and do not need the file.
* **42 verification problems do need it**: the 32 problems of `verification/problems/aisc-commentary/`
  and the 10 of `verification/problems/aisc-de/` name their shapes (`model.template.json`).
  `benchfea verify --all` reports them as `NOT RUN` — neither passed nor failed, the exit code is
  not affected — and runs the other 131 problems.
* The tests that need the file are skipped with the reason: `tests/test_shapes_database.py`,
  `tests/test_design_endtoend.py` (the AISC Design Examples with the member given by its shape
  name), `tests/test_verify_shapes_problems.py`, and the tests of the optional example of
  `examples/with-shapes-database/`. The tests of the reader itself (`tests/test_shapes_reader.py`)
  use a made-up file and always run.
* The tier-F registry is stored and is read without the file, but the Design Examples side of four
  of its clause items (Eq. F2-7, Section F3.1, Eq. F6-2, Eq. G2-3) comes from the skipped tests and
  cannot be recomputed without the file ([VERIFICATION.md](VERIFICATION.md), tier F).
