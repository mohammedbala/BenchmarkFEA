# Limits

This file says what the software does **not** do and what it must not be used for. It is written
for a practising structural engineer. Each limit is followed by the place where the behaviour is
defined (a source file or a document of this repository), so that it can be checked.

**Read this first.**

* The results are the output of software that has passed the tests listed in
  [docs/VERIFICATION.md](docs/VERIFICATION.md). They are not a substitute for an engineer's own
  checking of the model, the loads, the results and the design.
* Nothing here is certified, approved or reviewed by anyone. "Verified" in this repository has one
  meaning only: *the result passed the verification tiers listed in its record, at the tolerances
  stated in that record.* It is a statement that several computations agree. It says nothing about
  whether the model represents a real structure or whether a design is adequate.
* The software was written for a benchmark of structural-modelling agents. It is not a design
  office tool, it has no user base behind it, and it has not been used on a real project.
* When the engine cannot do something it is meant to refuse or to report "not checked", never to
  guess. If you find a case where it silently does something else, that is a defect.

Terms used below, in one line each:

* *First-order analysis*: equilibrium is written on the undeformed structure (ordinary linear
  frame analysis).
* *Second-order analysis*: the axial forces act on the deformed structure, so a compressed column
  that sways or bows gets additional moments (P-Δ = effect of joint sway, P-δ = effect of the
  member's own curvature).
* *Buckling factor*: the multiple of the applied loads at which the elastic structure loses
  stiffness.
* *Mechanism*: a structure, or part of one, that can move without any member resisting.
* *Release*: a member end connection that does not transmit one of the six force components
  (a hinge releases a moment).
* *Rigid offset*: a rigid arm between a node and the start of the flexible member.
* *Rigid link / rigid diaphragm*: a rule that makes nodes move together as a rigid body
  (all six movements, or only the movements in a floor plane).
* *Station*: a point along a member at which forces and displacements are reported.
* *Tier*: one kind of verification check (A to F; section 4).

---

## 1. Analysis

### 1.1 What is analysed

The engine analyses three-dimensional frames of **straight, prismatic, linear elastic** members
with six movements per node, under static loads. Everything else in this section is a limit of
that.

| Not done | What happens instead | Defined in |
|---|---|---|
| Material nonlinearity (yielding, plastic hinges, cracking, nonlinear springs) | not available; the material is elastic at any stress | `docs/THEORY.md` 1, 16 |
| Large displacements, large rotations, snap-through, cable behaviour | not available; see 1.2 | `docs/THEORY.md` 10.1, 16 |
| Dynamics: natural frequencies, response spectrum, time history, seismic analysis | not available | no such analysis type in `src/benchfea/schema/` |
| Plates, shells, walls, slabs, solids | not available; line members only | `docs/ARCHITECTURE.md` "Input format decisions" |
| Tapered, haunched or curved members | not available; a curved member must be approximated by straight pieces, and the error of that is yours to judge | `docs/ARCHITECTURE.md` "Known limits of this layer" |
| Warping torsion (the extra torsional stiffness of an I-section whose flanges cannot warp) | off unless the file asks for it: by default torsion is uniform (St. Venant) torsion with the constant J only. With `analysis.torsion: "warping"` (input format 1.1) it is included for doubly symmetric I-shapes, within the limits of 1.9 | `docs/THEORY.md` 1.1, 18 |
| Temperature loads, shrinkage, lack of fit, prestress, any initial strain | not in the input format; a temperature load is refused by validation (`schema.enum`) | `src/benchfea/schema/` |
| Distributed bending moments along a member; loads applied on a rigid offset | not in the input format (a distributed torque about the member axis is: load `memberTorque`, format 1.1) | `docs/ARCHITECTURE.md` "Known limits of this layer" |
| Supports inclined to the global axes | not available; supports and support springs act along the global X, Y, Z axes only | `docs/CONVENTIONS.md` 5 |
| General linear constraints (for example "these two rotations are equal and opposite") | not available; only rigid links and rigid diaphragms, and a slave of one constraint cannot be the master of another | `docs/THEORY.md` 4; codes `constraint.*` in `docs/ARCHITECTURE.md` |
| Elastic foundation along a member, soil | not available; only springs at nodes | `src/benchfea/schema/` |
| Moving loads, influence lines, pattern loading, automatic load combinations of a loading code | not available; you write the load cases and the factored combinations | `src/benchfea/schema/` |
| Construction stages, creep | not available | — |
| Self weight of rigid offsets | not included; self weight acts on the flexible length only | `docs/THEORY.md` 5.1 |

### 1.2 Second-order analysis is small-displacement theory

The second-order analysis includes the effect of member axial force on bending in both planes
(P-Δ and P-δ), in compression and in tension, with or without shear deformation. It is the theory
that AISC 360-22 Section C2.1 calls a second-order elastic analysis. It does **not** include:

* large rotations or the shortening of a member because it bends ("bowing");
* any effect of bending moments, shear forces or torque on the stiffness, or of axial force on
  torsion. **Lateral-torsional buckling, torsional buckling and flexural-torsional buckling are
  therefore not found by the second-order analysis or by the buckling analysis.** A beam that
  would buckle sideways is reported as stable by the analysis; that limit state exists only as a
  member check in the design module (section 3), and only for the shapes listed there.

Defined in: `docs/THEORY.md` 10.1 and 16.

Consequence measured in this project: published second-order results obtained with a
large-displacement program differ from this engine. On the six frames of the Ziemian & Ziemian
data set that were encoded, the largest difference between the engine and a published
second-order value is **0.3 % to 3.0 %** per problem (joint displacements and member moments,
relative to the largest target of the problem; `docs/VERIFICATION_REPORT.md`), while the engine
agrees with another small-displacement solver to between 3·10⁻⁵ and 3·10⁻⁴ on the five frames
compared. Those twelve problems are quarantined, not passed; one of them is refused by the engine
(1.4). Defined in: `verification/problems/ziemian/README.md`.

Other second-order limits:

* **Rigid links and rigid diaphragms carry no second-order effect.** The engine treats them as a
  linear rule between displacements. A real rigid floor that transmits forces while it twists adds
  a further term. On one test model (five columns under a rigid floor, strong twist) the two
  statements differ by 7.6 % in the largest displacement. The engine attaches a warning to such
  results. Do not rely on second-order results of a structure with leaning columns and significant
  floor torsion. Defined in: `docs/CROSSCHECK.md` 3.5; `docs/THEORY.md` 16.
* **Rigid offsets not along the member axis**: only the axial end force acts on the rotating arm;
  terms of the kind moment × rotation are left out. Defined in: `docs/THEORY.md` 10.7.
* **A release or spring in a transverse translation** (a sliding connection) is refused in a
  second-order or buckling analysis (`analysis.release-second-order`): the answer depends on how
  the connection is built, which the model does not say. Defined in:
  `src/benchfea/solve/nonlinear.py`.
* **Shear-deformable members** use one of two classical formulations (the "Engesser" form). The
  other ("Haringx") would give slightly different results; AISC 360-22 does not prescribe either.
  Defined in: `docs/THEORY.md` 10.2.
* **Loads beyond the elastic critical load are refused**, not solved
  (`stability.beyond-critical-load`); the message gives an approximate buckling factor. Defined
  in: `docs/THEORY.md` 12.
* **Convergence tolerance.** A `convergenceTolerance` below about 10⁻⁹ cannot be reached when the
  axial force varies along members (self weight of columns, axial line loads); the run is then slow
  and reported as not converged. Defined in: `docs/THEORY.md` 17.
* **Station forces in second order** (N, Vy, Vz) are components along the *undeformed* member axes.
  The shear normal to the deformed axis is a different number. The design checks use the values as
  reported. Defined in: `docs/THEORY.md` 10.8.

### 1.3 Buckling analysis

* It is a **linear** (eigenvalue) buckling analysis: the axial forces are those of a first-order
  analysis and are assumed to grow in proportion to the load factor. It is not a collapse load.
* It finds flexural (Euler-type) buckling of members and frames only — see 1.2 for what it cannot
  find.
* With tension-only or compression-only members, the set of slack members is frozen at the
  reference loads. With stiffness reduction, the reduced stiffness at the reference loads is used.
* Modes that share one buckling factor are not unique.

Defined in: `docs/THEORY.md` 11 and 16.

### 1.4 Truss-type members and pin-ended braces

A member of type `truss`, `tensionOnly` or `compressionOnly` carries axial force only.

* **In a second-order or buckling analysis such a member is a pin-ended strut with the Iy and Iz of
  its section.** If it is compressed beyond its own Euler load (π²EI/L²) the analysis is refused,
  and in a buckling analysis its own buckling appears as the lowest mode. A placeholder moment of
  inertia on a truss section therefore gives a refusal or a meaningless buckling factor. Example of
  the refusal, from an actual run of `benchfea run`:

  ```
  error [stability.beyond-critical-load] at /combinations/U: combination 'U': the load exceeds the
  elastic critical load ... the lowest buckling factor (0.0566077) is the own flexural buckling of
  truss-type member 'b': a truss-type member is analysed as a pin-ended strut with the Iy, Iz of
  its section (own Euler load pi^2 E I/L^2 = 3705.2 N, axial compression 65436 N ...)
  REFUSED, no results written
  ```

  A model that relies on a slender brace carrying compression beyond its Euler load (as some
  published models do, with a single brace element that cannot buckle) cannot be analysed.
  Defined in: `docs/THEORY.md` 10.6; `verification/problems/mgz/README.md` ("Axial-force member in
  a buckling analysis"); `verification/problems/ziemian/README.md` (frame 7).
* Loads applied along a truss-type member are carried to its ends as by a simply supported beam;
  a torque about its axis is refused (`load.torque-on-truss`). Defined in: `docs/THEORY.md` 1.5.
* A slack tension-only member still delivers its own weight to its end nodes, as a simply supported
  beam, without any second-order effect on that member. Defined in: `docs/THEORY.md` 13.
* A model in which idle one-sided members leave a mechanism (for example gravity load only on a
  pin-jointed panel with tension-only cross bracing) is refused (`stability.slack-mechanism`).
  When several such mechanisms exist the engine refuses rather than decide. Defined in:
  `docs/THEORY.md` 13.
* Tension-only members together with second-order analysis: an earlier build refused a braced
  frame at its own loads that has a buckling factor of 7.65; the present code analyses that case
  (`tests/test_solve_roundoff_scales.py`). Treat this combination with care and compare with a
  first-order run. Defined in: `src/benchfea/solve/nonlinear.py`.

### 1.5 Refusals that concern stable or nearly stable models

* **Badly conditioned models are refused as "ill-conditioned"**, even if they are stable. Measured:
  a member about 10⁸ times stiffer than its neighbours is refused; 10⁶ times is accepted. Very
  stiff "dummy" members are therefore not a way to model rigid parts; use rigid links, diaphragms
  or offsets. Stiffness contrasts beyond about 10¹⁰ cannot be told from a mechanism. Defined in:
  `docs/THEORY.md` 6 and 7 (`analysis.pivotTolerance`, default 10⁻¹⁰).
* **A rigid diaphragm whose slave nodes are not in the plane of the master node** is accepted by
  validation with a warning, but the result usually fails the engine's own moment-equilibrium check
  and is then refused. Keep the master in the plane of its slaves. Defined in: `docs/THEORY.md` 4;
  `docs/CROSSCHECK.md` 6.
* **Nodes without members, and the rotations of nodes joined only by truss-type members**, are
  taken out of the solution, reported as zero and listed in a warning. A load on one of them is
  refused as a mechanism. Defined in: `docs/THEORY.md` 6.
* **A load case in which every force is exactly zero** (a statically determinate frame under a
  support settlement moves as a rigid body) was refused by an earlier build because its
  equilibrium checks divided one rounding error by another. The present code analyses that case:
  the force scales of the checks have a round-off floor (`tests/test_solve_roundoff_scales.py`).
  Defined in: `docs/THEORY.md` 8.1.
* Member ends whose rigid offsets overlap, so that the flexible length is reversed, are accepted
  without a warning. Defined in: `docs/THEORY.md` 17.

### 1.6 What the engine's own checks do and do not catch

Every solution is checked for equilibrium, symmetry and energy balance before it is written
("invariants"); a failure refuses the results or flags them. Limits of these checks:

* They are relative: an error must exceed the tolerance (default 10⁻⁶) times the largest force
  (or force × size of the model, for moments) in the check. A small error in one small quantity is
  not caught.
* The engine's checks close at the member ends. Values at stations between the ends are checked
  only by the verification layer (tier D), not by every solve.

Defined in: `docs/THEORY.md` 8, 15, 17; `src/benchfea/verify/stations.py`.

### 1.7 Size and speed

All matrices are dense and the member loop is plain Python. The engine is meant for frames of up
to a few thousand degrees of freedom. Measured for this file on one processor core
(`OMP_NUM_THREADS=1`), regular three-dimensional moment frames with fixed bases, one combination:

| free degrees of freedom | members | first order | second order |
|---|---|---|---|
| 384 | 160 | 0.1 s | 0.4 s |
| 1 296 | 576 | 1.3 s | 3.2 s |
| 3 072 | 1 408 | 6.5 s | 19 s |
| 6 000 | 2 800 | 33 s, about 2.4 GB of memory | not measured |

* Memory grows with the square and time with the cube of the number of degrees of freedom. There
  is no sparse solver. Ten thousand degrees of freedom are not practical.
* Second-order analysis cuts members into pieces internally where the axial force is large or
  varies; models with heavy columns, self weight and one-sided braces take much longer than the
  table suggests (an 18-member frame with second order, tension-only braces, self weight and three
  buckling modes took about 15 s).
* A buckling analysis adds roughly 10 to 60 s or more on frames of the size the generators make.
* Above 1 200 free degrees of freedom the stability test uses an estimate of the smallest
  eigenvalue instead of the exact value.
* **Set `OMP_NUM_THREADS=1`.** With a multi-threaded linear algebra library the small dense
  matrices were measured two orders of magnitude slower in this project's environment.

Defined in: `src/benchfea/solve/system.py` (`EXACT_EIGEN_LIMIT`); `docs/THEORY.md` 16;
`docs/VERIFICATION.md` 6.

### 1.8 Section properties computed from dimensions are approximations

For sections given by dimensions (`I`, `box`, `pipe`, `rectangle`) the engine computes the
properties itself. The torsion constant of I-shapes and boxes, the warping constant of I-shapes
and every shear area are simple thin-wall formulas. Box sections have sharp corners. Fillets of
rolled shapes are included in the area only if the radius `r` is given. If a tabulated value
matters, give it with `overrides` or use a `properties` section. Defined in:
`src/benchfea/sections.py`.

Shear deformation is included only if `analysis.shearDeformation` is true and the section has a
shear area for that direction; otherwise it is silently absent for that direction (reported in
the list of defaults). Defined in: `docs/THEORY.md` 1.3.

---

### 1.9 Warping torsion (`analysis.torsion: "warping"`)

Warping torsion is an option of input format 1.1 and is **off by default**; with it off, every
result is the one of uniform torsion. With it on:

* **Which members.** Frame members with a doubly symmetric I-section (parametric `I`; database
  shapes W, M, S, HP) and members with a `properties` section that states Cw > 0. For a
  `properties` section the engine cannot know the shape: it assumes that the twist centre is the
  member axis, as it does for every section. **Channels and tees keep uniform torsion** even
  though they have a warping constant: their shear centre is not on the member axis, and that
  offset is ignored by the engine with either torsion theory. Closed sections and sections with
  Cw = 0 keep uniform torsion. The results say for every member which theory was used and why.
* **The joint rule decides the member torques, and it is a rule, not a model of the connection.**
  Warping is transmitted only between two collinear member ends of the same section and web plane
  (`"auto"`); at every other joint — a beam framing into a column, a change of section, members
  at an angle — an `"auto"` end is **free to warp**, as if the connection offered no warping
  restraint. Real connections lie between free and fixed, and the engine has no data to place
  them. State `"fixed"` or `"free"` yourself where you know the detail; the torque a member
  attracts in a frame can depend strongly on this choice. The resolved condition of every member
  end is listed in the results. Defined in: `docs/THEORY.md` 18.7.
* **A support restrains warping only when it says so** (`supports.<node>.warping: "fixed"`),
  whatever its six DOFs are: a `fixed` support fixes the twist, not the warping.
* **No partial warping restraint, no warping spring, no applied bimoment and no imposed warping**
  exist in the input format.
* **The section constant is thin-walled.** For a parametric I-shape Cw = tf·bf³·(d − tf)²/24
  (web and fillets ignored, 1.8); for a database shape the listed Cw is used.
* **Torsion stays first order.** In a second-order combination the bending is second order and
  the torsion is not: the axial force does not enter the torsion equation and bending moments do
  not couple with twist. Torsional, flexural-torsional and lateral-torsional buckling are not
  found by the second-order or the buckling analysis, with either torsion theory (1.2, 1.3).
  With stiffness reduction, E·Cw takes the factor 0.80 together with G·J, and no τ_b.
  Defined in: `docs/THEORY.md` 18.9.
* **Very short pieces.** For a member with both warping ends free and a torque applied inside
  it, the member torsion is computed by condensing the warping unknowns out of a beam-like
  matrix; the round-off of that step grows as 12/(kL)² (kL = L·√(GJ/ECw)). It is below 1e-9 for
  kL above 0.003, i.e. for any member longer than a few millimetres; shorter members with such a
  load are not refused. Defined in: `tests/test_torsion_member.py::test_condensed_limits`.
* **Stiffness contrast.** A short member whose warping is restrained (fixed, or continuous with a
  long member) is very stiff in torsion — of the order 3·E·Cw/L³ against G·J/L. Next to long
  members this adds to the stiffness contrast of the model, and the refusals of 1.5
  (`stability.mechanism` with the classification "ill-conditioned", or, in a second-order
  combination, `stability.beyond-critical-load`) can occur for models that uniform torsion still
  solves. Measured on one model (a 5 mm stub continuous with a 30 m member, second order, a load
  break 0.03 mm from the joint): refused with warping, solved with uniform torsion; with the load
  break 0.3 mm from the joint both are solved.
* **What the option does not add.** It adds analysis results (twist, rate of twist, bimoment,
  St. Venant and warping torque). Whether and how these enter design checks, and how results
  with warping are verified by the tiers of section 4, is stated in sections 3 and 4 and in
  `docs/VERIFICATION.md`; nothing in this subsection says that such results are verified.

## 2. Input format

Defined in: `src/benchfea/schema/` (JSON Schema), `docs/CONVENTIONS.md`,
`docs/ARCHITECTURE.md` "Input format decisions", `docs/FORMAT_VERSIONING.md`.

* **One format, version 1.0.0**, as JSON or the equivalent YAML. There is no import from or export
  to any commercial program, no IFC, no drawing exchange. No graphical interface.
* **Units**: force N, kN, lbf or kip; length mm, m, in or ft. Nothing else (no cm, no tonne). One
  unit system per file; every number in the file is in it, including moduli and unit weights.
* **Vertical axis** Y or Z only.
* **Loads**: nodal forces and moments, point forces and point moments on members, linearly varying
  line forces on members (full or partial length; global, local or projected), self weight,
  imposed support displacements. Nothing else (see 1.1).
* **Members**: `frame`, `truss`, `tensionOnly`, `compressionOnly`; one section and one material
  per member; releases per end and per local direction, fully released or with a spring; rigid end
  offsets.
* **Sections**: `I` (doubly symmetric), `box`, `pipe`, `rectangle`, `properties` (numbers only),
  `standard` (a shape name looked up in a database you supply — see 3.6). No channels, tees,
  angles, built-up or composite sections by dimension. A singly symmetric or unsymmetric section
  can be entered only as `properties`, the local axes are then assumed to be its principal axes, no
  distance between shear centre and centroid is modelled, and the design module will not check it.
* **A YAML file must mean exactly what its JSON form means.** Dates, octal or hexadecimal numbers,
  `1_000`, merge keys, duplicate keys and non-text keys are refused with line and column, because
  YAML would otherwise reinterpret them silently.
* **The format cannot say** whether an I-shape is rolled or welded, whether a box is a
  manufactured hollow section (HSS) or a welded box, what the corner radius of a hollow section
  is, or whether the wall thickness given is nominal or design thickness. The design module
  decides these from the kind of section and says so in every check (section 3.3).
* **Design data never change analysis results**: effective length factors, unbraced lengths, brace
  points, the design method. This is intended and tested; it also means that a brace point given
  as design data does **not** restrain the member in the analysis.
* **Notional loads** have no concept of a storey or a level; see 3.5.
* The number of result stations per member is 2 to 1001 (default 11). Two stations (the ends only)
  are allowed and make several design checks impossible; they are then reported as not checked.
* Additions to the output documents were made without changing the output format version 1.0.0
  (new keys only). Defined in: `docs/FORMAT_VERSIONING.md`.

---

## 3. Design checks

The design module checks steel **members** against ANSI/AISC 360-22. It checks nothing else.

### 3.1 The rule you must know

Every check has a status. A check the software could not make is `notChecked` (with the reason) or
`refused`. **A member with any applicable check that is not checked is `incomplete` — never
`pass`.** The four member results are, from best to worst:

| status | meaning |
|---|---|
| `pass` | every applicable limit state was checked and is satisfied |
| `conditional` | as `pass`, but under a stated condition — most often that the forces come from a first-order analysis, so second-order effects are not in them |
| `incomplete` | at least one applicable limit state was not checked; **the member is not shown to be adequate** |
| `fail` | at least one checked limit state is exceeded |

The command `benchfea design` returns exit code 4 for `fail` and for `incomplete`, 0 for `pass`
and `conditional`. Example from an actual run (a solid rectangular section, which is outside the
scope):

```
member  status         ratio  comb.     governing limit state [clause]
c       incomplete     0.000  U         tension: yielding in the gross section [AISC 360-22 D2(a) ...]
          not checked -- compression: flexural buckling about the major axis (x): notChecked:
          section 'col' (section type 'rectangle') is outside the implemented scope (doubly
          symmetric I-shapes, rectangular HSS / box sections, round HSS / pipe)
```

A ratio shown next to `incomplete` is the largest ratio among the checks that *were* made; it is
not the utilisation of the member. Defined in: `src/benchfea/design/__init__.py`;
`docs/ARCHITECTURE.md` "Contract for `benchfea.design`".

### 3.2 Code and shapes

* **One code: AISC 360-22**, LRFD or ASD. Any other code name gives a single `refused` check. No
  earlier AISC edition, no Eurocode, no other standard.
* **Shapes checked**: doubly symmetric I-shapes, rectangular hollow sections and welded boxes,
  round hollow sections and pipes. **Not checked** (compression, flexure and shear are
  `notChecked`; tension yielding is still checked because it needs only the area): channels, tees,
  angles, double angles, singly symmetric or unsymmetric shapes, solid bars and rectangles,
  sections given by `properties` only.

Defined in: `docs/ARCHITECTURE.md` "Known limits of the design checks".

### 3.3 What is implemented, by section of AISC 360-22

| Chapter | Implemented | Not implemented → the check is `notChecked`, or the quantity is an input |
|---|---|---|
| B | B3.1 (LRFD), B3.2 (ASD) with the printed safety factors; B4.1 classification for the shapes above (Table B4.1a Cases 1, 2, 5, 6, 8, 9; Table B4.1b Cases 10, 11, 13, 15, 17, 19, 20, 21) | B4.2: the 0.93 factor on the wall thickness of hollow sections is never applied — the thickness in the file is used as the design thickness. B4.3 net area: not computed |
| D | D2 yielding and rupture; D1 slenderness as an **advisory** note | D3: the shear lag factor U and the net area An are **inputs**; the defaults are An = Ag and U = 1.0 (reported as defaults), which is the unconservative end. D4–D6 (built-up members, pins, eyebars) |
| E | E3 flexural buckling about both axes; E4 torsional buckling of doubly symmetric members (Eq. E4-2); E7 slender elements; E2 slenderness as an **advisory** note | E4 for singly symmetric and unsymmetric members; bracing offset from the shear centre; E5 single angles; E6 built-up members; buckling stress from a buckling analysis; round sections with D/t ≥ 0.45E/Fy |
| F | F2, F3 (I-shapes, compact web, major axis); F6 (I-shapes, minor axis); F7 (rectangular hollow sections and boxes: yielding, flange and web local buckling, lateral-torsional buckling); F8 (round); Cb from Eq. F1-1 | **F4 and F5: I-shapes with noncompact or slender webs (typical plate girders)**; slender webs of boxes (Eq. F7-7); F9–F12; F13 (holes, proportions); load height (loads applied at the top flange); any shape not listed |
| G | G2.1 (webs of I-shapes without stiffeners), G4, G5, G6 | Transverse stiffeners and tension field action (G2.2, G2.3), G2.4, G3, G7, web openings; no interaction of shear in two directions |
| H | H1.1 and H1.2 (axial force with bending), evaluated along the member; **H3.1** (torsional strength of round and rectangular HSS) and **H3.2** (HSS: torsion neglected up to 20 % of the available torsional strength, else the interaction of Eq. H3-6) | H1.3, H2, H4; **H3.3: torsion in any member that is not an HSS (I-shapes, built-up boxes)** — see 3.4, with either torsion option of the analysis; rectangular HSS with h/t above 260 in torsion |
| L | deflection of a member relative to the line through its ends, against limits **you give** | AISC 360-22 sets no deflection limit; no drift check; members with a free end are `notChecked` |
| C, App. 7, App. 8 | the analysis options of C2 (second order, stiffness reduction of C2.3, notional loads of Eq. C2-1) are in the analysis; warnings about inconsistent settings | The amplifiers B1 and B2 of Appendix 8 are **never applied**. The effective length method of Appendix 7 is not automated: K factors are inputs and are never computed or changed |
| J, K | — | **No connection design of any kind**: bolts, welds, block shear, bearing, gussets, base plates, column web panel zones, concentrated forces on flanges and webs |
| I | — | No composite members |
| App. 1–6 | — | No inelastic design, ponding, fatigue, fire, evaluation of existing structures, member stability bracing design |

Also absent: **all seismic provisions** (AISC 341 is not implemented and was not opened), member
design for any other material, foundations.

Defined in: `docs/ARCHITECTURE.md` "Contract for `benchfea.design`" and the two "limits"
subsections; module docstrings in `src/benchfea/design/aisc360_22/`.

How the kind of section is decided, since the file cannot say (reported in every check):

* a database W, M, S or HP shape is rolled, and is checked with the values listed in the database
  (among them r_ts, h_o, b_f/2t_f and h/t_w), not with values recomputed from its dimensions;
* `type: I` with a fillet radius is rolled; with radius 0 it is treated as **welded built-up**,
  with a warning;
* `type: box` is a **welded box, not a hollow section**; rectangular hollow sections are reachable
  only through a database shape, which brings the listed design wall thickness, flat widths and
  width-to-thickness ratios;
* `type: pipe` is a round hollow section.

Treating an intended hollow section as a welded box is slightly unconservative in shear (about 7 %
more shear area in one worked case). Defined in: `src/benchfea/design/section.py`.

### 3.4 Engine rules that are not AISC text

Where the Specification is silent the module either reports `notChecked` or applies a stated rule.
The rules are listed in [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md); the ones that matter most:

* **Torsion in members that are not HSS (I-shapes, built-up box sections): outside the implemented
  scope — with uniform torsion and with warping torsion alike.** Section H3.3 limits stresses under
  torsion — normal stress, shear stress and a buckling stress "determined by analysis" — and the
  Specification gives no expression for the buckling stress, no rule for which stresses are
  combined and no threshold below which torsion may be neglected. **H3.3 is not implemented, and
  none of its three limit states is checked.** A torsional moment in such a member is ignored only
  if a simple estimate of its St. Venant shear stress is at most 1 % of 0.6Fy — a threshold chosen
  for this engine, not taken from AISC; the output then carries an advisory record that says so and
  that torsion is outside the scope. The status of the member is not changed by that record: a
  member whose other checks pass still reads `pass`, although its torsion was not checked against
  AISC 360-22. Above the threshold the member is `incomplete`. Either way the design results of
  that model are never a verified reference (5).
  **An I-member with torsion keeps exactly these records whether the analysis used
  `analysis.torsion: "uniform"` or `"warping"`.** With `"uniform"` the analysis does not produce
  the warping stresses at all. With `"warping"` it produces the bimoment and the St. Venant and
  warping parts of the torque, and the design layer computes from them, for a doubly symmetric
  I-shape, the warping normal stress at the flange tips, the warping shear stress in the flange and
  the St. Venant shear stress in flange and web. These are **computed quantities only**: they are
  listed in the record ("computed, not checked") and available from
  `benchfea.design.demands.member_torsional_stresses`; no limit is applied to them, no ratio is
  formed, and no clause is credited. Three things to know about them:
  (a) the engine's screening rule is unchanged and still looks at the St. Venant shear stress only —
  with warping torsion it screens the larger of the torsional moment and the St. Venant part of the
  torque, because a member with restrained or continuous warping can carry a St. Venant torque with
  no net torque — and **the warping normal stress is not part of the rule**: a member can carry the
  advisory "neglected" record while its listed warping normal stress is not small;
  (b) the constants W_no = h_o·b_f/4 and S_w1 = h_o·b_f²·t_f/16 are computed from the dimensions
  (flanges as rectangles, no fillets), also for a database shape, whose listed J and C_w are used:
  against the values the shapes database lists they differ by up to 0.7 % (W_no) and up to 1.1 %
  for W shapes, 1.9 % for M, 0.6 % for S and 1.2 % for HP shapes (S_w1) — measured, v16.0;
  (c) the stresses are magnitudes at fixed points of the section; they are not superposed with the
  stresses of axial force, bending and flexural shear, and their signs over the section are not
  returned. What an implementation of H3.3 would need is listed as open questions Q143 to Q148 in
  [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md). Evidence for the stress formulas: hand
  arithmetic by another route, and Example H.6 of the AISC Design Examples reproduced from the
  example's own chart values (ten stresses within 0.47 %) — while the same example reproduced from
  the engine's analysis end to end misses nine of seventeen printed values under the 1 % policy
  (the example reads charts to two figures); recorded as expected failures, not credited anywhere.
  Defined in: `src/benchfea/design/aisc360_22/h_combined.py` (`_non_hss_torsion`);
  `src/benchfea/design/demands.py`; `tests/test_torsion_stresses.py`.
* **Torsion in round and rectangular HSS (H3.1, H3.2): choices the text leaves open.** (a) The
  20 % threshold and Eq. H3-6 are applied point by point along the member, as Example H.5C of the
  AISC Design Examples does. (b) The HSS torsional constant C is the value listed in your shapes
  database for a named shape; otherwise, for a rectangular HSS, the formula of the User Note of
  H3.1, and for a round section (`pipe`) the polar moment of inertia divided by the radius
  (Commentary Eq. C-H3-1). The User Note's formula for round HSS is larger than that (by 3 %
  at D/t = 34, 5 % at D/t = 21.5, 12 % at D/t = 8) and is not used. (c) For a round section the resultant shear and the resultant moment are used
  in Eq. H3-6. (d) A section of type `box` is a built-up box, not an HSS: H3.1 and H3.2 are not
  applied to it.
* **First-order forces.** A design run on first-order results is at best `conditional`: the
  Specification requires second-order effects, and the module does not amplify. Run the strength
  combinations as second order.
* **Lateral-torsional buckling.** Brace points are the `bracing.topFlange` and
  `bracing.bottomFlange` positions only; a brace on the tension flange does not count; torsional
  braces do not count. If only a length `Lb` is given, Cb = 1.0. Cantilevers: only the case with a
  built-in support is checked (warping there is assumed prevented); overhangs are `notChecked`
  unless you give Cb. An earlier build chose the wrong unbraced segment when a moment at a pinned
  end was a rounding error instead of exactly zero; forces below 10⁻⁹ of the member's force scale
  are now treated as zero (`src/benchfea/design/demands.py`).
* **Combined forces (H1)** use the forces at each point with the *lowest* strengths of the whole
  member. This is on the safe side and can overstate the ratio of a long member with several
  unbraced segments.
* **Compression with brace points** uses the longest segment with the largest compression of the
  member (safe side).
* **Torsional buckling (E4)** is evaluated where the first paragraph of E4 calls for it or leaves
  it open, and not for a rolled I-shape or hollow section whose torsional unbraced length does not
  exceed the lateral ones. An earlier build evaluated it for every member. Defined in:
  `src/benchfea/design/aisc360_22/e_compression.py` (`e4_scope`).
* **Slenderness** (KL/r ≤ 200, L/r ≤ 300) is advisory, as in the Specification; exceeding it never
  fails a member.
* **Values between stations.** Moments are interpolated between stations (exact for first-order
  results with linearly varying loads, approximate in second order). Shear and axial force are
  taken at stations only. Deflections are taken at stations only. With few stations these are
  coarse; with two stations several checks are `notChecked`.

Defined in: `docs/ARCHITECTURE.md` (both "limits" subsections); `src/benchfea/design/demands.py`;
`src/benchfea/design/aisc360_22/f_flexure.py`, `h_combined.py`, `e_compression.py`.

### 3.5 Direct analysis method: what you must do yourself

The engine provides the ingredients of AISC 360-22 Chapter C, but does not decide for you:

* You choose second-order analysis, stiffness reduction and notional loads per combination. The
  design module warns when a strength combination lacks them; it does not add them.
* **Notional loads are computed per node** from the downward load applied at that node (member
  loads are shared between the member's two end nodes). There is no storey or level. A node with a
  net upward load gets a notional load in the opposite direction. Whether this is what the
  Specification means for your structure is for you to judge; the Specification defines notional
  loads by level. Defined in: `docs/THEORY.md` 14.
* **Initial imperfections are not modelled** except through notional loads. Member out-of-
  straightness is not modelled.
* The stiffness reduction factor τ_b, when computed, uses the gross area and one value per analysis
  member. Defined in: `docs/THEORY.md` 14.
* For ASD you set `analysis.alpha` to 1.6 yourself (a warning is given otherwise).

### 3.6 The shapes database is not included

Sections given by a standard shape name (`type: standard`) need the AISC Shapes Database v16.0.
**It is not in this repository, and no value of it is**; you obtain your own copy from AISC and
check its terms. The copy read for this project contains a disclaimer but no statement that allows
redistribution, so none is assumed. Without the file a shape name is refused with a message that
says where to put it.

What to know when you use it:

* The reader was written against one copy of version 16.0 (supplied by the project owner) and is
  tested on every row of it. Another version, or an edited copy, may be laid out differently; a
  header the reader does not find is an error, not a guess. Only the `.xlsx` file and a `.csv`
  export of its database sheet are read.
* Every number comes from the US customary block of the file. The values are those listed, rounded
  as listed (three significant digits).
* **A named shape is design-checked with the listed values** — the practice of the AISC Design
  Examples — and each such input says so in the design output. A few listed values are not
  consistent with each other to the last digit, and for pipes by up to about 2 %; the engine uses
  them as listed. The counts are in `docs/SHAPES_DATABASE.md` section 6.
* For M, S and HP shapes the listed h/t_w is not (d − 2·k_des)/t_w, and the file does not say how
  it is built; the listed ratio is used.
* **Shear areas are not in the database.** For a shear-deformable analysis the simple definitions
  of 1.8 are used with the listed dimensions, and are reported as defaults.
* **Single angles and double angles of the database are refused** (their listed properties cannot
  be used by the engine's member as they stand). **Channels and tees are analysed but not
  design-checked**, and the offset of their shear centre is ignored.
* The comparison of the listed r_ts with Eq. F2-7 on every I-shape of the file is evidence about
  that equation, but it is not what tier F asks for (4.1), and tier F was not changed.

Defined in: `src/benchfea/shapes.py`; `docs/SHAPES_DATABASE.md`.

No AISC document is in the repository either; the equations are implemented from the Specification
and cited by section and equation number.

---

## 4. Verification

### 4.1 What "verified" means

A reference solution is `verified` when it passed every tier that applies to it:

| tier | check |
|---|---|
| A | a single straight member line recomputed by direct integration of the member equations |
| B | targets of a published problem reproduced |
| C | the same model solved by two independent programs (OpenSeesPy and PyNite), which must agree with the engine and with each other |
| D | equilibrium, energy, superposition, reciprocity; station values recomputed from statics |
| E | the same model built a different way (members split, offsets replaced by stiff stubs, …) gives the same answer; design data change nothing in the analysis |
| F | for design results: every limit state used has both a hand calculation and a reproduced value of the AISC Design Examples in the test suite |

One tier not passed — for whatever reason, including "could not be run" — means `quarantined`.
There is no majority vote. Defined in: `docs/VERIFICATION.md` 1–2.

### 4.2 What "verified" does not mean

* Not reviewed, approved or certified by any person or body.
* Not that the model is a good model of anything.
* Not exact: linear results agree to about 10⁻⁶; second-order results agree only within the
  error bounds of the two other programs for that model (each bound may be as large as 5·10⁻³
  before the program stops being eligible). In the second-order tasks of the dataset in `data/`
  the largest difference recorded between two programs is 1.8·10⁻⁴, and the largest difference
  that would have been accepted is 5.4·10⁻⁴.
* Not that the capacity of an unused design check is right: tier F covers only limit states with a
  nonzero demand.
* A model with no loads verifies trivially.

### 4.3 What cannot currently be verified

The following results can be computed by the engine but **cannot reach the status `verified`**,
because fewer than two independent programs can represent them. They are tested in the engine's
own test suite, but that is not the same thing.

| Feature | Why | Defined in |
|---|---|---|
| Shear deformation | PyNite has none; OpenSees only in first order → one program | `docs/CROSSCHECK.md` 4, 5 |
| Partial releases in axial, shear or torsion (springs) | PyNite has none | same |
| **Any buckling factor** | neither translator computes buckling; buckling is checked only on single-member problems derived in this repository and on a few published problems | `docs/VERIFICATION.md` 7 |
| Rigid offsets in a second-order analysis | no error bound for either program | `docs/CROSSCHECK.md` 4 |
| Rigid links and diaphragms in a second-order analysis | the two statements of the problem differ (1.2) | `docs/CROSSCHECK.md` 3.5 |
| Second order with members close to their buckling load | the other programs' error bound exceeds the limit of 5·10⁻³ | `docs/VERIFICATION.md` 7 |
| Second order with shear deformation | no program | `docs/CROSSCHECK.md` 4 |
| A mechanism that exists only because tension-only members are slack | no independent computation of which members are slack | `docs/VERIFICATION.md` 4 |
| **Warping torsion with a warping-fixed or continuous member end, or with a torque load inside a warping member** | no program: neither OpenSeesPy nor PyNite has a warping degree of freedom. Under the default `"auto"` joint rule this is every model in which two collinear members of the same section meet and carry torsion. Only a model whose warping members all have both warping ends free and no torque load is cross-checked — and that model is exactly the uniform-torsion model. What exists for the others: the member-equation oracle on straight member lines (tier A), and on every model the station integration of the torsion equations with the bimoment balance at shared warping joints (tier D) and the member split (tier E) — none of which is a second program solving the frame | `docs/CROSSCHECK.md` 3.6; `docs/VERIFICATION.md` 2, 7 |
| Any model with a distributed torque load (`memberTorque`) | the translators do not translate this load, with either torsion option | `docs/CROSSCHECK.md` 3.6 |
| Many design results | tier F coverage is incomplete: 71 of the 90 clause items of the registry are fully covered; not fully covered are Eq. E4-1 and E4-2 (torsional buckling), Eq. E7-7, Eq. F3-2, Eq. F6-3 and F6-4, Eq. F7-5 and F7-6, Eq. F8-2 to F8-4, Eq. G2-10 and G2-11, Eq. H3-2a, H3-2b, H3-4 and H3-5 (torsional buckling of HSS walls), Table B4.1a Case 8 and Table B4.1b Case 21. **Torsion in a member that is not an HSS** (every I-shape and built-up box of a space frame with rigid joints) is outside the implemented scope (3.4), with uniform and with warping torsion in the analysis: such a member has either a `notChecked` torsion check or the engine's own screening record, and either one fails the tier — so no model of the families `multistorey_3d`, `pipe_rack` and `diaphragm_frame`, and no `stair_frame` model with torsion, has a verified design reference. Four covered items (Eq. F2-7, Section F3.1, Eq. F6-2, Eq. G2-3) rest on Design Examples tests that build the member from its shape name and can be re-run only with the user-supplied shapes database; without it those registry entries cannot be recomputed. A verified design reference of a generated model is the strength of the parametric section as the model defines it (computed properties, thin-wall J), not that of a rolled shape of the same outer dimensions. The dataset in `data/` was built before these four items were covered and holds no task with a design reference; it was not rebuilt | `docs/VERIFICATION.md` 2 (tier F); `src/benchfea/verify/design_coverage.json` |
| Anything, when OpenSeesPy and PyNite are not installed | tier C cannot run | `docs/VERIFICATION.md` 7 |

Second-order frames in general: each of the two other programs discretises the second-order
problem, and its result carries an error bound computed from three refinement levels of that
program alone (`docs/CROSSCHECK.md` 1.3). With this rule 342 of the 962 tasks of the dataset in
`data/` are on second-order models. An earlier rule quarantined nearly all of them.

### 4.4 The published problems

190 problems are in `verification/problems/`: 127 are active and pass, 63 are quarantined with a
written diagnosis (with the shapes database present; without it 42 of them are not run, see the
second point below). Current numbers are in
`docs/VERIFICATION_REPORT.md`. What a sceptical reader should know:

* **"Passed" is not always the reproduction of a printed number.** For the vendor problems (STAAD,
  ANSYS) and five textbook problems only the *statement* is published or usable; the target values
  were computed in this repository by separate small programs. The 28 problems of
  `verification/problems/derived/` (11 of them warping torsion) have no published source at all:
  their targets come from the member-equation oracle of this project. That is two computations by one
  project, not an outside reference. The vendors' printed values that do not reproduce are kept as
  separate quarantined problems. Defined in: `docs/VERIFICATION.md` 2 (tier B).
* **42 problems need the AISC Shapes Database, which you must supply** (3.6): the AISC Commentary
  benchmark problems (32) and the AISC Design Examples frame (10) name their shapes and print no
  or not all section properties. No value of the database is in the repository; the models are
  completed from your copy when the problems are run. Without it `benchfea verify --all` reports
  these 42 as *not run* — neither passed nor failed — and the counts above shrink accordingly.
  Defined in: `docs/VERIFICATION.md` 3 ("Problems that name a standard shape").
* **The AISC Commentary benchmark problems** (32 problems) use the listed area and moment of
  inertia of the named shape; nothing is calibrated on the Commentary's own values any more, and
  all 64 targets are within the Commentary's tolerance. The shear area is neither in the database
  nor stated by the Commentary: the engine's own definition (depth times web thickness) is used.
  The sixteen "with shear deformation" problems do not test shear deformation: the Commentary's
  own tolerance (3 % and 5 %) is wider than the whole shear effect. Defined in:
  `verification/problems/aisc-commentary/README.md`.
* **The AISC Design Examples frame (10 problems) rests on an assumption the source does not
  state.** The examples do not say whether the software behind their figures included shear
  deformation, and give no shear area. Without shear deformation the model is about 2 % stiffer
  than the printed first-order results. The project owner accepted shear deformation in these
  frames (shear area: depth times web thickness, the engine's own definition; shear modulus
  11,200 ksi as AISC 360-22 states) *because* it reproduces the first-order results. So these
  problems are **not an independent confirmation of the engine's shear deformation or of its
  shear-area definition**; every one of them says so in its outcome and in the report (basis
  "published + owner-accepted assumption"). On that model five first-order problems reproduce
  every printed number and are active; one first-order problem misses its drift by 1.02 times the
  tolerance and is quarantined (it would pass with a shear modulus of E/2.6, or with the unrounded
  loads; neither was chosen by the result); the four second-order problems are not reproduced
  (drift 2.5 % to 3.9 % too large, cause not established) and are quarantined. Defined in:
  `verification/problems/aisc-de/README.md`.
* **Eighteen textbook problems are quarantined only because of rounding in the book's hand
  calculations**; the engine agrees with the exact solution of the book's own equations. Defined
  in: `verification/problems/mgz/README.md`.
* **Warping torsion has little published evidence.** Three textbook examples (five problems) and
  one vendor page were available. Two problems pass: the St. Venant part of the torque in
  Examples 7.5 and 7.6 of the textbook, 11 printed values to three figures. The other three
  textbook problems are quarantined: the book's values are those of an approximate element (one
  example entirely, one value of another), and one figure has a normalisation that could not be
  resolved. The vendor page (ANSYS VM222) does not settle its end conditions; the problem built
  from it meets its targets on one reading and is quarantined until that reading is settled.
  Everything else for warping torsion is evidence of this project's own making: the oracle
  (tier A problems and the automatic comparison on straight member lines) and the checks of
  tiers D and E. Defined in: `verification/problems/mgz/README.md`, `.../ansys/README.md`;
  `docs/OPEN_QUESTIONS.md` Q149.
* **Published second-order results from large-displacement programs are not reproduced** (1.2).
* Sketches on the vendor pages could not be read; a page was used only where its text or input
  listing fixes the supports and loads. Two statements rest on that reading.
* Plane problems from the sources are modelled in three dimensions with out-of-plane movements
  held and a large out-of-plane stiffness, because the engine has no continuous out-of-plane
  restraint of a member.
* **Private validation sets are not part of any of this.** A user may run problems built from
  material that cannot be redistributed (`benchfea verify --private`). Their content is not in the
  repository, nobody without the material can repeat them, and their outcome is in no count of the
  report and no part of what "verified" means here. One such set was run (reference R14).
  Defined in: `docs/VERIFICATION.md` 3.1; `docs/REFERENCES.md`.

### 4.5 Common-mode risks: where one mistake would pass every check

The checks are only as independent as their parts. These are shared:

* **One author.** The engine, the member-equation oracle of tier A, the translators to OpenSeesPy
  and PyNite, the separate reference programs for the vendor problems and the "tableau" solver
  used for extra evidence were all written within this one project. OpenSeesPy and PyNite
  themselves are the only outside computations.
* **Shared interpretation of the input.** Both translators, the station checks and the engine take
  the model as resolved by `benchfea.model` (local axes, load directions, projection of loads,
  unit conversion, self weight). A mistake there would be common to the engine, both outside
  solvers and the station checks, and no tier would see it. Only the tableau solver reads the raw
  file itself, and it is **not** a required tier. Defined in: `docs/VERIFICATION.md` 7;
  `src/benchfea/crosscheck/prepare.py`.
* **Shared fixed-end-force code.** For members with releases, spring connections or load types the
  outside programs lack, both translators use one routine of this project to turn member loads
  into node loads. It is tested against the oracle, but an error in it would be common to both
  outside routes. Defined in: `docs/CROSSCHECK.md` 5 (`src/benchfea/crosscheck/fef.py`).
* **Substitutions in tier C.** Notional loads, the computed τ_b and the set of slack one-sided
  members are taken from the engine (after an independent recomputation of the first two) and
  given to the outside programs. Each use is written in the record. Defined in:
  `docs/VERIFICATION.md` 2 (tier C).
* **The independent stiffness matrix** used to verify a mechanism diagnosis re-implements the
  engine's rule for degrees of freedom left out of the solution. It has St. Venant torsion only;
  a mechanism diagnosis of a model with warping torsion is compared with it on the argument that
  warping stiffness removes no mechanism and adds none (the warping member has the same single
  zero-energy motion, rigid twist) — an argument, with engine tests for it, not an independent
  matrix with warping.
* **Warping torsion in frames.** For a model with restrained or continuous warping no outside
  program takes part (4.3). The torsion check of tier D starts from the engine's own member-end
  twists and rates of twist; the joint rule exists twice (engine and verification layer), both
  written from one statement of the rule. A mistake in how the frame couples the warping members
  that still satisfies every member equation, the joint conditions and the member split would
  pass. Defined in: `docs/VERIFICATION.md` 7.
* **Tier F** rests on a naming convention of the tests and on the tests comparing with numbers
  worked by hand; the registry cannot prove that the hand numbers are right.
* **Design Examples inputs.** Where an example does not print a section property, the test
  supplies a stated placeholder or takes the example's tabulated strength as an input; those cases
  are partial reproductions.
* The PyNite route drives internal functions of PyNite 3.2.1 and removes two terms of its
  geometric stiffness so that it solves the same problem; it is PyNite's matrices but not PyNite's
  own procedure. Defined in: `docs/CROSSCHECK.md` 3.3, 5.

Frame3DD and MASTAN2, which the project specification named as further independent solvers, could
not be run. Defined in: `docs/REFERENCES.md`.

---

## 5. Benchmark

Defined in: `docs/BENCHMARK.md` 7–9, `data/DATA_CARD.md`, `docs/DIFFICULTY.md` 5,
`docs/CURVEBALLS.md`.

* **Only verified references are served, so the dataset is biased towards what can be verified.**
  The numbers of the stored dataset are generated on `data/DATA_CARD.md` (at the last build: 962
  tasks from 292 verified cells of 528).
  * About a third of the tasks are on models with a **second-order** combination; they are the
    ones for which both outside programs give an eligible error bound. Second order together with
    rigid offsets or rigid constraints, and frames with crossing truss braces under self weight in
    second order, are not served (4.3; `data/QUARANTINE_NOTES.md`).
  * No task asks for a buckling factor.
  * Models with shear deformation, partial releases and similar features (4.3) are absent.
  * Three of the 33 curve balls have no served task at all: `constraint_wrong_slave`,
    `offset_sign_reversed` and `design_lb_short_where_unbraced`.
* **The design part of the dataset is narrow, and all of it rests on evidence that needs the shapes
  database to be re-run.** Design tasks, design-ratio quantities and the design-only curve balls
  are served only on models whose every used limit state has full tier-F coverage (4.3). At the
  last build that is the case for the plane models of wide-flange members — continuous beams,
  portal frames, plane multi-storey frames, most braced frames and a few stair frames — and for
  none of the three-dimensional families (space frames, pipe racks, diaphragm frames), whose
  members carry torsion that the engine only screens, or use box sections and torsional buckling,
  which are not covered. Of the 962 tasks, 434 use design results in their reference or scoring
  (134 design tasks among them), and for every one of the 434 tier F names Eq. F2-7, Section F3.1
  or Eq. F6-2 — items whose Design Examples tests build the member from its shape name and can be
  re-run only with the user-supplied AISC Shapes Database. Building, serving and scoring the tasks
  needs no database; recomputing that part of the evidence does (3.6, 4.3;
  `docs/OPEN_QUESTIONS.md` Q121, Q122). A design reference is the strength of the parametric
  section as the model defines it, not of a rolled shape (4.3). A benchmark score on the design
  tasks therefore says something about sizing wide-flange members of plane frames against this
  engine's checks, and nothing about hollow sections, torsion or members of space frames.
* **The models are generated, not real.** Eight families of regular frames with a generic
  catalogue of round-dimension sections (no shape table), loads and combination factors that are
  plausible numbers and not a loading code. Stability is established for one strength combination
  only. The difficulty level is a property of the model, not of the question asked about it.
* **One change per model.** A curve ball changes one thing; real modelling errors come in groups.
* **Task types**: in tool-allowed mode a prediction task can be answered by running the analysis;
  it tests tool use. In no-solver mode the tolerances are wide (5 % full credit, 25 % none).
  A diagnosis task compares a complete description in words with the file. A repair is judged on
  named results, not on the edit, and a correct repair that the pipeline cannot verify scores 0.
  The reference of a design task is the best design found by a stated search, not a proven
  optimum.
* **The held-out split is a convention, not a secret.** Generators, curve balls and the split rule
  are public code; anyone can generate the held-out instances. The environment only refuses to
  serve them unless asked.
* **Held-out overlap.** The generator seed carries the split, so base models are not shared
  between the splits; on the stored dataset `tools/audit_dataset.py` compares the hashes of the
  base and curve-balled models of the two splits and counts none in both (`data/CHECKS.json`).
  Two of the 16 held-out combinations have no verified instance and are not served
  (`stair_frame` with `support_roller_direction`, which does not apply to that family, and
  `diaphragm_frame` with `design_lb_full_where_braced`, whose design results fail tier F).
* **What is handed to an agent.** `data/tasks/` holds the task files, the model files and a public
  manifest that names no curve ball; the full manifest, with the curve ball of every task, is under
  `data/answers/`. A test searches every file under `data/tasks/` for the curve-ball name and pieces
  of the change record of its own task. That search cannot show that a task is not guessable: the
  tasks of one cell share one model, the generators are public code, and the split of a task says
  whether its combination is one of the published held-out ones (`data/DATA_CARD.md`, "Other
  limits of the tasks").
* **Small sample.** Two seeds per (family, curve ball) cell; each train pair has one seed.
* **Tied to this code.** The dataset is reproducible only with the generator, curve-ball and
  verification code of the same version; a change in any of them changes the tasks.
* **Licence.** The code and the generated dataset are under the MIT licence (`LICENSE`). That
  licence does not cover the references the project cites, none of which is in the repository, and
  the six frames under `verification/problems/ziemian/` carry their own attribution requirement
  (CC BY 4.0; `verification/problems/ziemian/README.md`).
* The benchmark measures agreement with this engine's verified results. An agent that disagrees
  with the engine for a good reason (section 1.2, for example) is scored as wrong.

---

## 6. Things that look supported but are not

These exist in the input format, the output or the code, and do less than their name suggests.

| Item | What it actually does | Defined in |
|---|---|---|
| Design variables `role`, `Cmx`, `Cmy`, `sideswayInhibited` | accepted and reported; **used by no check** | `src/benchfea/designparams.py`; no use in `src/benchfea/design/` |
| `bracing.torsion` positions | used for the torsional buckling length of columns only; **not** counted as braces against lateral-torsional buckling | `docs/ARCHITECTURE.md` (flexure limits) |
| `maxSlendernessCompression`, `maxSlendernessTension` | set the limit of an **advisory** note; exceeding it never changes the member status | `src/benchfea/design/aisc360_22/d_tension.py`, `e_compression.py` |
| Appendix 8 functions (B1, Cm, Pe1) | exist as plain functions, tested against one example; **never applied** to any member | `src/benchfea/design/aisc360_22/h_combined.py` |
| `type: standard` sections | need a database that is not included, read with unconfirmed column names (3.6) | `src/benchfea/shapes.py` |
| `type: box` | checked as a welded box, **not** as a hollow structural section | `src/benchfea/design/section.py` |
| `type: rectangle` and `type: properties` | analysed; **no design check** beyond tension yielding | 3.2 |
| A brace point in the `design` block | changes design capacities only; **does not brace the analysis model** | `docs/ARCHITECTURE.md` "Input format decisions" |
| Buckling analysis | computed and reported; can never be `verified` (4.3); says nothing about lateral-torsional buckling (1.2) | `docs/THEORY.md` 11 |
| `analysis.torsion: "warping"` | adds analysis results; **adds no design check** (H3.3 is not implemented, 3.4) and, unless every warping member is free-ended and unloaded in torsion, makes the model impossible to verify (4.3) | 1.9, 3.4, 4.3 |
| Torsional stresses listed in a design record ("computed, not checked") | numbers without a limit, a ratio or a clause; they change no status | 3.4 |
| Rigid diaphragm in second order | computed with a warning; a term of the mechanics is left out (1.2) | `docs/CROSSCHECK.md` 3.5 |
| Diaphragm with slaves off the master's plane | accepted with a warning by validation, then usually refused after the solve | 1.5 |
| `resultStations: 2` | allowed; several design checks then cannot be made | 3.4 |
| Frame3DD in the capability table of the cross-check | listed as `not-run`: it was never executed | `src/benchfea/crosscheck/capabilities.py` |
| `--extra-evidence` (tableau solver) | recorded next to tier C; **never changes a status** | `docs/VERIFICATION.md` 2 |
| Tier B for an ordinary model | applies only to registered library problems; for your own model it is "not applicable", not "passed" | `docs/VERIFICATION.md` 2 |
| "Passed" problems with basis `recomputed-from-published-statement` | targets computed in this repository, not printed in the source (4.4) | `docs/VERIFICATION.md` 2 |
| `verification.route` in a curve-ball record | an expectation derived from the model's features, not the result of a verification run | `docs/CURVEBALLS.md` |
| `benchfea verify` on a design | tier F tells whether the limit states are *covered by tests*; it does not re-derive your member's capacity | `docs/VERIFICATION.md` 2 (tier F) |

---

## 7. Do not use this software for

* the design or assessment of a real structure without independent checking by a qualified
  engineer using other means;
* anything in section 1.1 (nonlinear material, dynamics and seismic analysis, plates, cables,
  temperature), by approximation or workaround;
* stability of beams against lateral-torsional buckling by analysis; plate girders; I-shapes,
  built-up boxes and other members that are not hollow structural sections under significant
  torsion (3.4); connections; composite construction; seismic design;
* slender structures where large displacements matter (cable-like systems, shallow arches,
  snap-through);
* models larger than a few thousand degrees of freedom;
* as an authority on what AISC 360-22 requires. Where the Specification is silent the module
  follows the readings recorded in [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md), which are
  one project's readings and are waiting for decisions.
