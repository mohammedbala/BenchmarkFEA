"""AISC 360-22 Chapter H -- combined forces and torsion (pp. 16.1-82 to 16.1-87; H3: also Commentary
pp. 16.1-413 to 16.1-416),
with the utilities of Appendix 8, Section 8.1.2 (pp. 16.1-284, 16.1-285).

Implemented
-----------
* H1.1 flexure and compression, H1.2 flexure and tension, for doubly symmetric
  members (I-shapes, rectangular HSS / box, round HSS):

      Pr/Pc >= 0.2:  Pr/Pc + 8/9 (Mrx/Mcx + Mry/Mcy) <= 1.0        (Eq. H1-1a)
      Pr/Pc <  0.2:  Pr/(2 Pc) + (Mrx/Mcx + Mry/Mcy) <= 1.0        (Eq. H1-1b)

  All terms positive (User Note of H1.1).  Pc = available compressive strength
  of Chapter E (H1.1) or available tensile strength of Chapter D (H1.2);
  Mc = available flexural strength of Chapter F.

  Policy (the Specification does not say at which section the required
  strengths are taken, nor which Mc pairs with which section):

  - the interaction is evaluated AT EVERY STATION and at the stationary points
    of the interaction BETWEEN stations (``_between_stations``: moments by the
    cubic interpolation of f_flexure, axial force linear) with the concurrent
    demands Pr(x), Mrx(x), Mry(x) of the combination, and the largest value
    governs; whether the member has a moment at all is decided with the member
    maxima of Chapter F, so a moment that peaks between two stations is never
    missed;
  - against the member's GOVERNING available strengths of that combination:
    Pc = the smallest available strength of all Chapter E limit states
    (flexural buckling about both axes and torsional buckling; Commentary H1:
    Pc is governed by the maximum slenderness whatever the plane of bending)
    or of both Chapter D limit states; Mcx / Mcy = the smallest available
    strength of all Chapter F limit states of the axis, including the lowest
    LTB strength of all unbraced segments checked in the combination;
  - a station in compression uses H1.1, a station in tension H1.2 (each is
    reported as its own check); points without axial force (also the point
    where the axial force changes sign between two stations) are evaluated
    with Pr = 0 in every check that exists (Eq. H1-1b; Commentary H1: H1-1 may
    be used for biaxial flexure without axial force);
  - with numbers only (no stations) the given maxima are taken as concurrent;
  - round sections: one flexural term, resultant moment / Mc (see f_flexure);
  - when a strength that the interaction needs is not available, the
    interaction is ``notChecked`` (never evaluated with a missing term).
  This is conservative with respect to pairing each station with the strength
  of its own unbraced segment.

  The check is produced when the combination has axial force and moment, or
  moments about both axes.  The optional H1.3 (Eq. H1-3) and the optional Cb
  increase of H1.2 (Eq. H1-2) are not used.  H2 and H4 are not implemented;
  of H3, H3.1 and H3.2 (HSS) are implemented and H3.3 (non-HSS) is not --
  see "Torsion" below.

* Second-order effects.  Pr and Mr are "determined in accordance with Chapter
  C", i.e. they must contain second-order effects.  The checks use the analysis
  results AS GIVEN.  When the combination was analysed first-order the check
  says so in its notes (and the orchestration marks the design "conditional").
  The B1 / B2 amplification of Appendix 8 is NOT applied automatically: B2
  needs story data the model does not have, B1 applies to the no-translation
  moments only (Eq. A-8-1) which a single analysis does not separate, Cm with
  transverse load is "by analysis or 1.0", and EI* depends on the analysis
  method.  The formulas of 8.1.2 are provided as plain functions
  (:func:`cm_a_8_4`, :func:`pe1_a_8_5`, :func:`b1_a_8_3`) for callers that have
  that information.

* Torsion, H3 (pp. 16.1-85 to 16.1-87; Commentary pp. 16.1-413 to 16.1-416).

  H3.1, round and rectangular HSS -- check "torsional strength":

      Tn = Fcr C                                                    (Eq. H3-1)
      phi_T = 0.90 (LRFD), Omega_T = 1.67 (ASD)

  (a) round HSS: Fcr = the larger of
          1.23 E / (sqrt(L/D) (D/t)^(5/4))                          (Eq. H3-2a)
          0.60 E / (D/t)^(3/2)                                      (Eq. H3-2b)
      but not more than 0.6 Fy; L = length of the member (the design member
      length), D = outside diameter, t = design wall thickness;
  (b) rectangular HSS, h/t of the LONGER side (flat width, B4.1b(d)):
          h/t <= 2.45 sqrt(E/Fy):            Fcr = 0.6 Fy            (Eq. H3-3)
          2.45 sqrt(E/Fy) < h/t <= 3.07 sqrt(E/Fy):
                         Fcr = 0.6 Fy (2.45 sqrt(E/Fy)) / (h/t)     (Eq. H3-4)
          3.07 sqrt(E/Fy) < h/t <= 260:
                         Fcr = 0.458 pi^2 E / (h/t)^2               (Eq. H3-5)
      h/t > 260: the Specification gives no critical stress -> ``notChecked``.

  The clause of the check names the branch taken (for a round HSS whose Fcr
  is the limit 0.6 Fy neither Eq. H3-2a nor H3-2b is cited; both values are in
  the details).

  HSS torsional constant C, in this order:
  1. a GIVEN value (the C listed in the user's shapes database for a named
     shape, or a value given to the section constructor), reported as such;
  2. rectangular HSS: C = 2 (B - t)(H - t) t - 4.5 (4 - pi) t^3 -- the User
     Note of H3.1, which is Commentary Eq. C-H3-3 (cited as ``Eq. C-H3-3``);
  3. round HSS: C = pi (D^4 - Di^4) / (32 D/2), Di = D - 2 t -- the polar
     moment of inertia divided by the radius, the first expression of
     Commentary Eq. C-H3-1 (cited as ``Eq. C-H3-1``).  The User Note of H3.1
     gives pi (D - t)^2 t / 2 for a round HSS and calls it conservative; it is
     the second, approximate expression of Eq. C-H3-1 and is LARGER than the
     first (4.6 % at D/t = 21.5).  The
     smaller value is used; the User Note value is reported in the details.
     (docs/OPEN_QUESTIONS.md.)

  H3.2, HSS under combined torsion, shear, flexure and axial force:

  - Tr <= 0.2 Tc: "the torsional effects may be neglected" and the
    interaction is that of H1.  The engine then adds the advisory record
    "torsion neglected in the interaction (Tr <= 0.2 Tc)" (value Tr, limit
    0.2 Tc, clause H3.2) and nothing else changes;
  - Tr > 0.2 Tc: check "combined torsion, shear, flexure and axial force",

        (Pr/Pc + Mrx/Mcx + Mry/Mcy) + (Vr/Vc + Tr/Tc)^2 <= 1.0      (Eq. H3-6)

    all terms positive (User Note), Vr/Vc "the larger value for the x- or
    y-axis".

  Policy for Eq. H3-6 (where the text leaves a choice; OPEN_QUESTIONS.md):

  - "at the point of consideration": the 20 % threshold is applied POINT BY
    POINT along the member, as Example H.5C of the AISC Design Examples v16.0
    does (it evaluates Eq. H3-6 at the support and at the point where
    Tr = 0.2 Tc, and leaves the rest of the beam, where Tr <= 0.2 Tc, to the
    checks without torsion).  Eq. H3-6 is evaluated with the concurrent Pr,
    Mrx, Mry, Vr, Tr at every station where Tr >= 0.2 Tc, at the points where
    Tr = 0.2 Tc between two stations, and at the maximum of the expression
    between stations inside that part (located numerically: 16 equal
    subdivisions of the part of each piece, then a golden-section search
    between the neighbours of the best one).  Between stations the moments are
    the cubics of Chapter F and N, Vy, Vz, T are linear.  The largest value
    governs.  The part of the member with Tr < 0.2 Tc is covered by H1 and by
    the checks of Chapters D to G, which are evaluated for the whole member
    in any case;
  - Pc, Mcx, Mcy: the member's governing available strengths, as for H1
    (above); Vc: the available shear strength of Chapter G of the member in
    the combination (G4 per direction; G5);
  - rectangular HSS: Vr/Vc = max(Vy/Vcy, Vz/Vcz) at the point; round HSS: the
    RESULTANT shear and the RESULTANT moment (one flexural term), as in the
    engine's G5 and F8 checks (a round section has no x- or y-axis; the
    resultant is not smaller than either component);
  - with numbers only (no stations) the given maxima are taken as concurrent;
  - the Commentary notes that without normal effects the squared term
    under-states the interaction; whether the limit is met is not affected
    ((a)^2 <= 1 exactly when a <= 1), only the reported value, and the check
    says so in a note;
  - a strength that is not available makes the check ``notChecked``.

  H3.3, non-HSS members (I-shapes, built-up box sections, anything else):
  NOT IMPLEMENTED, and torsion in such a member is OUTSIDE THE IMPLEMENTED
  SCOPE.  H3.3 limits stresses: yielding under normal stress (Eq. H3-7),
  shear yielding under shear stress (Eq. H3-8) and buckling at a stress Fcr
  "determined by analysis" (Eq. H3-9).  The required stresses are those of an
  elastic analysis of the cross-section under torsion and the other forces
  (Commentary H3.3), i.e. they include the warping normal and warping shear
  stresses of an open section.  The engine's members carry uniform (St.
  Venant) torsion only, so those stresses are not available, and the
  Specification gives no expression for Fcr.  A built-up box section is not an
  HSS (Glossary: an HSS is produced to one of the product specifications of
  A3.1a(b)), so H3.1 is not applied to it.  None of the three limit states is
  evaluated.  What the engine does instead is its OWN rule, not an AISC rule,
  kept from before H3.1 / H3.2 were implemented: the St. Venant shear stress
  estimate tau_t is compared with 1 % of 0.6 Fy.  Not above it, the torsional
  moment is neglected in the member checks and an advisory record says so;
  above it the member gets a ``notChecked`` check "torsion" with the torsional
  moment as demand, so it cannot be reported as passing.  Either record states
  that torsion in the member is outside the implemented scope; neither is a
  check of AISC 360-22, and the screening record can never have tier-F
  coverage (it cites an engine rule), so design results that rest on it are
  never a verified reference.
  With ``analysis.torsion = "warping"`` the analysis does give the bimoment
  and the St. Venant and warping parts of the torque, and
  ``design.demands.torsional_stresses_i`` computes the elastic stresses of an
  I-shape from them.  H3.3 is still not implemented -- when it applies, which
  stresses enter and what the buckling stress is are open questions
  (docs/OPEN_QUESTIONS.md) -- so the member gets the SAME two records by the
  same engine rule on the torsional moment T; they then say that the analysis
  had warping torsion and list the computed stresses as information
  ("computed, not checked").  One thing differs: the torque that the rule
  screens is the larger of |T| and the St. Venant part |Tsv| of the torque,
  because the rule is about the St. Venant shear stress and a member with
  restrained or continuous warping can carry a St. Venant torque (balanced by
  the warping torque) with no net torque at all.  The warping normal stress is
  NOT part of the engine rule, with either theory.

  tau_t (derived here, uniform torsion of thin-walled sections):
  - open section (I-shape): for a narrow rectangle b x t under twist rate
    theta', the stress function phi = G theta' (t^2/4 - n^2) (n across the
    thickness; shear stresses = derivatives of phi, which makes them satisfy
    equilibrium) satisfies the compatibility condition laplace(phi) =
    -2 G theta' and phi = 0 on the long edges; tau = |d phi/dn| = 2 G theta' |n|, largest G theta' t at the faces;
    T = 2 integral(phi dA) = G theta' b t^3 / 3.  For several rectangles with a
    common theta': T = G J theta', J = sum(b t^3)/3, so in each rectangle
    tau_max = T t / J, largest in the thickest element:
        tau_t = T max(tf, tw) / J;
  - closed single cell (rectangular, round): the shear flow q = tau t is
    constant along the wall (longitudinal equilibrium of a wall element) and
    T = closed integral(q r ds) = 2 A0 q, A0 = area enclosed by the wall
    mid-line: tau_t = T / (2 A0 t) with A0 = (H - t)(B - t) or
    pi (D - t)^2 / 4.
  Tests check both formulas by numerical integration.
"""
from __future__ import annotations

