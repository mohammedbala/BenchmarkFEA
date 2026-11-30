# Optional example: sections given by standard shape name

`named_shapes_frame.json` is a braced bay — a W-shape column, a square HSS column, a W-shape beam
and two tension-only pipe braces — in which every section is a name:

```json
"sections": {
  "column-W": {"type": "standard", "shape": "W10X49"},
  "column-HSS": {"type": "standard", "shape": "HSS8X8X3/8"},
  "beam": {"type": "standard", "shape": "w18x40"},
  "brace": {"type": "standard", "shape": "Pipe3STD"}
}
```

**This file needs the AISC Shapes Database v16.0, which is not in this repository.** You obtain it
from AISC and put it at `data/user/aisc-shapes-database-v16.0.xlsx`
([../../data/user/README.md](../../data/user/README.md)). Without it the commands below refuse the
file and say where the database goes; nothing else in the repository depends on it.

```
benchfea validate examples/with-shapes-database/named_shapes_frame.json
benchfea run      examples/with-shapes-database/named_shapes_frame.json -o out/named.results.json
benchfea design   examples/with-shapes-database/named_shapes_frame.json -o out/named.design.json
```

Points worth noticing:

* Names are matched without regard to letter case (`w18x40`).
* The section properties are the values listed in the database. In the design output every such
  input carries the source `section:<id> = <label>; tabulated: AISC Shapes Database v16.0
  (user-supplied file), US customary block` — for the beam, among others, the listed r_ts and h_o
  of the lateral-torsional buckling check and the listed b_f/2t_f and h/t_w.
* The shear areas are not in the database. They are listed in `defaultsUsed` of the results file
  as "not in the shapes database".
* The gravity combination contains a small lateral load, because tension-only bracing carries
  nothing under pure gravity and the frame would otherwise be a mechanism.

No result of this example is stored in the repository, because its numbers follow from the
database. `tests/test_shapes_database.py` runs it when the database is present and compares the
design inputs with the file. What the engine does with a named shape is described in
[../../docs/SHAPES_DATABASE.md](../../docs/SHAPES_DATABASE.md).
