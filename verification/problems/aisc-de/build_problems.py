#!/usr/bin/env python3
"""Writes the problem directories of verification/problems/aisc-de/.

Source: AISC, Companion to the AISC Steel Construction Manual, Volume 1: Design Examples, Version 16.0,
Examples C.1A, C.1B and C.1C (pp. C-2 to C-17): a single-storey moment frame (two W12x65 columns with
pinned bases, 20 ft high, and a W18x40 beam of 30 ft) that stabilises a "leaning" column, under the
maximum gravity combination with a notional (C.1A, C.1B) or additional lateral (C.1C) load.  The
examples give frame-level results of an analysis by unnamed software in their figures: first-order and
second-order drift, column top moments, base shears and vertical reactions, for LRFD and ASD.

Nothing of the source is reproduced; input data and the printed results are given with their location.

What the source gives and what it does not (see README.md):

given      geometry, loads, E (29,000 ksi is used in the examples' own evaluations), the shapes by name
           (W12x65 columns, W18x40 beam), W12x65: Ag = 19.1 in^2 and Ix = 533 in^4, W18x40: Ix = 612 in^4,
           the stiffness factor (0.8 in C.1A, 1.0 in C.1B/C.1C), the statement that the software accounts
           for P-Delta and P-delta;
NOT given  the area of the W18x40, the properties of the leaning column and of its link, whether the
           software includes axial and shear deformation, the shear areas, the shear modulus.

Model here: the two shapes BY NAME (sections of type "standard").  Their properties - A and I_x of both,
including the area of the W18x40 that the source does not print - come at run time from the user's own
copy of the AISC Shapes Database v16.0 (docs/SHAPES_DATABASE.md); no value of the database is written
here or in any file of this directory.  Each problem therefore holds a ``model.template.json`` (an input
file that names the shapes) instead of a ``model.json``; without the database the problem is reported as
"not run".  Axial deformation of columns and beam with the listed areas; link and leaning column axially
rigid (area 1e5 in^2; not given by the source).

SHEAR DEFORMATION IS INCLUDED - AN ASSUMPTION ACCEPTED BY THE PROJECT OWNER, NOT A STATEMENT OF THE SOURCE.
The source does not say that its software includes shear deformation and gives no shear area and no shear
modulus.  Without shear deformation the model is about 2 % stiffer than the source's printed first-order
results (README.md); with it the first-order results come to the printed numbers.  The project owner
therefore decided to accept shear deformation in these frames.  What is entered:

* shear area: the engine's labelled definition for a named I-shape, A_sy = d t_w (overall depth times web
  thickness, both from the user's shapes database, which lists no shear area);
* shear modulus: G = 11,200 ksi, the value AISC 360-22 states for steel (Section E4, definition under
  Eq. E4-7).  In Example C.1A, G is multiplied by 0.8 like E (AISC 360-22 Section C2.3(a): the factor 0.80
  is applied to all stiffnesses that are considered to contribute to the stability of the structure).

Every problem carries this in ``ownerAcceptedAssumptions`` of its problem.json (ASSUMPTIONS below), which
``benchfea verify`` and the verification report print with the outcome.  Because the assumption was
accepted BECAUSE it reproduces the first-order numbers, these problems are no independent confirmation of
the engine's shear deformation or of its shear-area definition.  (AISC 360-22 Section C2.1(a) requires
that an analysis for stability design "consider" shear deformations; its Commentary adds that "consider"
does not mean "include".  That is why the assumption is plausible; it does not make it a statement of the
example.)

The beam shortens, so the drifts at grid lines B and C differ slightly: the target "average of the drifts
at B and C" of the source is the horizontal displacement of the beam at midspan (the axial force of the
beam is constant, its axial displacement varies linearly, so the midspan value IS the average of the two
ends).  Plane problem: the out-of-plane DOFs of all nodes are held.

Status of a problem: active when every printed target passes at half a unit of its last printed digit on
this model, otherwise quarantined with the measured diagnosis of quarantine.py.  Nothing is tuned.

ASD: the source analyses at 1.6 times the ASD loads and prints reactions and moments divided by 1.6 and
the drift undivided; the targets are 1.6 x the printed reactions and moments (C.1A, C.1B).  In C.1C the
ASD loads are not multiplied.

Run:  python3 verification/problems/aisc-de/build_problems.py
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from v2b_common import Library, P, model, reac, station, sup  # noqa: E402
from quarantine import QUARANTINE  # noqa: E402

WORK = ("American Institute of Steel Construction, Companion to the AISC Steel Construction Manual, Volume 1: "
        "Design Examples")
NOTES = ("input data and targets read on the cited pages and figures; nothing of the source is reproduced. The "
         "source's results are output of unnamed analysis software; the area of the W18x40 (taken here from the "
         "user's AISC Shapes Database v16.0 at run time, by the name of the shape), the leaning column and link "
         "properties and the treatment of axial and shear deformation are not stated (see analysis and "
         "ownerAcceptedAssumptions)")
H, SPAN, E = 240.0, 360.0, 29000.0
G_STEEL = 11200.0                 # ksi; AISC 360-22 Section E4 (definition of G under Eq. E4-7)
#: problem.json "ownerAcceptedAssumptions" of every problem of this directory
ASSUMPTIONS = [
    "Shear deformation of the two columns and of the beam is included in the model. The source does not state "
    "that its analysis software includes shear deformation, and it gives no shear area and no shear modulus. "
    "Entered here: shear area A_sy = d t_w (overall depth times web thickness of the named shape, from the user's "
    "shapes database; the engine's labelled definition, the database lists no shear area) and G = 11,200 ksi "
    "(the value AISC 360-22 Section E4 states for steel), multiplied by the same stiffness factor as E.",
    "The project owner accepted this assumption because it brings the first-order results of the model to the "
    "source's printed numbers (without shear deformation the first-order drift is 1.8 % to 2.2 % smaller than "
    "printed). The problem therefore reproduces the source ON this assumption; it is NOT an independent "
    "confirmation of the engine's shear deformation or of the shear-area definition d t_w.",
]
A_RIGID = 1.0e5

# example -> case -> data.  w kip/ft, P kips (column loads), lean kips, N kip (lateral);
# results: drift in., (moment kip-ft, base shear kips, vertical kips) for column B and column C
DATA = {
    "c1a": {"title": "Example C.1A (direct analysis method)", "pages": "pp. C-2 to C-6", "k": 0.8, "lean": True,
            "lrfd": {"w": "2.40", "P": "36.0", "lean": "144", "N": "0.576", "div": 1.0,
                     "first": ("0.181", ("113", "5.64", "71.6"), ("124", "6.21", "72.4")),
                     "second": ("0.290", ("109", "5.52", "71.4"), ("127", "6.26", "72.6"))},
            "asd": {"w": "2.56", "P": "38.4", "lean": "154", "N": "0.614", "div": 1.6,
                    "first": ("0.193", ("75.2", "3.76", "47.7"), ("82.8", "4.14", "48.3")),
                    "second": ("0.321", ("72.2", "3.68", "47.6"), ("84.8", "4.18", "48.4"))},
            "figs": {"first": "Fig. C.1A-3", "second": "Fig. C.1A-4"}},
    "c1b": {"title": "Example C.1B (effective length method)", "pages": "pp. C-7 to C-12", "k": 1.0, "lean": True,
            "lrfd": {"w": "2.40", "P": "36.0", "lean": "144", "N": "0.576", "div": 1.0,
                     "first": ("0.145", ("113", "5.64", "71.6"), ("124", "6.21", "72.4")),
                     "second": ("0.204", ("110", "5.56", "71.5"), ("126", "6.24", "72.5"))},
            "asd": {"w": "2.56", "P": "38.4", "lean": "154", "N": "0.614", "div": 1.6,
                    "first": ("0.155", ("75.2", "3.76", "47.7"), ("82.8", "4.14", "48.3")),
                    "second": ("0.223", ("73.1", "3.70", "47.6"), ("84.1", "4.16", "48.4"))},
            "figs": {"first": "Fig. C.1B-3", "second": "Fig. C-1B-4 (as captioned)"}},
    "c1c": {"title": "Example C.1C (first-order analysis method)", "pages": "pp. C-13 to C-17", "k": 1.0,
            "lean": False,
            "lrfd": {"w": "2.40", "P": "36.0", "N": "1.21", "div": 1.0,
                     "first": ("0.304", ("106", "5.32", "71.2"), ("131", "6.53", "72.8"))},
            "asd": {"w": "1.60", "P": "24.0", "N": "0.806", "div": 1.0,
                    "first": ("0.203", ("70.9", "3.55", "47.5"), ("87.1", "4.35", "48.5"))},
            "figs": {"first": "Fig. C.1C-3"}},
}


def frame_model(ex, case, order):
    d = DATA[ex][case]
    k = DATA[ex]["k"]
    nodes = {"B0": (0, 0), "B1": (0, H), "C0": (SPAN, 0), "C1": (SPAN, H)}
    plane = ("uz", "rx", "ry")
    supports = {"B0": sup("ux", "uy", *plane), "C0": sup("ux", "uy", *plane), "B1": sup(*plane), "C1": sup(*plane)}
    sections = {"col": {"type": "standard", "shape": "W12X65",
                        "description": "column shape named by the source; properties from the user's shapes "
                                       "database at run time (the source prints Ag = 19.1 in^2, Ix = 533 in^4)"},
                "beam": {"type": "standard", "shape": "W18X40",
                         "description": "beam shape named by the source; properties from the user's shapes "
                                        "database at run time (the source prints Ix = 612 in^4 and no area)"}}
    members = {"colB": {"i": "B0", "j": "B1", "section": "col", "material": "M"},
               "colC": {"i": "C0", "j": "C1", "section": "col", "material": "M"},
               "beam": {"i": "B1", "j": "C1", "section": "beam", "material": "M"}}
    loads = [{"type": "memberDistributed", "member": "beam", "direction": "Y", "w1": -float(d["w"]) / 12.0},
             {"type": "nodal", "node": "B1", "Fy": -float(d["P"]), "Fx": float(d["N"])},
             {"type": "nodal", "node": "C1", "Fy": -float(d["P"])}]
    if DATA[ex]["lean"]:
        nodes.update({"L0": (2 * SPAN, 0), "L1": (2 * SPAN, H)})
        supports.update({"L0": sup("ux", "uy", "uz"), "L1": sup("uz")})
        sections["rigid"] = {"type": "properties", "description": "leaning column and link: properties not given by "
                                                                  "the source; axially rigid pin-ended bars",
                             "A": A_RIGID, "Iz": 1.0e5, "Iy": 1.0e5, "J": 1.0}
        members["lean"] = {"type": "truss", "i": "L0", "j": "L1", "section": "rigid", "material": "M"}
        members["link"] = {"type": "truss", "i": "C1", "j": "L1", "section": "rigid", "material": "M"}
        loads.append({"type": "nodal", "node": "L1", "Fy": -float(d["lean"])})
    return model("", ("kip", "in"), "Y", nodes, supports,
                 {"M": {"E": k * E, "G": k * G_STEEL,
                        "description": (f"E = {k:g} x 29,000 ksi, G = {k:g} x 11,200 ksi (AISC 360-22 Section C2.3 "
                                        "stiffness reduction on all stiffnesses, tau_b = 1)" if k != 1.0 else
                                        "E = 29,000 ksi; G = 11,200 ksi (AISC 360-22 Section E4)")
                        + "; G matters only through the shear deformation, an owner-accepted assumption that the "
                          "source does not state"}},
                 sections, members, {"L": {"loads": loads}},
                 {"C": {"factors": {"L": 1.0}, "analysisType": "firstOrder" if order == "first" else "secondOrder"}},
                 analysis={"shearDeformation": True, "resultStations": 3})


def targets(ex, case, order):
    d = DATA[ex][case]
    drift, colb, colc = d[order]
    f = d["div"]
    asd = " (ASD: the source prints the value divided by 1.6; the analysis is at 1.6 x the ASD loads)" if f != 1 else ""
    out = [P(drift, station("beam", "ux", rel=0.5), "in",
             note="drift = average of the drifts at grid lines B and C in the source; here the axial displacement "
                  "of the beam at midspan, which is that average (constant axial force in the beam)"
             + (" (ASD: printed 'prior to dividing by 1.6')" if f != 1 else ""),
             signnote="the lateral load acts along +X; drift +X (beam local x = global X)")]
    for name, node, (mom, shear, vert), ssign in (("colB", "B0", colb, 1.0), ("colC", "C0", colc, -1.0)):
        out.append(P(mom, station(name, "Mz", rel=1.0), "kip in", factor=12.0 * f, sign=ssign,
                     note="column moment at the beam, printed in kip-ft" + asd,
                     signnote="magnitude in the source's figure; in the engine's convention (column local x upward, "
                              "local y = global +X, local z = -Z) the top moment Mz is positive in column B and "
                              "negative in column C"))
        out.append(P(shear, reac(node, "Fx"), "kip", factor=f, sign=ssign, note="horizontal base reaction" + asd,
                     signnote="the source's arrows: toward +X at column B, toward -X at column C (force by the "
                              "support on the structure)"))
        out.append(P(vert, reac(node, "Fy"), "kip", factor=f, note="vertical base reaction" + asd,
                     signnote="upward"))
    return out


def build(lib):
    for ex, X in DATA.items():
        for case in ("lrfd", "asd"):
            d = X[case]
            for order in ("first", "second"):
                if order not in d:
                    continue
                pid = f"{ex}-{order}-order-{case}"
                loadtxt = (f"beam load {d['w']} kip/ft, {d['P']} kips on each frame column"
                           + (f", {d['lean']} kips on the leaning column" if X["lean"] else "")
                           + f", lateral load {d['N']} kip at the top of column B toward column C")
                analysis = (
                    f"{X['title']}, {case.upper()}: columns B and C W12x65, 20 ft, pinned bases; beam W18x40, 30 ft, "
                    "rigidly connected; both shapes by name, with A and Ix from the user's AISC Shapes Database v16.0 "
                    "at run time (the source prints Ag = 19.1 in^2 and Ix = 533 in^4 of the W12x65 and Ix = 612 in^4 "
                    "of the W18x40, and no area of the W18x40); " + ("a pin-ended leaning column linked to column C by a pin-ended bar at roof level "
                                     "(30 ft to the right; the distance does not matter for rigid bars); "
                                     if X["lean"] else "no leaning column in the model of this example; ")
                    + f"E = 29,000 ksi x {X['k']:g}, G = 11,200 ksi x {X['k']:g}. Loads: {loadtxt}. "
                    + ("First-order analysis. " if order == "first" else
                       "Second-order analysis (the engine's members carry the exact stability functions: P-Delta and "
                       "P-delta). ")
                    + "Plane frame in the global X-Y plane (Y vertical), out-of-plane DOFs of all nodes held (the "
                      "source's analysis is plane). NOT given by the source and chosen here: link and leaning column "
                      "axially rigid (A = 1e5 in^2). NOT stated by the source and accepted by the project owner: "
                      "shear deformation of columns and beam, with A_sy = d t_w and G as above (see "
                      "ownerAcceptedAssumptions; without it the model is about 2 % stiffer than the printed "
                      "first-order results). The source's results are output of unnamed software.")
                lib.add(pid, f"AISC Design Example {ex[:2].upper()}.{ex[2:].upper()}: {order}-order frame results, "
                             f"{case.upper()}",
                        {"work": WORK, "edition": "Version 16.0 (2023)",
                         "location": f"{X['title'].split(' (')[0]}, {X['figs'][order]}, {case.upper()} column",
                         "pages": X["pages"], "notes": NOTES},
                        analysis, frame_model(ex, case, order), targets(ex, case, order),
                        diagnosis=QUARANTINE.get(pid), shapes_database=True, assumptions=ASSUMPTIONS,
                        limits="Requires the user's AISC Shapes Database v16.0 (the source names the shapes and does "
                               "not print every property); without it the problem is not run. The model includes "
                               "shear deformation, which the source does not state: an assumption accepted by the "
                               "project owner because it reproduces the first-order results, so this problem does "
                               "not confirm the engine's shear deformation or shear-area definition independently. "
                               "The source does not state the leaning column / link properties either; see README.md "
                               "for the measured influence of the choices made here.")
    unknown = set(QUARANTINE) - set(lib.problems)
    if unknown:
        raise SystemExit("quarantine.py names unknown problems: " + ", ".join(sorted(unknown)))


def main():
    lib = Library(HERE, "aisc-de")
    build(lib)
    lib.write()


if __name__ == "__main__":
    main()