import math

import numpy as np

from ...results import DesignCheck
from ..base import LENGTH, NONE, OK, STRESS, TEXT, DesignContext, Demand, limit_check, missing, not_checked, \
    positive, strength_check
from ..section import BOX, I_SHAPE, RECT_HSS, ROUND_HSS
from ..demands import ZERO_FORCE, force_scales
from . import d_tension, e_compression, f_flexure, g_shear

MOMENT = "moment"
FORCE = "force"
NAME_H1 = {"c": "combined flexure and compression", "t": "combined flexure and tension"}
CLAUSE_H1 = {"c": "AISC 360-22 H1.1", "t": "AISC 360-22 H1.2"}
MODULUS = "length^3"
PHI_T, OMEGA_T = 0.90, 1.67             # H3.1
H32_THRESHOLD = 0.2                     # H3.2: Tr <= 20 % of Tc -> the torsional effects may be neglected
NAME_T = "torsional strength"
NAME_T_NEGLECT = "torsion neglected in the interaction (Tr <= 0.2 Tc)"
NAME_H3 = "combined torsion, shear, flexure and axial force"
CLAUSE_H31 = "AISC 360-22 H3.1"
CLAUSE_H32 = "AISC 360-22 H3.2"
# --- non-HSS members: H3.3 is not implemented
NAME_TORSION = "torsion"
NAME_TORSION_SCREEN = ("torsion outside the implemented scope: screening of the St. Venant shear stress "
                       "(engine rule)")
CLAUSE_TORSION = "AISC 360-22 H3.3 (not implemented)"
TORSION_NEGLIGIBLE = 0.01               # engine rule (non-HSS members): tau_t <= 1 % of 0.6 Fy
_EPS = 1.0e-9                           # relative offset to both sides of the point where Pr/Pc = 0.2


# ============================================================================== pure functions
def h1_interaction(Pr: float, Pc: float, Mrx: float, Mcx: float, Mry: float = 0.0, Mcy: float = math.inf):
    """Eq. H1-1a (Pr/Pc >= 0.2) or Eq. H1-1b -> (value, equation).  All terms positive."""
    axial = abs(Pr) / Pc
    flexure = abs(Mrx) / Mcx + abs(Mry) / Mcy
    if axial >= 0.2:
        return axial + 8.0 / 9.0 * flexure, "H1-1a"                 # Eq. H1-1a
    return axial / 2.0 + flexure, "H1-1b"                           # Eq. H1-1b


