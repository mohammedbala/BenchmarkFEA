"""Direct integration of the torsion of a straight member line with restrained warping.

Equations (signs of docs/CONVENTIONS.md; the derivation is in docs/THEORY.md 18, repeated here in the
form that is integrated)
====================================================================================================
Unknowns along x: the twist ``phi`` about +x, the rate of twist ``psi``, the bimoment ``B`` and the
torque ``T`` on the +x face; ``m(x)`` is the applied torque per unit length about +x.

    phi' = psi                      kinematics
    psi' = B / ECw                  B = E Cw psi'   (each flange bends in its own plane)
    B'   = GJ psi - T               T = Tsv + Tw with Tsv = G J psi and Tw = -B'
    T'   = -m                       equilibrium of a slice about x

A piece without warping stiffness (``ECw`` = 0 or None: closed sections, sections the engine keeps in
uniform torsion) has the two unknowns ``phi, T`` with ``phi' = T / GJ`` and ``T' = -m``.

*Joints.*  At a station with applied torque ``M`` (about +x), twist spring ``k`` to ground or imposed
twist, equilibrium of the joint gives ``T+ = T- - M + k phi`` (or ``phi = phi0`` and the reaction
``R = T- - T+ - M``).  The twist is continuous.  Warping at the joint is stated per side of the joint:

    "continuous"   psi+ = psi-  and  B+ = B-   (both sides; the default between two warping pieces)
    "free"         B = 0 on that side          (the default at the ends of the line and next to a piece
                                                without warping stiffness)
    "fixed"        psi = psi0 on that side     (psi0 = 0 unless an end warping is imposed)

Numerical method
================
As in :mod:`benchfea.oracle.beam`: the line is cut at every station, load end and property change,
every piece is mapped to [0, 1], the states of all pieces are stacked into one two-point boundary
value problem (``scipy.integrate.solve_bvp``) whose boundary conditions are the joint relations.  The
states are scaled (phi / c, psi L / c, B / b, T, with c = L^3 / (ECw + GJ L^2) the twist per unit torque
and b = min(L, 1/k), k = sqrt(GJ/ECw)), so that the
tolerance acts on quantities of comparable size for short members (kL -> 0: the Euler beam in ECw) and
for long ones (kL large: boundary layers of length 1/k, which the collocation mesh must resolve; the
initial mesh is graded towards the piece ends for that reason, and beyond ``MAX_KL`` the problem is
refused with :class:`OracleError` instead of running into the mesh limit).

No stiffness matrix, hyperbolic closed form or fixed-end action appears here.

The same boundary value problem is the beam under a tensile force (``E I v'''' - N v'' = q`` with
``EI = ECw, N = GJ, v = phi, theta = psi, M = B, Q = T``), so ``benchfea.oracle.Beam(L, EI=ECw, N=GJ,
second_order=True)`` solves it as well; ``tests/test_oracle_torsion.py`` compares the two.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import solve_bvp

from .beam import FIXED, OracleError, _Line, _piecewise

__all__ = ["TorsionLine", "TorsionSolution", "CONTINUOUS", "FREE", "FIXED", "MAX_KL"]

CONTINUOUS, FREE = "continuous", "free"
#: largest k L = L sqrt(GJ / ECw) of a line that is attempted.  Measured: agreement with closed forms to
#: 2e-8 or better for k L from 1e-6 to 850 (under a second at the upper end).  Near k L = 1000 the
#: collocation residual no longer reaches the tolerance 1e-10 in every case (its round-off floor grows
#: like (k L)^2 times the machine precision) and solve_bvp refines until its node limit; the limit is
#: set with a margin.  Rolled and welded I-shapes of building frames have k L below about 50.
MAX_KL = 500.0


class TorsionLine(_Line):
    """Straight line of members in torsion.  ``GJ`` and ``ECw`` are scalars or lists
    ``[(x1, x2, value), ...]`` (piecewise constant); a piece with ``ECw`` 0 is in uniform torsion."""

    def __init__(self, length, GJ, ECw):
        super().__init__(length)
        self.GJ = _piecewise(GJ, self.L, "GJ")
        self.ECw = _piecewise(0.0 if ECw is None else ECw, self.L, "ECw")
        if any(v <= 0.0 for *_, v in self.GJ) or any(v < 0.0 for *_, v in self.ECw):
            raise OracleError("GJ must be positive and ECw must not be negative")
        self._warp: dict[float, dict] = {}        # x -> {-1: (condition, psi0), +1: (...)}

    # ------------------------------------------------------------------ problem definition
    def support(self, x, twist=FIXED, rotation=0.0):
        """Twist support at x: "fixed" (imposed twist ``rotation``) or a spring stiffness to ground."""
        st = self._station(x)
        if twist != FIXED and twist is not None and twist < 0.0:
            raise OracleError("negative spring stiffness")
        st.v, st.v0 = twist, float(rotation)
        return self

    def warping(self, x, condition, side=0, psi=0.0):
        """Warping at x on one side of the joint (``side`` = -1 just before x, +1 just after) or on
        both (0): "free", "fixed" (rate of twist ``psi``) or "continuous"."""
        if condition not in (CONTINUOUS, FREE, FIXED):
            raise OracleError(f"unknown warping condition {condition!r}")
        st = self._station(x)
        entry = self._warp.setdefault(st.x, {})
        for s in ((-1, +1) if side == 0 else (int(np.sign(side)),)):
            entry[s] = (condition, float(psi))
        return self

    def point(self, x, T):
        """Concentrated torque about +x at x."""
        self._station(x).P += float(T)
        return self

    # ------------------------------------------------------------------ solution
    def solve(self, tol=1e-10, max_nodes=400000) -> "TorsionSolution":
        from .beam import _value
        L = self.L
        br = self._breaks([a for p in (self.GJ, self.ECw) for a, _, _ in p])
        m = len(br) - 1
        h = np.diff(br)
        mid = 0.5 * (br[:-1] + br[1:])
        GJ = np.array([_value(self.GJ, x) for x in mid])
        EC = np.array([_value(self.ECw, x) for x in mid])
        warp = EC > 0.0
        kmax = max((math.sqrt(GJ[k] / EC[k]) for k in range(m) if warp[k]), default=0.0)
        b = min(L, 1.0 / kmax) if kmax > 0.0 else L
        if kmax * L > MAX_KL:
            raise OracleError(f"k L = {kmax * L:.3g} is beyond the range this integration resolves (k L <= "
                              f"{MAX_KL:g}: the boundary layers of length 1/k exhaust the collocation mesh)")
        # twist per unit torque of the most flexible piece, were it as long as the line: L / GJ for a long
        # member (k L large), L^3 / ECw for a short one (k L -> 0, the Euler beam in ECw)
        comp = float(max(L ** 3 / (EC[k] + GJ[k] * L * L) for k in range(m)))
        # size of the solution: the applied torques, and the torque that the imposed twists / end warpings
        # produce (solve_bvp measures residuals against 1 + |f|: states of order one are needed)
        Tr = max([abs(st.P) for st in self._st.values()]
                 + [0.5 * (abs(w1) + abs(w2)) * (x2 - x1) for x1, x2, w1, w2 in self._dist]
                 + [abs(st.v0) / comp for st in self._st.values() if st.v == FIXED]
                 + [abs(psi0) * L / comp for row in self._warp.values() for kind, psi0 in row.values()
                    if kind == FIXED]
                 + [0.0])
        Tr = Tr if Tr > 0.0 else 1.0
        sc4 = np.array([comp, comp / L, b, 1.0]) * Tr         # physical = scale * scaled
        sc2 = np.array([comp, 1.0]) * Tr
        off = np.concatenate([[0], np.cumsum(np.where(warp, 4, 2))]).astype(int)
        stations = [self._at(x) for x in br]
        # warping condition on each side of every joint
        cond = []
        for j, x in enumerate(br):
            given = {}
            for key, val in self._warp.items():
                if abs(key - x) <= 1e-12 * L:
                    given = val
            has = {-1: j > 0 and bool(warp[j - 1]), +1: j < m and bool(warp[j])}
            both = has[-1] and has[+1]
            row = {}
            for s in (-1, +1):
                if not has[s]:
                    if s in given and given[s][0] != FREE and (j > 0 if s < 0 else j < m):
                        raise OracleError(f"warping condition at x = {x:g} on a piece without warping stiffness")
                    row[s] = None
                    continue
                row[s] = given.get(s, (CONTINUOUS if both else FREE, 0.0))
            if both and (row[-1][0] == CONTINUOUS) != (row[+1][0] == CONTINUOUS):
                raise OracleError(f"warping at x = {x:g}: 'continuous' needs both sides")
            if not both:
                for s in (-1, +1):
                    if row[s] is not None and row[s][0] == CONTINUOUS:
                        raise OracleError(f"warping at x = {x:g}: nothing to be continuous with")
            cond.append(row)

        def rhs(xi, Y):
            out = np.empty_like(Y)
            for k in range(m):
                q = self._load(br[k] + xi * h[k], k, br)
                o = off[k]
                if warp[k]:
                    phi, psi, B, T = (Y[o + a] * sc4[a] for a in range(4))
                    out[o] = h[k] * psi / sc4[0]
                    out[o + 1] = h[k] * (B / EC[k]) / sc4[1]
                    out[o + 2] = h[k] * (GJ[k] * psi - T) / sc4[2]
                    out[o + 3] = -h[k] * q / sc4[3]
                else:
                    out[o] = h[k] * (Y[o + 1] * sc2[1] / GJ[k]) / sc2[0]
                    out[o + 1] = -h[k] * q / sc2[1]
            return out

        def phys(Y, k):
            """(phi, psi, B, T) of piece k from the stacked state (B = None without warping)."""
            o = off[k]
            if warp[k]:
                return Y[o] * sc4[0], Y[o + 1] * sc4[1], Y[o + 2] * sc4[2], Y[o + 3] * sc4[3]
            return Y[o] * sc2[0], None, None, Y[o + 1] * sc2[1]

        def joint(j, left, right):
            st, row = stations[j], cond[j]
            res = []
            Tm = left[3] if left is not None else 0.0
            Tp = right[3] if right is not None else 0.0
            phi = (right if left is None else left)[0]
            if left is not None and right is not None:
                res.append((right[0] - left[0]) / sc4[0])
            if st.v == FIXED:
                res.append((phi - st.v0) / sc4[0])
            else:
                res.append((Tp - Tm + st.P - (st.v or 0.0) * phi) / sc4[3])
            if row[-1] is not None and row[+1] is not None and row[-1][0] == CONTINUOUS:
                res.append((right[1] - left[1]) / sc4[1])
                res.append((right[2] - left[2]) / sc4[2])
                return res
            for s, state in ((-1, left), (+1, right)):
                if row[s] is None:
                    continue
                kind, psi0 = row[s]
                res.append(state[2] / sc4[2] if kind == FREE else (state[1] - psi0) / sc4[1])
            return res

        def bc(Ya, Yb):
            res = joint(0, None, phys(Ya, 0))
            for k in range(1, m):
                res += joint(k, phys(Yb, k - 1), phys(Ya, k))
            res += joint(m, phys(Yb, m - 1), None)
            return np.array(res)

        xi = np.linspace(0.0, 1.0, 17)
        # boundary layers of length 1/k at the ends of every piece: start from a mesh that resolves them
        eps = min((1.0 / (math.sqrt(GJ[k] / EC[k]) * h[k]) for k in range(m) if warp[k]), default=1.0)
        if eps < 0.05:
            layer = eps * np.linspace(0.0, 40.0, 201)
            layer = layer[layer < 0.5]
            xi = np.unique(np.concatenate([xi, layer, 1.0 - layer]))
        # the problem is linear: exact Jacobians (finite differences lose the digits that large k h needs)
        nst = int(off[-1])
        A = np.zeros((nst, nst))
        for k in range(m):
            o = off[k]
            if warp[k]:
                A[o, o + 1] = h[k] * sc4[1] / sc4[0]
                A[o + 1, o + 2] = h[k] * sc4[2] / EC[k] / sc4[1]
                A[o + 2, o + 1] = h[k] * GJ[k] * sc4[1] / sc4[2]
                A[o + 2, o + 3] = -h[k] * sc4[3] / sc4[2]
            else:
                A[o, o + 1] = h[k] * sc2[1] / GJ[k] / sc2[0]
        zero = np.zeros(nst)
        r0 = bc(zero, zero)
        Ja = np.column_stack([bc(e, zero) - r0 for e in np.eye(nst)])
        Jb = np.column_stack([bc(zero, e) - r0 for e in np.eye(nst)])
        sol = solve_bvp(rhs, bc, xi, np.zeros((nst, xi.size)), tol=tol, max_nodes=max_nodes,
                        fun_jac=lambda x, y: np.repeat(A[:, :, None], x.size, axis=2),
                        bc_jac=lambda ya, yb: (Ja, Jb))
        if not sol.success or float(np.max(sol.rms_residuals)) > 10.0 * tol:
            raise OracleError(f"integration did not converge: {sol.message} (a line that can spin freely, or "
                              "boundary layers of length 1/k too thin for the mesh limit)")
        return TorsionSolution(self, br, sol, off, warp, GJ, EC, sc4, sc2, stations, cond,
                               float(np.max(sol.rms_residuals)))


@dataclass
class TorsionSolution:
    line: TorsionLine
    breaks: np.ndarray
    _sol: object
    _off: np.ndarray
    _warp: np.ndarray
    _GJ: np.ndarray
    _EC: np.ndarray
    _sc4: np.ndarray
    _sc2: np.ndarray
    _stations: list
    _cond: list
    rms_residual: float
    reactions: dict = field(init=False)             # x -> torque BY the twist support ON the line
    bimoment_reactions: dict = field(init=False)    # x -> {side: bimoment BY a warping-fixed joint ON that
    #                                                 member end, as an action working on psi}

    def __post_init__(self):
        self.reactions, self.bimoment_reactions = {}, {}
        L = self.line.L
        for j, (x, st) in enumerate(zip(self.breaks, self._stations)):
            if st.v is not None:
                Tm = self.T(x, -1) if x > 0.0 else 0.0
                Tp = self.T(x, +1) if x < L else 0.0
                self.reactions[float(x)] = float(Tm - Tp - st.P if st.v == FIXED else -st.v * self.phi(x))
            for s in (-1, +1):
                c = self._cond[j][s]
                if c is not None and c[0] == FIXED:
                    # action on the member end that works on psi: +B at the end of a piece (side -1),
                    # -B at its start (side +1)
                    self.bimoment_reactions.setdefault(float(x), {})[s] = float(-s * self.B(x, s))

    def _piece(self, x, side):
        br = self.breaks
        L = self.line.L
        if not -1e-12 * L <= x <= L * (1 + 1e-12):
            raise OracleError("position outside the line")
        idx = np.where(np.abs(br - x) <= 1e-12 * L)[0]
        if idx.size:
            k = int(idx[0]) - 1 if side < 0 else int(idx[0])
            k = min(max(k, 0), len(br) - 2)
        else:
            k = int(np.searchsorted(br, x)) - 1
        xi = min(max((x - br[k]) / (br[k + 1] - br[k]), 0.0), 1.0)
        return k, self._sol.sol(xi)

    def state(self, x, side=-1):
        """(phi, psi, B, T) at x; ``side`` = -1 just before x, +1 just after."""
        k, Y = self._piece(x, side)
        o = self._off[k]
        if self._warp[k]:
            return tuple(float(Y[o + a] * self._sc4[a]) for a in range(4))
        T = float(Y[o + 1] * self._sc2[1])
        return float(Y[o] * self._sc2[0]), T / float(self._GJ[k]), 0.0, T

    def phi(self, x, side=-1):
        return self.state(x, side)[0]

    def psi(self, x, side=-1):
        return self.state(x, side)[1]

    def B(self, x, side=-1):
        return self.state(x, side)[2]

    def T(self, x, side=-1):
        return self.state(x, side)[3]

    def Tsv(self, x, side=-1):
        k, _ = self._piece(x, side)
        return float(self._GJ[k]) * self.state(x, side)[1]

    def Tw(self, x, side=-1):
        return self.T(x, side) - self.Tsv(x, side)

    def k(self, x, side=-1):
        """sqrt(GJ / ECw) of the piece at x (0 for a piece without warping stiffness)."""
        k, _ = self._piece(x, side)
        return math.sqrt(float(self._GJ[k] / self._EC[k])) if self._warp[k] else 0.0
