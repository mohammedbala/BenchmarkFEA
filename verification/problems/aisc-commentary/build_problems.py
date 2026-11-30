#!/usr/bin/env python3
"""Writes the problem directories of verification/problems/aisc-commentary/.

Source: ANSI/AISC 360-22, Specification for Structural Steel Buildings, Commentary to Section C2.1,
benchmark problems Case 1 (Fig. C-C2.2) and Case 2 (Fig. C-C2.3), p. 16.1-337.  Nothing of the source is
reproduced: the input data that define the two problems and the tabulated target numbers are given with
their location, in this project's own words.

Section properties.  The figures name the shape (W14x48 / W360x72, major-axis bending) and E, but give no
I_x, A, shear area or G.  The shape is therefore given BY NAME (section of type "standard"), and its
properties come at run time from the user's own copy of the AISC Shapes Database v16.0
(docs/SHAPES_DATABASE.md; reference R13).  No value of the database is written here or in any file of
this directory: each problem holds a ``model.template.json`` (an input file that names the shape) instead
of a ``model.json``, the engine completes it with the database when the problem is run, and without the
database the problem is reported as "not run" - neither passed nor failed.

* A, I_x (and I_y, J, which do not enter the targets): the listed values of the US customary block of
  the database, for the US table under the name W14X48 and for the SI table under the metric label
  W360X72 of the same row (the reader converts the US customary values with the exact inch; the
  separately rounded SI block of the database is not a source of numbers, docs/SHAPES_DATABASE.md 2).
* shear area: NOT in the database and NOT stated by the Commentary.  The rows "with shear deformation"
  use the engine's labelled definition for a named I-shape, A_sy = d t_w (overall depth times web
  thickness, both listed), which the results report under ``defaultsUsed``.  Which shear area the
  Commentary used is an open question (README.md); the difference it makes is inside the Commentary's
  tolerance, see the limits note of those problems.
* G: not stated by the Commentary for these problems.  The Specification's value for steel is used,
  G = 11,200 ksi (77 200 MPa) (AISC 360-22, Section E4, definition under Eq. E4-7).
* The benchmark is a plane problem (bending about the major axis).  The out-of-plane DOFs (uy, rx, rz)
  of both nodes are held; without that the listed minor-axis inertia would let the member of Case 1
  buckle out of plane below the largest axial load of the table.

Until the database was supplied these problems used an I_x CALIBRATED on the Commentary's own P = 0
deflection of Case 2 and a shear flexibility calibrated on the difference of the P = 0 deflections with
and without shear deformation, so that 6 of the 64 targets were reproduced by construction.  Nothing is
calibrated any more: every target, the P = 0 ones included, is a comparison.
(tests/test_second_order_aisc_benchmarks.py keeps the calibrated variant: it needs no database.)

Tolerance: the Commentary's own acceptance criterion on the same page: moments within 3 %, deflections
within 5 %.  The US and the SI tables are independently rounded and are separate problems; so is every
axial load level (one problem per level: 2 cases x 2 tables x with / without shear x 4 levels = 32),
so that a level that cannot be published (quarantine.py) does not take the others with it.

Run:  python3 verification/problems/aisc-commentary/build_problems.py
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from v2b_common import Library, S, disp, model, station  # noqa: E402
from quarantine import QUARANTINE  # noqa: E402

SOURCE = {"work": "ANSI/AISC 360-22, Specification for Structural Steel Buildings (American Institute of Steel "
                  "Construction), Commentary",
          "edition": "August 1, 2022",
          "pages": "p. 16.1-337 (text p. 16.1-336 to 16.1-337)",
          "notes": "input data and targets read on the cited page; nothing of the source is reproduced. The source "
                   "names the shape (W14x48 / W360x72) and gives no section property: the model names the shape "
                   "and takes A and I_x from the user's copy of the AISC Shapes Database v16.0 at run time (no "
                   "value of the database is stored here). Shear area and G are not stated by the source (see "
                   "analysis and README.md)"}
CRITERION = ("acceptance criterion stated by the source on the same page (AISC 360-22 Commentary C2.1, p. 16.1-337): "
             "moments within 3 %, deflections within 5 %; value printed to 3 significant figures")

# axial load levels and (value with shear deformation, value without) as printed in the two figures
TABLES = {
    "us": {"units": ("kip", "in"), "E": 29000.0, "L": 28.0 * 12.0, "w": 0.200 / 12.0, "H": 1.0, "kM": 1.0, "kP": 1.0,
           "uM": "kip in", "uD": "in", "text": "US customary table: E = 29,000 ksi, L = 28.0 ft = 336 in, ",
           "loads": {1: "0.200 kip/ft", 2: "1.0 kip"},
           1: {"P": ["0", "150", "300", "450"],
               "M": [("235", "235"), ("270", "269"), ("316", "313"), ("380", "375")],
               "D": [("0.202", "0.197"), ("0.230", "0.224"), ("0.269", "0.261"), ("0.322", "0.311")]},
           2: {"P": ["0", "100", "150", "200"],
               "M": [("336", "336"), ("470", "469"), ("601", "598"), ("856", "848")],
               "D": [("0.907", "0.901"), ("1.34", "1.33"), ("1.77", "1.75"), ("2.60", "2.56")]}},
    "si": {"units": ("N", "mm"), "E": 200000.0, "L": 8530.0, "w": 2.92, "H": 4450.0, "kM": 1.0e6, "kP": 1.0e3,
           "uM": "N mm", "uD": "mm", "text": "SI table: E = 200 000 MPa, L = 8.53 m, ",
           "loads": {1: "2.92 kN/m", 2: "4.45 kN"},
           1: {"P": ["0", "667", "1330", "2000"],
               "M": [("26.6", "26.6"), ("30.5", "30.4"), ("35.7", "35.4"), ("42.9", "42.4")],
               "D": [("5.13", "5.00"), ("5.84", "5.69"), ("6.83", "6.63"), ("8.18", "7.90")]},
           2: {"P": ["0", "445", "667", "890"],
               "M": [("38.0", "38.0"), ("53.1", "53.0"), ("67.9", "67.6"), ("96.7", "95.8")],
               "D": [("23.0", "22.9"), ("34.0", "33.8"), ("45.0", "44.5"), ("66.0", "65.0")]}},
}


SHAPE = {"us": "W14X48", "si": "W360X72"}      # the names in the source's figures (US and metric label)
G_STEEL = {"us": 11200.0, "si": 77200.0}       # AISC 360-22 Section E4 (definition of G), ksi and MPa
OUT_OF_PLANE = {"uy": "fixed", "rx": "fixed", "rz": "fixed"}


def build(lib):
    for key, t in TABLES.items():
        for case in (1, 2):
            for shear in (False, True):
                L, E = t["L"], t["E"]
                G = G_STEEL[key]
                sec = {"type": "standard", "shape": SHAPE[key],
                       "description": "the shape named by the source; properties from the user's shapes database "
                                      "at run time (model.template.json)"}
                if case == 1:
                    supports = {"a": {"dofs": {"ux": "fixed", "uz": "fixed", **OUT_OF_PLANE}},
                                "b": {"dofs": {"ux": "fixed", **OUT_OF_PLANE}}}
                    lcs = {"T": {"loads": [{"type": "memberDistributed", "member": "m", "direction": "X",
                                            "w1": t["w"]}]}}
                else:
                    supports = {"a": {"type": "fixed"}, "b": {"dofs": dict(OUT_OF_PLANE)}}
                    lcs = {"T": {"loads": [{"type": "nodal", "node": "b", "Fx": t["H"]}]}}
                lcs["P"] = {"loads": [{"type": "nodal", "node": "b", "Fz": -t["kP"]}]}
                for k, p in enumerate(t[case]["P"]):
                    f = {"T": 1.0}
                    if float(p) != 0.0:
                        f["P"] = float(p)
                    combos = {"C": {"factors": f, "analysisType": "secondOrder"}}
                    m_ref, d_ref = t[case]["M"][k][0 if shear else 1], t[case]["D"][k][0 if shear else 1]
                    msign = ("magnitude in the source; in the engine's convention (member local x upward, local y = "
                             "global +X, loads along +X) the midspan moment Mz of Case 1 is negative and the base "
                             "moment of Case 2 positive")
                    note = ""
                    if case == 1:
                        targets = [S(m_ref, 0.03, CRITERION, station("m", "Mz", rel=0.5), t["uM"], sign=-1.0,
                                     factor=t["kM"], signnote=msign),
                                   S(d_ref, 0.05, CRITERION, station("m", "uy", rel=0.5), t["uD"], note=note,
                                     signnote="magnitude in the source; the load acts along +X, deflection +X "
                                              "(local y)")]
                    else:
                        targets = [S(m_ref, 0.03, CRITERION, station("m", "Mz", rel=0.0), t["uM"], factor=t["kM"],
                                     signnote=msign),
                                   S(d_ref, 0.05, CRITERION, disp("b", "ux"), t["uD"], note=note,
                                     signnote="magnitude in the source; the load acts along +X, deflection +X")]
                    an = {"shearDeformation": shear, "resultStations": 3}
                    mdl = model("", t["units"], "Z", {"a": (0, 0, 0), "b": (0, 0, L)}, supports,
                                {"M": {"E": E, "G": G}}, {"S": sec},
                                {"m": {"i": "a", "j": "b", "section": "S", "material": "M"}}, lcs, combos, analysis=an)
                    what = ("simply supported beam-column (pin at the bottom, lateral roller at the loaded top) under "
                            f"a uniform transverse load of {t['loads'][1]} and the axial compression P; targets: "
                            "moment and deflection at midspan" if case == 1 else
                            f"fixed-base cantilever under a lateral load of {t['loads'][2]} and the axial "
                            "compression P at the top; targets: moment at the base and lateral deflection of the top")
                    analysis = (f"Case {case} of the source: {what}. Axial load level P = {p} x {t['kP']:g} "
                                f"{t['units'][0]} (load case P holds the unit axial load, the combination factor is "
                                "the level). " + t["text"] +
                                f"Section: {SHAPE[key]} by name; A, I_x from the user's AISC Shapes Database "
                                "v16.0 at run time. "
                                + (f"Shear deformation included (the source's unbracketed values) with G = {G:g} "
                                   "(AISC 360-22 Section E4; not stated by the source for this problem) and the "
                                   "engine's shear area of a named I-shape, A_sy = d t_w (not in the database, not "
                                   "stated by the source). " if shear else
                                   "Shear deformation excluded (the source's values in brackets). ") +
                                "Member vertical along global Z, bending in the X-Z plane about local z (the "
                                "major axis of the shape); plane problem: uy, rx, rz of both nodes are held. "
                                "Second-order analysis; the engine's member carries the exact "
                                "stability functions, so one member is the exact solution of the second-order theory. "
                                "The support idealisation is read from the source's sketch.")
                    pid = f"case-{case}-{key}-{'with' if shear else 'without'}-shear-p{p}"
                    lib.add(pid,
                            f"AISC benchmark Case {case} ({'P-delta only' if case == 1 else 'P-Delta and P-delta'}), "
                            f"{key.upper()} table, {'with' if shear else 'without'} shear deformation, P = {p}",
                            dict(SOURCE, location=f"Commentary Section C2.1, Fig. C-C2.{case + 1} (benchmark problem "
                                                  f"Case {case}), {'US customary' if key == 'us' else 'SI'} table, "
                                                  f"column P = {p}, "
                                                  + ("unbracketed values" if shear else "values in brackets")),
                            analysis, mdl, targets, diagnosis=QUARANTINE.get(pid),
                            shapes_database=True,
                            limits="Requires the user's AISC Shapes Database v16.0 (the source names the shape and "
                                   "gives no property); without it the problem is not run."
                                   + (" It does NOT test shear deformation: the source's acceptance tolerance (3 % on "
                                      "moments, 5 % on deflections) is wider than the whole effect of shear "
                                      "deformation in its tables (at most 1.3 % on a moment and 3.5 % on a "
                                      "deflection between the bracketed and unbracketed values), so these targets "
                                      "would also be met without shear deformation. The shear area (the engine's "
                                      "d t_w) and G are not stated by the source."
                                      if shear else ""))
    unknown = set(QUARANTINE) - set(lib.problems)
    if unknown:
        raise SystemExit("quarantine.py names unknown problems: " + ", ".join(sorted(unknown)))


def main():
    lib = Library(HERE, "aisc-commentary")
    build(lib)
    lib.write()


if __name__ == "__main__":
    main()