def cm_a_8_4(M1: float, M2: float) -> float:
    """Eq. A-8-4: Cm = 0.6 - 0.4 (M1/M2) for a beam-column WITHOUT transverse loading between supports in
    the plane of bending.  ``M1``, ``M2``: the end moments as SIGNED station moments (same sign convention at
    both ends); |M2| >= |M1| is arranged here.  With that convention equal signs mean single curvature, for
    which the Specification's ratio M1/M2 is negative."""
    if abs(M1) > abs(M2):
        M1, M2 = M2, M1
    if M2 == 0.0:
        raise ValueError("Eq. A-8-4 is undefined when both end moments are zero")
    return 0.6 - 0.4 * (-(M1 / M2))


def pe1_a_8_5(EI_star: float, Lc1: float) -> float:
    """Eq. A-8-5: Pe1 = pi^2 EI* / Lc1^2 (EI* = 0.8 tau_b EI with the direct analysis method, else EI)."""
    return math.pi ** 2 * EI_star / Lc1 ** 2


def b1_a_8_3(Cm: float, alpha: float, Pr: float, Pe1: float) -> float:
    """Eq. A-8-3: B1 = Cm / (1 - alpha Pr / Pe1) >= 1; ``math.inf`` when alpha Pr >= Pe1 (not covered by the
    equation: the member is unstable)."""
    den = 1.0 - alpha * Pr / Pe1
    return math.inf if den <= 0.0 else max(1.0, Cm / den)


def torsional_shear_stress(section, T: float):
    """St. Venant shear stress estimate (module docstring) -> (tau, formula) or (None, reason)."""
    d = section.dims
    if section.shape == I_SHAPE:
        if positive(section.J) and "tf" in d and "tw" in d:
            return abs(T) * max(d["tf"], d["tw"]) / section.J, "tau = T max(tf, tw) / J"
        return None, "J, tf and tw are needed"
    if section.shape in (RECT_HSS, BOX):
        if all(k in d for k in ("H", "B", "t")):
            return abs(T) / (2.0 * (d["H"] - d["t"]) * (d["B"] - d["t"]) * d["t"]), "tau = T / (2 (H - t)(B - t) t)"
        return None, "H, B and t are needed"
    if section.shape == ROUND_HSS:
        if all(k in d for k in ("D", "t")):
            return abs(T) / (2.0 * math.pi * (d["D"] - d["t"]) ** 2 / 4.0 * d["t"]), "tau = T / (2 pi (D - t)^2/4 t)"
        return None, "D and t are needed"
    return None, section.reason or "section outside the implemented scope"


# ============================================================================== H1
def _axial_strength(ctx: DesignContext, demand: Demand, kind: str):
    """-> (Pc, governing limit state, blocked reason)."""
    if kind == "c":
        checks = [c for fn in (e_compression.flexural_buckling_major, e_compression.flexural_buckling_minor,
                               e_compression.torsional_buckling) for c in fn(ctx, demand)]
    else:
        checks = [c for fn in (d_tension.yielding, d_tension.rupture) for c in fn(ctx, demand)]
    bad = [c for c in checks if c.status != OK]
    if bad:
        return None, "", f"{bad[0].name}: {bad[0].reason}"
    c = min(checks, key=lambda c: c.capacity)
    return c.capacity, c.name, ""


def interaction(ctx: DesignContext, demand: Demand) -> list:
    """H1.1 / H1.2: Eq. H1-1a / H1-1b at every station and between stations (policy in the module docstring)."""
    mo = f_flexure.moments(demand)
    if mo is None or ctx.section.shape is None:
        return []
    round_ = ctx.section.shape == ROUND_HSS
    if mo.x is not None:
        f = np.asarray(demand.extra["forces"], float)
        x0 = float(mo.x[0])
        xs, N = mo.x - x0, f[:, 0]
        mx, my = f[:, 5], f[:, 4]                                   # signed station moments
    else:                                                           # numbers: the maxima taken as concurrent
        xs = np.array([np.nan, np.nan])
        N = np.array([demand.Pt, -demand.Pc])
        mx, my = (np.full(2, mo.Mr), np.zeros(2)) if round_ else (np.full(2, mo.Mrx), np.full(2, mo.Mry))
    # whether there is a moment is decided with the member maxima of Chapter F (which include the maxima
    # BETWEEN stations), not with the station values alone
    has_mx = (mo.Mr if round_ else mo.Mrx) > 0.0
    has_my = (not round_) and mo.Mry > 0.0
    has_n = bool(np.any(N != 0.0))
    if not (has_mx or has_my) or not (has_n or (has_mx and has_my)):
        return []
    # --- available flexural strengths (Chapter F), governing over limit states and unbraced segments
    need = {}
    if round_:
        need["x"] = f_flexure.axis_strength(ctx, demand, "r")
    else:
        if has_mx:
            need["x"] = f_flexure.axis_strength(ctx, demand, "x")
        if has_my:
            need["y"] = f_flexure.axis_strength(ctx, demand, "y")
    Mcx = need["x"].Mc if "x" in need else math.inf
    Mcy = need["y"].Mc if "y" in need else math.inf
    flex_blocked = [f"{_axis_name(a, round_)}: {r.blocked}" for a, r in need.items() if r.Mc is None]
    # --- available axial strengths (Chapter E / D) of the kinds of axial force present
    axial = {kind: _axial_strength(ctx, demand, kind)
             for kind, present in (("c", np.any(N < 0.0)), ("t", np.any(N > 0.0))) if present}
    # --- evaluation points between the stations (the interaction can peak there)
    if mo.x is not None and not flex_blocked:
        extra = _between_stations(mo, N, round_, Mcx, Mcy, [s[0] for s in axial.values() if s[0]])
        if extra:
            ex, en, emx, emy = (np.array(v, float) for v in zip(*extra))
            xs, N = np.concatenate([xs, ex - x0]), np.concatenate([N, en])
            mx, my = np.concatenate([mx, emx]), np.concatenate([my, emy])
    Mx, My = (np.hypot(mx, my), np.zeros(len(xs))) if round_ else (np.abs(mx), np.abs(my))
    first_order = (demand.extra or {}).get("analysisType") == "firstOrder"
    out = []
    groups = [("c", N < 0.0), ("t", N > 0.0)]
    zero = N == 0.0
    if not np.any(N < 0.0) and not np.any(N > 0.0):
        groups = [("c", zero)]                                      # biaxial flexure without axial force
    else:                                                           # a point without axial force belongs to both
        groups = [(kind, mask | zero) if np.any(mask) else (kind, mask) for kind, mask in groups]
    for kind, mask in groups:
        if not np.any(mask):
            continue
        name, base = NAME_H1[kind], CLAUSE_H1[kind]
        idx = np.flatnonzero(mask)
        Pr_all = np.abs(N[idx])
        if not (np.any(Mx[idx] > 0.0) or np.any(My[idx] > 0.0)):
            continue                                                # axial force only in this group: Chapter D / E
        Pc, p_name, p_blocked = axial[kind] if np.any(Pr_all > 0.0) and kind in axial else (math.inf, "", "")
        blocked = flex_blocked + ([f"available axial strength: {p_blocked}"] if p_blocked else [])
        if blocked:
            out.append(not_checked(name, base, "a strength needed by the interaction is not available -- "
                                   + "; ".join(blocked), ctx, demand=None, dimension=NONE,
                                   combination=demand.combination))
            continue
        best = None
        for k in idx:
            value, eq = h1_interaction(abs(N[k]), Pc, Mx[k], Mcx, My[k], Mcy)
            if best is None or value > best[0]:
                best = (value, eq, int(k))
        value, eq, k = best
        Pr = float(abs(N[k]))
        notes = ["evaluated at every station and at the stationary points of the interaction between stations "
                 "(moments: cubic through the station values and slopes; axial force: linear) with the "
                 "concurrent Pr, Mrx, Mry against the member's governing available strengths (engine policy; "
                 "the Specification does not prescribe the location)"]
        if mo.x is None:
            notes[0] = "the given maxima of Pr, Mrx, Mry are taken as concurrent"
        if kind == "c" and first_order and Pr > 0.0:
            notes.append("required strengths from a FIRST-ORDER analysis: AISC 360-22 C1 and H1 require "
                         "second-order effects (P-Delta and P-delta); the B1/B2 amplification of Appendix 8 is "
                         "not applied")
        elif first_order:
            notes.append("required strengths from a first-order analysis (AISC 360-22 C1 requires second-order "
                         "effects in the analysis of the structure)")
        if round_:
            notes.append("round section: Mrx is the resultant moment, one flexural term")
        inputs = {"Pc": (None if math.isinf(Pc) else Pc, FORCE, f"derived: {p_name}" if p_name else "not needed "
                         "(no axial force)"),
                  "Mcx": (None if math.isinf(Mcx) else Mcx, MOMENT,
                          f"derived: {need['x'].governing}" if "x" in need else "not needed (no moment)")}
        if not round_:
            inputs["Mcy"] = (None if math.isinf(Mcy) else Mcy, MOMENT,
                             f"derived: {need['y'].governing}" if "y" in need else "not needed (no moment)")
        details = {"Pr": (Pr, FORCE), "Mrx": (float(Mx[k]), MOMENT), "Mry": (float(My[k]), MOMENT),
                   "Pr/Pc": (0.0 if math.isinf(Pc) else Pr / Pc, NONE),
                   "Mrx/Mcx": (float(Mx[k]) / Mcx, NONE), "Mry/Mcy": (float(My[k]) / Mcy, NONE),
                   "equation": (eq, TEXT)}
        chapter = "Chapter E" if kind == "c" else "Chapter D"
        out.append(DesignCheck(
            name=name, clause=f"{base}, Eq. {eq}; {chapter}; Chapter F", demand=value, capacity=1.0, ratio=value,
            passed=bool(value <= 1.0), combination=demand.combination,
            x=None if math.isnan(xs[k]) else float(xs[k]), dimension=NONE, details=details, notes=notes,
            status=OK, method=ctx.method, inputs={**ctx.inputs("method"), **inputs}))
    return out


