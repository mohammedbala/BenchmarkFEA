"""Warping torsion in the frame: the joint rule, and the torsion of one member with its end conditions.

Theory: docs/THEORY.md section 18.  Two things live here.

``resolve(model)``  the JOINT RULE.  Per member end the file states ``"auto"`` (default), ``"free"`` or
    ``"fixed"``; the resolved condition is

    free         no bimoment at the end (B = 0); the rate of twist psi is an unknown of the member alone
                 and is condensed inside it;
    fixed        no warping (psi = 0); the end carries a bimoment;
    continuous   psi is shared with exactly one other member end at the node (one extra global degree of
                 freedom); the two bimoments balance.

    ``"auto"`` is continuous with the ONE other ``"auto"`` member end at the same node that has the same
    section and material, lies on the same axis (the two members leave the node in opposite directions),
    has the same web plane (local y parallel or antiparallel), no rigid offset at the joined end and a
    rigidly connected twist there -- and only when that end in turn has no other such partner.  Otherwise:
    fixed when the node's support states ``warping: "fixed"``, else free.  A warping-fixed support also
    fixes two ends that would be continuous through it.  Compatibility of the warping displacement
    defines transmission only for that collinear pair; for every other joint it depends on the
    connection detail, which the model does not hold.

    The shared quantity has the same sign in both members whatever their i -> j directions: for a member
    whose local x is reversed, both the twist about local x and the derivative change sign, so
    psi = d(theta_x)/dx is unchanged (and the bimoments B of the two members are then opposite).

``TorsionLink``     the torsion of one member (or piece) as the element sees it: the exact 4x4 member of
    :mod:`benchfea.solve.torsion` with warping-free ends and twist releases / springs condensed in
    closed form, reduced to the external degrees of freedom
    (twist of the node side at i, [psi_i if continuous], twist of the node side at j, [psi_j if continuous]).

Extra global degrees of freedom are numbered after the ``6 * n_nodes`` nodal ones.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..model import RIGID
from ..sections import warping_capable
from .torsion import TorsionMember, stiffness

__all__ = ["WarpingEnd", "WarpingMap", "resolve", "refined_map", "TorsionLink", "LinkRecovery", "member_state",
           "COLLINEAR_TOL", "FREE", "FIXED", "CONTINUOUS"]

FREE, FIXED, CONTINUOUS = "free", "fixed", "continuous"
COLLINEAR_TOL = 1.0e-9        # 1 - |cosine| below which two directions count as parallel
MECHANISM_TOL = 1.0e-12       # as element.MECHANISM_TOL: relative pivot of the condensed block


@dataclass(frozen=True)
class WarpingEnd:
    condition: str                    # "free" | "fixed" | "continuous"
    partner: tuple | None = None      # (member id, "i" | "j") it is continuous with
    dof: int | None = None            # index of the shared warping DOF among the extra DOFs
    source: str = ""                  # "member" | "support" | "auto: <why>"


@dataclass
class WarpingMap:
    """Resolved warping conditions of a model.  ``active`` is False with uniform torsion (then nothing
    else is filled and every member keeps the St. Venant member)."""
    active: bool = False
    ends: dict = field(default_factory=dict)        # (member id, end) -> WarpingEnd, warping-capable members only
    capable: dict = field(default_factory=dict)     # member id -> (bool, reason when not)
    n: int = 0                                      # number of extra global DOFs
    plain: frozenset = frozenset()                  # members forced to the St. Venant member (refined meshes)

    def spec(self, mid: str):
        """(condition_i, condition_j, dof_i, dof_j) of a member whose torsion includes warping, else None."""
        if not self.active or not self.capable.get(mid, (False, ""))[0] or mid in self.plain:
            return None
        a, b = self.ends[(mid, "i")], self.ends[(mid, "j")]
        return a.condition, b.condition, a.dof, b.dof

    def support_ends(self) -> dict:
        """node id -> [(member id, end), ...] fixed by a warping-fixed support."""
        out: dict = {}
        for (mid, end), w in self.ends.items():
            if w.source.startswith("support:"):
                out.setdefault(w.source.split(":", 1)[1], []).append((mid, end))
        return out


def _capable(model, m) -> tuple[bool, str]:
    if m.type != "frame":
        return False, f"a member of type {m.type} transmits no torque"
    sec = model.sections[m.section]
    return warping_capable(sec.family, sec.Cw)


def resolve(model) -> WarpingMap:
    """Apply the joint rule (module docstring) to ``model``."""
    if getattr(model.analysis, "torsion", "uniform") != "warping":
        return WarpingMap(False)
    out = WarpingMap(True)
    at_node: dict[str, list] = {}
    for mid, m in model.members.items():
        out.capable[mid] = _capable(model, m)
        if out.capable[mid][0]:
            at_node.setdefault(m.i, []).append((mid, "i"))
            at_node.setdefault(m.j, []).append((mid, "j"))

    def info(key):
        mid, end = key
        m = model.members[mid]
        R = np.asarray(m.R, float)
        first = end == "i"
        return {"m": m, "stated": m.warping_i if first else m.warping_j,
                "offset": bool(np.any(m.offset_i if first else m.offset_j)),
                "twist": (m.k_end_i if first else m.k_end_j)[3],
                "away": R[0] if first else -R[0], "y": R[1]}

    def joinable(a, b) -> bool:
        return (a["m"].section == b["m"].section and a["m"].material == b["m"].material
                and float(a["away"] @ b["away"]) <= -1.0 + COLLINEAR_TOL
                and abs(float(a["y"] @ b["y"])) >= 1.0 - COLLINEAR_TOL)

    pairs: dict = {}
    why: dict = {}
    for nid, keys in at_node.items():
        inf = {k: info(k) for k in keys}
        cand = [k for k in keys if inf[k]["stated"] == "auto" and not inf[k]["offset"] and inf[k]["twist"] == RIGID]
        partners = {k: [q for q in cand if q != k and joinable(inf[k], inf[q])] for k in cand}
        for k in keys:
            i = inf[k]
            if i["stated"] != "auto":
                continue
            if i["offset"]:
                why[k] = "rigid end offset at this end"
            elif i["twist"] != RIGID:
                why[k] = "the twist of this end is released or spring-connected"
            elif not partners[k]:
                why[k] = ("no other member end at the node with the same section and material, on the same axis, "
                          "with the same web plane")
            elif len(partners[k]) > 1 or len(partners[partners[k][0]]) > 1:
                why[k] = "more than one member end at the node could continue this one"
            else:
                pairs[k] = partners[k][0]
    dof: dict = {}
    for mid in model.members:
        if not out.capable[mid][0]:
            continue
        for end in ("i", "j"):
            k = (mid, end)
            m = model.members[mid]
            nid = m.i if end == "i" else m.j
            stated = m.warping_i if end == "i" else m.warping_j
            sup = model.supports.get(nid)
            sup_fixed = sup is not None and getattr(sup, "warping", "free") == "fixed"
            if stated != "auto":
                out.ends[k] = WarpingEnd(stated, source="member")
            elif sup_fixed:
                out.ends[k] = WarpingEnd(FIXED, source=f"support:{nid}")
            elif k in pairs:
                q = pairs[k]
                if q not in dof:
                    dof[k] = dof[q] = out.n
                    out.n += 1
                out.ends[k] = WarpingEnd(CONTINUOUS, q, dof[k], "auto: continuous with the collinear member end "
                                         f"{q[0]}:{q[1]} of the same section")
            else:
                out.ends[k] = WarpingEnd(FREE, source="auto: " + why[k])
    return out


def refined_map(mesh, base: WarpingMap, plain=()) -> WarpingMap:
    """The warping map of a refined mesh (``refine.Mesh``): the pieces of one member are continuous at
    their internal joints, the original member ends keep their resolved condition (and their shared
    DOFs).  Members in ``plain`` keep the St. Venant member in every piece (used for members with both
    ends free and no torque load, whose warping member IS the St. Venant member)."""
    if not base.active:
        return WarpingMap(False)
    out = WarpingMap(True, n=base.n, plain=frozenset(pid for mid in plain for pid in mesh.pieces[mid]))
    for mid, ids in mesh.pieces.items():
        ok = base.capable.get(mid, (False, ""))
        for pid in ids:
            out.capable[pid] = ok
        if not ok[0]:
            continue
        for k, pid in enumerate(ids):
            for end in ("i", "j"):
                if (end == "i" and k == 0) or (end == "j" and k == len(ids) - 1):
                    out.ends[(pid, end)] = base.ends[(mid, end)]
                elif mid in plain:
                    out.ends[(pid, end)] = WarpingEnd(FREE, source="internal joint of a St. Venant member")
                elif end == "j":
                    out.ends[(pid, "j")] = WarpingEnd(CONTINUOUS, (ids[k + 1], "i"), out.n, "internal joint")
                    out.ends[(ids[k + 1], "i")] = WarpingEnd(CONTINUOUS, (pid, "j"), out.n, "internal joint")
                    out.n += 1
    return out


@dataclass
class LinkRecovery:
    """Torsion of one member for given external displacements."""
    state: object                     # torsion.TorsionState (beam side)
    d: np.ndarray                     # (4,) beam-side (phi_i, psi_i, phi_j, psi_j)
    actions: np.ndarray               # (4,) actions on the flexible member (Mx_i, W_i, Mx_j, W_j), beam side
    external: np.ndarray              # (ne,) actions on the member at its external DOFs (node side)


class TorsionLink:
    """Condensed torsion of one member.

    conditions   ("free" | "fixed" | "continuous") at i and j
    k_twist      twist connection stiffness at i and j (RIGID = inf, 0 = released, k = spring)

    External DOFs, in this order: twist at i (node side), psi_i if continuous, twist at j (node side),
    psi_j if continuous.  ``K`` is the stiffness on them; ``twist`` / ``shared`` hold their positions.

    Condensation (exact).  Unknowns inside the member: the beam-side twist behind a twist spring or
    release (spring stiffness k, k = 0 for a release) and psi at a warping-free end.  With A = K_uu + D
    (D = the spring stiffnesses on the diagonal, 0 for psi) the inside values are
    q_u = A^-1 (D phi_node - K_ur q_r - f_u), and the torque through a spring is evaluated as
    D A^-1 (K_uu phi_node + K_ur q_r + f_u), which has no subtraction of nearly equal numbers for any
    k in [0, inf).  ``A`` is singular exactly when the member can spin without deforming (both twists
    released): ``ValueError``.
    """

    def __init__(self, GJ: float, ECw: float, L: float, conditions=(FREE, FREE), k_twist=(RIGID, RIGID)):
        self.GJ, self.ECw, self.L = float(GJ), float(ECw), float(L)
        self.conditions = tuple(conditions)
        self.k_twist = tuple(float(k) for k in k_twist)
        self.K4 = stiffness(self.GJ, self.ECw, self.L)
        self.owns_stiffness = self.conditions != (FREE, FREE)
        ext, self.twist, self.shared = [], [], []
        self.inner, self.dspring, self.zero = [], [], []
        for end, (phi, psi) in enumerate(((0, 1), (2, 3))):
            self.twist.append(len(ext))
            ext.append(phi)
            if self.k_twist[end] != RIGID:
                self.inner.append(phi)
                self.dspring.append(self.k_twist[end])
            c = self.conditions[end]
            if c == CONTINUOUS:
                self.shared.append(len(ext))
                ext.append(psi)
            elif c == FREE:
                self.inner.append(psi)
                self.dspring.append(0.0)
            elif c == FIXED:
                self.zero.append(psi)
            else:
                raise ValueError(f"unknown warping condition {c!r}")
        self.ext = ext
        self.rest = [a for a in range(4) if a not in self.inner and a not in self.zero]
        self.D = np.array(self.dspring, float)
        self.Ainv = np.zeros((0, 0))
        if self.inner:
            A = self.K4[np.ix_(self.inner, self.inner)] + np.diag(self.D)
            dg = np.sqrt(np.diag(A))
            if not (dg > 0.0).all():
                raise ValueError("twist")
            As = A / np.outer(dg, dg)
            lam = np.linalg.eigvalsh(0.5 * (As + As.T))
            if lam[0] < MECHANISM_TOL * max(lam[-1], 1.0):
                raise ValueError("twist")
            self.Ainv = np.linalg.inv(As) / np.outer(dg, dg)
        ne = len(ext)
        self.K = np.column_stack([self._solve(np.eye(ne)[c], np.zeros(4))[2] for c in range(ne)])

    @property
    def n_shared(self) -> int:
        return len(self.shared)

    def member(self, loads=None) -> TorsionMember:
        """The member with the torque loads of ``loads`` (a ``beam.SpanLoads`` or None)."""
        if loads:
            pts, dst = loads.torque_loads()
            return TorsionMember(self.GJ, self.ECw, self.L, pts, dst)
        return TorsionMember(self.GJ, self.ECw, self.L)

    def _solve(self, e: np.ndarray, f4: np.ndarray):
        """(q, F, Fext): beam-side DOFs, beam-side actions, actions at the external DOFs."""
        K4 = self.K4
        q = np.zeros(4)
        node = np.zeros(4)                                    # node-side twist where a spring sits
        for pos, a in enumerate(self.ext):
            if a in self.inner:
                node[a] = e[pos]
            else:
                q[a] = e[pos]
        u, r = self.inner, self.rest
        if u:
            rhs = self.D * node[u] - K4[np.ix_(u, r)] @ q[r] - f4[u]
            q[u] = self.Ainv @ rhs
        F = K4 @ q + f4
        if u:
            through = self.D * (self.Ainv @ (K4[np.ix_(u, u)] @ node[u] + K4[np.ix_(u, r)] @ q[r] + f4[u]))
            for n, a in enumerate(u):
                F[a] = through[n]                             # torque through the spring; exactly 0 for k = 0
        return q, F, F[self.ext]

    def fixed_end(self, tm: TorsionMember) -> np.ndarray:
        """Actions at the external DOFs with all of them held, for the loads of ``tm``."""
        return self._solve(np.zeros(len(self.ext)), tm.f)[2]

    def recover(self, e, tm: TorsionMember) -> LinkRecovery:
        q, F, Fext = self._solve(np.asarray(e, float), tm.f)
        return LinkRecovery(tm.state(q, actions=F), q, F, Fext)


def member_state(model, results, combination_id: str, member_id: str):
    """The closed-form torsion field (``torsion.TorsionState``) of one member of a finished analysis, to
    evaluate phi, psi, B, Tsv, Tw at ANY position.  Built from the stored end values and the member's torque loads of the
    combination; returns None for a member with uniform torsion.  Values are those of the results
    (second-order results are already divided by ``analysis.alpha``)."""
    from .loads import combination_loads
    mr = results.combinations[combination_id].members[member_id]
    tr = getattr(mr, "torsion", None)
    if tr is None:
        return None
    span = combination_loads(model, model.combinations[combination_id]).member.get(member_id)
    pts, dst = span.torque_loads() if span else ((), ())
    tm = TorsionMember(tr.GJ, tr.ECw, float(model.members[member_id].length), pts, dst)
    d = np.array([tr.rx[0], tr.psi[0], tr.rx[-1], tr.psi[-1]])
    actions = np.array([mr.end_forces[3], tr.end_bimoments[0], mr.end_forces[9], tr.end_bimoments[1]])
    return tm.state(d, actions=actions)