def _between_stations(mo, N, round_: bool, Mcx: float, Mcy: float, Pcs: list) -> list:
    """Points between the stations where the interaction value can exceed its station values ->
    [(x, N, Mx, My)] (x as the stations, signed values).

    Derivation (no reference used).  Between two stations the moments are the cubics of
    :class:`f_flexure.Diagram` and the axial force is taken as linear, so with fixed signs every form of the
    interaction, a |N| + b |Mx| + c |My| with (a, b, c) = (1/Pc, 8/(9 Mcx), 8/(9 Mcy)) (Eq. H1-1a) or
    (1/(2 Pc), 1/Mcx, 1/Mcy) (Eq. H1-1b), is a cubic g(s); a maximum of the interaction inside the piece is a
    root of the quadratic g'(s) = 0 for one of the sign combinations (a kink where a term changes sign is a
    minimum of that term, never a maximum).  All such roots are returned as evaluation points; a superfluous
    point is harmless because the interaction itself is evaluated there.

    Round sections (one flexural term, the resultant sqrt(q), q = Mx^2 + My^2): the stationary points of q
    (:func:`f_flexure.resultant_roots`) and, when the axial force varies inside the piece, the real roots of
    the polynomial obtained by squaring g'(s) = 0 (see the code).

    Also returned: both sides of the point where Pr/Pc = 0.2 (the two equations differ there) and the point
    where the axial force changes sign (the end of the compression and of the tension part).
    """
    out = []
    cx = 0.0 if math.isinf(Mcx) else 1.0 / Mcx
    cy = 0.0 if math.isinf(Mcy) else 1.0 / Mcy
    weights = [(0.0, 1.0)]                                          # (axial weight, moment weight)
    for Pc in Pcs:
        weights += [(1.0 / Pc, 8.0 / 9.0), (0.5 / Pc, 1.0)]         # Eq. H1-1a, Eq. H1-1b
    for (k, xk, h, ax), (_, _, _, ay) in zip(mo.Mx.cubics(), mo.My.cubics()):
        dN = float(N[k + 1] - N[k])
        if round_:
            roots = set(f_flexure.resultant_roots(ax, ay))
            if dN != 0.0 and cx > 0.0:
                # g(s) = +-a N(s) + b sqrt(q(s)), q = Mx^2 + My^2:  g' = 0  <=>  b q' = -+ 2 a N' sqrt(q);
                # squared: b^2 q'^2 - 4 a^2 N'^2 q = 0, a polynomial of degree 10 (both signs at once)
                px, py = np.poly1d(ax), np.poly1d(ay)
                q = px * px + py * py
                for wa, wm in weights:
                    if wa != 0.0:
                        poly = (wm * cx) ** 2 * q.deriv() * q.deriv() - 4.0 * (wa * dN) ** 2 * q
                        roots.update(float(r.real) for r in np.roots(poly.coeffs)
                                     if abs(r.imag) <= 1.0e-9 * max(1.0, abs(r.real)) and 0.0 < r.real < 1.0)
        else:
            roots = set()
            dx = (3.0 * ax[0], 2.0 * ax[1], ax[2])                  # d/ds of the cubic
            dy = (3.0 * ay[0], 2.0 * ay[1], ay[2])
            for wa, wm in weights:
                for sn in ((1.0, -1.0) if wa != 0.0 and dN != 0.0 else (0.0,)):
                    for sy in (1.0, -1.0):
                        q = [wm * (cx * dx[i] + sy * cy * dy[i]) for i in range(3)]
                        q[2] += sn * wa * dN
                        roots.update(s for s in f_flexure._quadratic_roots(*q) if 0.0 < s < 1.0)
        s_zero = None
        if dN != 0.0:
            # where Pr/Pc = 0.2: Eq. H1-1b (below) and H1-1a (from 0.2) give different values there, so the
            # interaction is discontinuous; both sides of the point are evaluated (relative offset _EPS)
            for Pc in Pcs:
                for sign in (1.0, -1.0):
                    s02 = (sign * 0.2 * Pc - float(N[k])) / dN
                    roots.update(s for s in (s02 - _EPS, s02, s02 + _EPS) if 0.0 < s < 1.0)
            if float(N[k]) * float(N[k + 1]) < 0.0:                 # the axial force changes sign inside the piece:
                s_zero = -float(N[k]) / dN                          # the end of the compression / tension parts
                roots.add(s_zero)
        for s in sorted(roots):
            out.append((xk + s * h, 0.0 if s == s_zero else float(N[k]) + s * dN, float(np.polyval(ax, s)),
                        float(np.polyval(ay, s))))
    return out


def _axis_name(axis: str, round_: bool) -> str:
    return "flexure (resultant moment)" if round_ else f"flexure, {'major' if axis == 'x' else 'minor'} axis"


# ============================================================================== H3.1: pure functions
def hss_c_round(D: float, t: float) -> float:
    """HSS torsional constant of a round HSS: the polar moment of inertia divided by the radius,
    C = pi (D^4 - Di^4) / (32 D/2) with Di = D - 2 t (Commentary H3.1, Eq. C-H3-1, first expression)."""
    Di = D - 2.0 * t
    return math.pi * (D ** 4 - Di ** 4) / (32.0 * D / 2.0)


def hss_c_round_user_note(D: float, t: float) -> float:
    """User Note of H3.1 (= the approximate, second expression of Eq. C-H3-1): C = pi (D - t)^2 t / 2."""
    return math.pi * (D - t) ** 2 * t / 2.0


def hss_c_rect(B: float, H: float, t: float) -> float:
    """User Note of H3.1 (= Commentary Eq. C-H3-3): C = 2 (B - t)(H - t) t - 4.5 (4 - pi) t^3."""
    return 2.0 * (B - t) * (H - t) * t - 4.5 * (4.0 - math.pi) * t ** 3


def fcr_round_h3(E: float, Fy: float, D_over_t: float, L_over_D: float | None):
    """H3.1(a): Fcr = the larger of Eq. H3-2a and H3-2b, not more than 0.6 Fy ->
    (Fcr, value of Eq. H3-2a or None, value of Eq. H3-2b, branch) with branch = "H3-2a", "H3-2b" or
    "0.6 Fy".  ``L_over_D = None``: Eq. H3-2a is not evaluated (Fcr is then a lower bound)."""
    fb = 0.60 * E / D_over_t ** 1.5                                 # Eq. H3-2b
    fa = None
    if L_over_D is not None and L_over_D > 0.0:
        fa = 1.23 * E / (math.sqrt(L_over_D) * D_over_t ** 1.25)    # Eq. H3-2a
    larger, branch = (fa, "H3-2a") if fa is not None and fa > fb else (fb, "H3-2b")
    if larger >= 0.6 * Fy:
        return 0.6 * Fy, fa, fb, "0.6 Fy"
    return larger, fa, fb, branch


def fcr_rect_h3(E: float, Fy: float, h_over_t: float):
    """H3.1(b) -> (Fcr, equation); (None, "") when h/t > 260 (no critical stress is given)."""
    root = math.sqrt(E / Fy)
    if h_over_t <= 2.45 * root:
        return 0.6 * Fy, "H3-3"                                     # Eq. H3-3
    if h_over_t <= 3.07 * root:
        return 0.6 * Fy * (2.45 * root) / h_over_t, "H3-4"          # Eq. H3-4
    if h_over_t <= 260.0:
        return 0.458 * math.pi ** 2 * E / h_over_t ** 2, "H3-5"     # Eq. H3-5
    return None, ""


def h3_interaction(Pr: float, Pc: float, Mrx: float, Mcx: float, Mry: float, Mcy: float,
                   Vr_over_Vc: float, Tr: float, Tc: float) -> float:
    """Eq. H3-6: (Pr/Pc + Mrx/Mcx + Mry/Mcy) + (Vr/Vc + Tr/Tc)^2, all terms positive (User Note of H3.2).
    ``Vr_over_Vc``: the larger value for the x- or y-axis (H3.2)."""
    return (abs(Pr) / Pc + abs(Mrx) / Mcx + abs(Mry) / Mcy) + (abs(Vr_over_Vc) + abs(Tr) / Tc) ** 2


# ============================================================================== H3.1: torsional strength of HSS
def torsional_strength(ctx: DesignContext, demand: Demand, mo=None) -> DesignCheck:
    """H3.1: the check "torsional strength" of a round or rectangular HSS (module docstring)."""
    mo = mo if mo is not None else f_flexure.moments(demand)
    Tr, x_Tr = (mo.Tr, mo.x_Tr) if mo is not None else (0.0, None)
    sec = ctx.section
    kw = dict(demand=Tr, dimension=MOMENT, combination=demand.combination, x=x_Tr)
    miss = missing(ctx, "E", "Fy")
    if miss:
        return not_checked(NAME_T, CLAUSE_H31, f"no {' and '.join(miss)} (material or design variable)", ctx, **kw)
    E, Fy = ctx.E, ctx.Fy
    notes = [*sec.notes]
    if sec.shape == RECT_HSS:
        walls = [sec.elements["wall_y"], sec.elements["wall_z"]]
        if any(w.ratio is None for w in walls):
            return not_checked(NAME_T, CLAUSE_H31 + "(b)", f"section {sec.id!r}: the flat width-to-thickness "
                               "ratios of the walls are not available", ctx, **kw)
        # the LONGER side: by the flat widths when both are known, else by the ratios (one wall thickness)
        key = (lambda w: w.width) if all(w.width is not None for w in walls) else (lambda w: w.ratio)
        wall = max(walls, key=key)
        lam = wall.ratio
        Fcr, eq = fcr_rect_h3(E, Fy, lam)
        root = math.sqrt(E / Fy)
        details = {"h/t (longer side)": (lam, NONE), "width definition": (wall.definition, TEXT),
                   "2.45 sqrt(E/Fy)": (2.45 * root, NONE), "3.07 sqrt(E/Fy)": (3.07 * root, NONE)}
        inputs = {**ctx.inputs("E", "Fy"), **sec.inputs("shape"), "h/t": (lam, NONE, wall.source)}
        if Fcr is None:
            return not_checked(NAME_T, CLAUSE_H31 + "(b)", f"h/t = {lam:.4g} of the longer side exceeds 260: "
                               "AISC 360-22 H3.1(b) gives no critical stress", ctx, inputs=inputs,
                               details=details, **kw)
        clause = f"{CLAUSE_H31}(b), Eq. H3-1, {eq}"
        details[f"Fcr (Eq. {eq})"] = (Fcr, STRESS)
        d = sec.dims
        user_note = hss_c_rect(d["B"], d["H"], d["t"]) if all(k in d for k in ("B", "H", "t")) else None
        if positive(sec.C):
            C = sec.C
            inputs["C"] = (C, MODULUS, sec.source("C"))
            if user_note is not None:
                details["C by the User Note of H3.1 (not used)"] = (user_note, MODULUS)
        elif user_note is not None and user_note > 0.0:
            C = user_note
            clause += "; H3.1 User Note for C, Eq. C-H3-3"
            inputs.update(sec.inputs("H", "B"))
            inputs["t"] = (d["t"], LENGTH, sec.source("t"))
            details["C = 2 (B - t)(H - t) t - 4.5 (4 - pi) t^3 (User Note of H3.1)"] = (C, MODULUS)
            notes.append("HSS torsional constant C from the User Note of AISC 360-22 H3.1 (Commentary Eq. "
                         "C-H3-3: corner radius 2 t assumed); no listed value was given")
        else:
            return not_checked(NAME_T, clause, f"section {sec.id!r}: the HSS torsional constant C is not given "
                               "and H, B, t to derive it are not available", ctx, inputs=inputs, details=details,
                               **kw)
    elif sec.shape == ROUND_HSS:
        wall = sec.elements["wall"]
        if wall.ratio is None:
            return not_checked(NAME_T, CLAUSE_H31 + "(a)", f"section {sec.id!r}: D/t is not available", ctx, **kw)
        lam, D, t = wall.ratio, wall.width, wall.thickness
        L_D = ctx.L / D if positive(D) and positive(ctx.L) else None
        Fcr, fa, fb, branch = fcr_round_h3(E, Fy, lam, L_D)
        details = {"D/t": (lam, NONE), "Fcr (Eq. H3-2b)": (fb, STRESS), "0.6 Fy": (0.6 * Fy, STRESS)}
        inputs = {**ctx.inputs("E", "Fy", "L"), **sec.inputs("shape"), "D/t": (lam, NONE, wall.source)}
        if fa is not None:
            details["L/D"] = (L_D, NONE)
            details["Fcr (Eq. H3-2a)"] = (fa, STRESS)
        if branch == "0.6 Fy":
            clause = f"{CLAUSE_H31}(a), Eq. H3-1 with Fcr = 0.6 Fy"
            if fa is None:
                notes.append("Eq. H3-2b alone reaches 0.6 Fy: Fcr = 0.6 Fy whatever L/D is")
        else:
            clause = f"{CLAUSE_H31}(a), Eq. H3-1, {branch}"
            if fa is None:
                notes.append("Eq. H3-2a not credited (the outside diameter D is not given): Fcr = Eq. H3-2b, a "
                             "lower bound of the larger of Eq. H3-2a and H3-2b")
        notes.append("L of Eq. H3-2a is the length of the design member")
        details["Fcr"] = (Fcr, STRESS)
        derived = hss_c_round(D, t) if positive(D) and positive(t) and D > 2.0 * t else None
        if positive(sec.C):
            C = sec.C
            inputs["C"] = (C, MODULUS, sec.source("C"))
            if derived is not None:
                details["C = pi (D^4 - Di^4)/(32 D/2) (not used)"] = (derived, MODULUS)
        elif derived is not None:
            C = derived
            clause += "; Commentary H3.1, Eq. C-H3-1"
            inputs["D"] = (D, LENGTH, sec.source("D"))
            inputs["t"] = (t, LENGTH, sec.source("t"))
            details["C = pi (D^4 - Di^4)/(32 D/2), Di = D - 2 t (Commentary Eq. C-H3-1)"] = (C, MODULUS)
            details["C by the User Note of H3.1, pi (D - t)^2 t / 2 (not used)"] = (hss_c_round_user_note(D, t),
                                                                                   MODULUS)
            notes.append("HSS torsional constant C = polar moment of inertia / radius (Commentary Eq. C-H3-1); "
                         "the User Note of AISC 360-22 H3.1 gives the approximation pi (D - t)^2 t / 2, which is "
                         "larger and is not used; no listed value was given")
        else:
            return not_checked(NAME_T, clause, f"section {sec.id!r}: the HSS torsional constant C is not given "
                               "and D, t to derive it are not available", ctx, inputs=inputs, details=details, **kw)
    else:
        return not_checked(NAME_T, CLAUSE_H31, "AISC 360-22 H3.1 applies to round and rectangular HSS only", ctx,
                           **kw)
    Tn = Fcr * C                                                    # Eq. H3-1
    details["Tn = Fcr C (Eq. H3-1)"] = (Tn, MOMENT)
    return strength_check(NAME_T, clause, ctx, nominal=Tn, phi=PHI_T, omega=OMEGA_T, inputs=inputs,
                          details=details, notes=notes, **kw)


# ============================================================================== H3.2: Eq. H3-6
_GOLD = (math.sqrt(5.0) - 1.0) / 2.0
_SUBDIVISIONS = 16


def _maximum(g, lo: float, hi: float):
    """Largest value of ``g`` on [lo, hi] -> (value, s): the ends, ``_SUBDIVISIONS`` equal subdivisions and a
    golden-section search between the neighbours of the best sample (module docstring)."""
    pts = [lo + (hi - lo) * i / _SUBDIVISIONS for i in range(_SUBDIVISIONS + 1)] if hi > lo else [lo]
    vals = [g(s) for s in pts]
    k = max(range(len(pts)), key=vals.__getitem__)
    best = (vals[k], pts[k])
    a, b = pts[max(k - 1, 0)], pts[min(k + 1, len(pts) - 1)]
    if b > a:
        c, d = b - _GOLD * (b - a), a + _GOLD * (b - a)
        gc, gd = g(c), g(d)
        for _ in range(60):
            if gc >= gd:
                b, d, gd = d, c, gc
                c = b - _GOLD * (b - a)
                gc = g(c)
            else:
                a, c, gc = c, d, gd
                d = a + _GOLD * (b - a)
                gd = g(d)
        for v, s in ((gc, c), (gd, d)):
            if v > best[0]:
                best = (v, s)
    return best


def _h3_points(mo, f, limit: float, value) -> tuple:
    """Largest value of Eq. H3-6 over the part of the member with |T| >= ``limit`` -> (value, x, forces
    (N, Vy, Vz, T, My, Mz) there) or None.  ``value(forces)`` evaluates the equation."""
    x = mo.x
    best = None

    def take(v, xs, forces):
        nonlocal best
        if best is None or v > best[0]:
            best = (v, float(xs), tuple(float(q) for q in forces))

    for k in range(len(x)):                                         # every station of that part
        if abs(f[k, 3]) >= limit:
            take(value(f[k]), x[k], f[k])
    cubics = {k: (cx, cy) for (k, _, _, cx), (_, _, _, cy) in zip(mo.Mx.cubics(), mo.My.cubics())}
    for k, (cx, cy) in cubics.items():
        h = float(x[k + 1] - x[k])
        f0, f1 = f[k], f[k + 1]
        T0, dT = float(f0[3]), float(f1[3] - f0[3])

        def forces(s):
            lin = f0 + s * (f1 - f0)
            return (lin[0], lin[1], lin[2], lin[3], float(np.polyval(cy, s)), float(np.polyval(cx, s)))

        for sign in (1.0, -1.0):                                    # the part with sign * T >= limit
            a0, a1 = sign * T0 - limit, sign * (T0 + dT) - limit
            if a0 < 0.0 and a1 < 0.0:
                continue
            lo, hi = 0.0, 1.0
            if a0 < 0.0:
                lo = a0 / (a0 - a1)                                 # T reaches the threshold inside the piece
            elif a1 < 0.0:
                hi = a0 / (a0 - a1)
            v, s = _maximum(lambda q: value(forces(q)), lo, hi)
            take(v, x[k] + s * h, forces(s))
    return best


def _h3_interaction(ctx: DesignContext, demand: Demand, mo, Tc: float, t_check: DesignCheck) -> DesignCheck:
    """H3.2: Eq. H3-6 where Tr >= 0.2 Tc (policy in the module docstring)."""
    round_ = ctx.section.shape == ROUND_HSS
    combination = demand.combination
    limit = H32_THRESHOLD * Tc
    has_mx = (mo.Mr if round_ else mo.Mrx) > 0.0
    has_my = (not round_) and mo.Mry > 0.0
    # --- available strengths: flexure (Chapter F), axial (Chapter D / E), shear (Chapter G)
    need = {}
    if has_mx:
        need["x"] = f_flexure.axis_strength(ctx, demand, "r" if round_ else "x")
    if has_my:
        need["y"] = f_flexure.axis_strength(ctx, demand, "y")
    Mcx = need["x"].Mc if "x" in need else math.inf
    Mcy = need["y"].Mc if "y" in need else math.inf
    blocked = [f"{_axis_name(a, round_)}: {r.blocked}" for a, r in need.items() if r.Mc is None]
    if mo.x is not None:
        f = np.asarray(demand.extra["forces"], float)
        N = f[:, 0]
    else:                                                           # numbers: the maxima taken as concurrent
        vy, vz = (demand.V, 0.0) if round_ else (demand.Vy, demand.Vz)
        mx, my = (mo.Mr, 0.0) if round_ else (mo.Mrx, mo.Mry)
        f = np.array([[n, vy, vz, mo.Tr, my, mx] for n in ((demand.Pt, -demand.Pc) if demand.Pt and demand.Pc
                                                           else (demand.Pt - demand.Pc,))])
        N = f[:, 0]
    axial = {kind: _axial_strength(ctx, demand, kind)
             for kind, present in (("c", np.any(N < 0.0)), ("t", np.any(N > 0.0))) if present}
    blocked += [f"available axial strength: {b}" for _, _, b in axial.values() if b]
    shear = {c.name: c for c in g_shear.shear(ctx, demand)}
    Vc = {}
    for key, name in ((("r", g_shear.NAME_V),) if round_ else (("y", g_shear.NAME_VY), ("z", g_shear.NAME_VZ))):
        c = shear[name]
        if c.status == OK:
            Vc[key] = c.capacity
        elif c.demand:
            blocked.append(f"{name}: {c.reason}")
        else:
            Vc[key] = math.inf                                      # no shear in this direction
    if blocked:
        return not_checked(NAME_H3, f"{CLAUSE_H32}, Eq. H3-6", "a strength needed by the interaction is not "
                           "available -- " + "; ".join(blocked), ctx, demand=None, dimension=NONE,
                           combination=combination)
    Pc = {kind: v[0] for kind, v in axial.items()}

    def terms(q):
        n, vy, vz, T, my, mz = q
        pc = math.inf if n == 0.0 else Pc["c" if n < 0.0 else "t"]
        if round_:
            mrx, mry, v = math.hypot(mz, my), 0.0, math.hypot(vy, vz) / Vc["r"]
        else:
            mrx, mry, v = abs(mz), abs(my), max(abs(vy) / Vc["y"], abs(vz) / Vc["z"])
        return abs(n), pc, mrx, mry, v, abs(T)

    def value(q):
        pr, pc, mrx, mry, v, T = terms(q)
        return h3_interaction(pr, pc, mrx, Mcx, mry, Mcy, v, T, Tc)

    if mo.x is not None:
        best = _h3_points(mo, f, limit, value)
        x0 = float(mo.x[0])
    else:
        best = max(((value(q), None, tuple(float(v) for v in q)) for q in f), key=lambda b: b[0])
        x0 = 0.0
    val, xs, q = float(best[0]), best[1], best[2]
    pr, pc, mrx, mry, v, T = (float(z) for z in terms(q))
    notes = ["Eq. H3-6 is evaluated with the concurrent Pr, Mrx, Mry, Vr, Tr at every station where "
             "Tr >= 0.2 Tc, at the points where Tr = 0.2 Tc and at its maximum between stations inside that "
             "part (moments: cubic through the station values and slopes; N, V, T: linear), against the "
             "member's governing available strengths; the 20 % threshold of H3.2 is applied point by point, as "
             "in Example H.5C of the AISC Design Examples v16.0 (engine policy; the part of the member with "
             "Tr < 0.2 Tc is covered by H1 and by the checks of Chapters D to G)"]
    if mo.x is None:
        notes[0] = "the given maxima of Pr, Mrx, Mry, Vr, Tr are taken as concurrent"
    if pr == 0.0 and mrx == 0.0 and mry == 0.0:
        notes.append("no axial force or moment at the governing point: the Commentary to H3.2 says that the "
                     "squared term then under-states the interaction; Vr/Vc + Tr/Tc itself is "
                     f"{v + T / Tc:.4g} (whether the limit 1.0 is met is the same for both)")
    first_order = (demand.extra or {}).get("analysisType") == "firstOrder"
    if first_order:
        notes.append("required strengths from a FIRST-ORDER analysis: AISC 360-22 C1 requires second-order "
                     "effects (the Commentary to H3.2 repeats it for Mr with axial compression); the B1/B2 "
                     "amplification of Appendix 8 is not applied")
    if round_:
        notes.append("round section: Mrx is the resultant moment (one flexural term) and Vr the resultant shear")
    else:
        notes.append("Vr/Vc is the larger of the values for shear along local y and along local z (H3.2)")
    kind = "c" if q[0] < 0.0 else "t"
    inputs = {"Pc": (None if math.isinf(pc) else pc, FORCE,
                     f"derived: {axial[kind][1]}" if not math.isinf(pc) else "not needed (no axial force)"),
              "Mcx": (None if math.isinf(Mcx) else Mcx, MOMENT,
                      f"derived: {need['x'].governing}" if "x" in need else "not needed (no moment)")}
    if not round_:
        inputs["Mcy"] = (None if math.isinf(Mcy) else Mcy, MOMENT,
                         f"derived: {need['y'].governing}" if "y" in need else "not needed (no moment)")
    for key, name in ((("r", g_shear.NAME_V),) if round_ else (("y", g_shear.NAME_VY), ("z", g_shear.NAME_VZ))):
        label = "Vc" if round_ else f"Vc{key}"
        inputs[label] = (None if math.isinf(Vc[key]) else Vc[key], FORCE,
                         f"derived: {name}" if not math.isinf(Vc[key]) else "not needed (no shear)")
    inputs["Tc"] = (Tc, MOMENT, f"derived: {t_check.name}")
    details = {"Pr": (pr, FORCE), "Mrx": (mrx, MOMENT), "Mry": (mry, MOMENT), "Tr": (T, MOMENT),
               "Vy": (abs(q[1]), FORCE), "Vz": (abs(q[2]), FORCE),
               "Pr/Pc": (0.0 if math.isinf(pc) else pr / pc, NONE), "Mrx/Mcx": (mrx / Mcx, NONE),
               "Mry/Mcy": (mry / Mcy, NONE), "Vr/Vc": (v, NONE), "Tr/Tc": (T / Tc, NONE),
               "0.2 Tc": (limit, MOMENT), "equation": ("H3-6", TEXT)}
    chapters = ([] if pr == 0.0 else ["Chapter E" if kind == "c" else "Chapter D"]) \
        + (["Chapter F"] if mrx or mry else []) + (["Chapter G"] if v else [])
    return DesignCheck(
        name=NAME_H3, clause="; ".join([f"{CLAUSE_H32}, Eq. H3-6", *chapters]), demand=val, capacity=1.0,
        ratio=val, passed=bool(val <= 1.0), combination=combination, x=None if xs is None else xs - x0,
        dimension=NONE, details=details, notes=notes, status=OK, method=ctx.method,
        inputs={**ctx.inputs("method"), **inputs})


# ============================================================================== torsion
def torsion(ctx: DesignContext, demand: Demand) -> list:
    """The torsion records of one combination (module docstring): HSS -> H3.1 "torsional strength" and
    either the H3.2 record that the torsional effects are neglected (Tr <= 0.2 Tc) or the interaction of
    Eq. H3-6; any other member -> H3.3 is not implemented (:func:`_non_hss_torsion`)."""
    mo = f_flexure.moments(demand)
    if mo is None:
        return []
    ws = _warping_state(demand)
    if mo.Tr == 0.0 and not (ws and ws["present"]):
        return []
    if ctx.section.shape not in (RECT_HSS, ROUND_HSS):
        return _non_hss_torsion(ctx, demand, mo, ws)
    c = torsional_strength(ctx, demand, mo)
    if c.status != OK:
        return [c]
    Tc = c.capacity
    limit = H32_THRESHOLD * Tc
    if mo.Tr <= limit:
        n = limit_check(NAME_T_NEGLECT, f"{CLAUSE_H32} (threshold Tr <= 0.2 Tc)", ctx, value=mo.Tr, limit=limit,
                        dimension=MOMENT, advisory=True,
                        inputs={**ctx.inputs("method"), "Tr": (mo.Tr, MOMENT, "derived: analysis results"),
                                "Tc": (Tc, MOMENT, f"derived: {c.name}")},
                        details={"0.2 Tc": (limit, MOMENT), "Tr/Tc": (mo.Tr / Tc, NONE)},
                        notes=["AISC 360-22 H3.2: the required torsional strength does not exceed 20 % of the "
                               "available torsional strength anywhere along the member, so the torsional "
                               "effects are neglected and the interaction is that of H1 (and the checks of "
                               "Chapters D to G)", "a record of the rule applied, not a pass/fail check"])
        n.combination, n.x = demand.combination, mo.x_Tr
        return [c, n]
    return [c, _h3_interaction(ctx, demand, mo, Tc, c)]


_OUTSIDE = ("torsion in this member is OUTSIDE THE IMPLEMENTED SCOPE: the member is not an HSS, so AISC 360-22 "
            "H3.3 applies, which limits the normal stress (Eq. H3-7), the shear stress (Eq. H3-8) and a buckling "
            "stress 'determined by analysis' (Eq. H3-9) under torsion combined with the other forces; these need "
            "the warping stresses of the cross-section, which the analysis (uniform St. Venant torsion only) "
            "does not give, and a buckling stress for which the Specification has no expression; none of the "
            "three limit states is checked")


_OUTSIDE_WARPING = (
    "torsion in this member is OUTSIDE THE IMPLEMENTED SCOPE: the member is not an HSS, so AISC 360-22 "
    "H3.3 applies, which limits the normal stress (Eq. H3-7), the shear stress (Eq. H3-8) and a buckling "
    "stress 'determined by analysis' (Eq. H3-9) under torsion combined with the other forces. The analysis "
    "was made with warping torsion and gives the bimoment and the St. Venant and warping parts of the torque; "
    "where the record lists stresses computed from them, they are computed quantities only. H3.3 itself is not "
    "implemented (which stresses enter, when the section applies and the buckling stress, for which the "
    "Specification has no expression, are open questions): none of the three limit states is checked")


def _warping_state(demand: Demand):
    """With ``analysis.torsion = "warping"`` (``Demand.extra["torsion"]``): is there any torsion in the
    member -- a St. Venant or warping torque, or a bimoment -- above the zero rule of
    ``design.demands`` (moments against M_ref, the bimoment against M_ref x L)?  A member can carry a
    bimoment and equal and opposite St. Venant and warping torques with NO net torque (beyond the last
    torque of a continuous line), so the torsional moment alone does not tell.  ``None`` without a
    warping-torsion record."""
    e = demand.extra or {}
    t = e.get("torsion")
    if t is None:
        return None
    x = np.asarray(e["x"], float)
    _, mref = force_scales(x, e["forces"])
    L = float(x[-1] - x[0]) if len(x) else 0.0
    peak = {k: float(np.abs(np.asarray(t[k], float)).max(initial=0.0)) for k in ("B", "Tsv", "Tw")}
    present = (peak["Tsv"] > ZERO_FORCE * mref or peak["Tw"] > ZERO_FORCE * mref
               or peak["B"] > ZERO_FORCE * mref * L)
    details = {}
    st = e.get("torsionStresses")
    if st is not None:
        for key, label in (("sigma_w", "warping normal stress at the flange tips"),
                           ("tau_w", "warping shear stress in the flange"),
                           ("tau_t_flange", "St. Venant shear stress in the flange"),
                           ("tau_t_web", "St. Venant shear stress in the web")):
            v = np.asarray(st[key], float)
            k = int(np.argmax(v)) if v.size else 0
            details[f"{label}, largest over the stations (computed, not checked)"] = (
                float(v[k]) if v.size else 0.0, STRESS)
            details[f"{label}: position"] = (float(st["x"][k]) if v.size else 0.0, LENGTH)
    return {"present": bool(present), "peak": peak, "details": details}


def _non_hss_torsion(ctx: DesignContext, demand: Demand, mo, ws=None) -> list:
    """H3.3 is not implemented (module docstring): a torsional moment that is not negligible by the ENGINE
    rule makes the member ``notChecked``; a negligible one is recorded as an advisory screening.  Both
    records say that torsion in the member is outside the implemented scope.  ``ws``: the warping-torsion
    state of :func:`_warping_state` (``analysis.torsion = "warping"``): the records and the rule are the
    same; the torque screened is then the larger of the torsional moment and the St. Venant part of the
    torque (the rule is about the St. Venant shear stress, and with restrained warping a member can
    carry a St. Venant torque without any net torque), and the stresses computed from the analysis are
    listed as information."""
    T = mo.Tr if ws is None else max(mo.Tr, ws["peak"]["Tsv"])
    x_T = mo.x_Tr if ws is None or T == mo.Tr else None
    kw = dict(demand=T, dimension=MOMENT, combination=demand.combination, x=x_T)
    scope = _OUTSIDE if ws is None else _OUTSIDE_WARPING
    if ctx.section.shape == BOX:
        scope += ("; H3.1 and H3.2 are written for HSS and are not applied to a built-up box section")
    rule = (f"engine rule (not an AISC rule): torsion is neglected only when the St. Venant shear stress estimate "
            f"does not exceed {TORSION_NEGLIGIBLE:g} x 0.6 Fy")
    if not positive(ctx.Fy):
        return [not_checked(NAME_TORSION, CLAUSE_TORSION, f"{scope}; no Fy to screen the torsional moment ({rule})",
                            ctx, **kw)]
    tau, how = torsional_shear_stress(ctx.section, T)
    if tau is None:
        return [not_checked(NAME_TORSION, CLAUSE_TORSION, f"{scope}; the torsional shear stress cannot be "
                            f"screened ({how}); {rule}", ctx, **kw)]
    limit = TORSION_NEGLIGIBLE * 0.6 * ctx.Fy
    inputs = {**ctx.inputs("Fy"), "T": (T, MOMENT, "derived: analysis results" if ws is None else
                                        "derived: analysis results (the larger of the torsional moment and the "
                                        "St. Venant part of the torque)")}
    details = {"tau_t": (tau, STRESS), "formula": (how, TEXT), "limit = 0.01 x 0.6 Fy": (limit, STRESS)}
    if ws is not None:
        details.update(ws["details"])
        details["torsional moment T"] = (mo.Tr, MOMENT)
        details["St. Venant part of the torque, largest"] = (ws["peak"]["Tsv"], MOMENT)
    if tau <= limit:
        c = limit_check(NAME_TORSION_SCREEN, CLAUSE_TORSION + "; engine screening rule", ctx, value=tau,
                        limit=limit, dimension=STRESS, advisory=True, inputs=inputs, details=details,
                        notes=["the torsional moment is neglected in the member checks: " + rule, scope,
                               "this record is not a check of AISC 360-22"])
        c.combination, c.x = demand.combination, x_T
        return [c]
    return [not_checked(NAME_TORSION, CLAUSE_TORSION, f"{scope}; the torsional moment is not negligible "
                        f"(tau_t = {tau:.4g} > {limit:.4g}; {rule})", ctx, inputs=inputs, details=details, **kw)]


LIMIT_STATES = (interaction, torsion)


def check(ctx: DesignContext, demand: Demand) -> list:
    """All Chapter H checks of one combination."""
    return [c for fn in LIMIT_STATES for c in fn(ctx, demand)]


__all__ = ["h1_interaction", "cm_a_8_4", "pe1_a_8_5", "b1_a_8_3", "torsional_shear_stress", "interaction",
           "torsion", "torsional_strength", "h3_interaction", "hss_c_round", "hss_c_round_user_note", "hss_c_rect",
           "fcr_round_h3", "fcr_rect_h3", "check", "LIMIT_STATES", "LENGTH"]
