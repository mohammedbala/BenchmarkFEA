"""The torsion of one straight prismatic member with restrained warping (nonuniform torsion).

Derivation: docs/THEORY.md section 18 (derived there from mechanics; nothing is taken from a reference
and no code of another program is used).  Summary, in member local axes (x from end i to end j):

    phi(x)   twist of the member axis about x                    psi = phi'            [rad / length]
    B        bimoment                 B   = E Cw psi'            (works on psi)
    Tsv      St. Venant torque        Tsv = G J psi
    Tw       warping torque           Tw  = -B'
    T        torque on the +x face    T   = Tsv + Tw,   T' = -m  (m = torque per length about +x)

    governing equation                E Cw phi'''' - G J phi'' = m,     k^2 = G J / (E Cw),  z = k L

Member degrees of freedom d = (phi_i, psi_i, phi_j, psi_j); work-conjugate actions ON the member
F = (Mx_i, W_i, Mx_j, W_j) = (-T(0), -B(0), T(L), B(L));  F = K d + f.

Numerical forms (all in double precision, no cancellation that grows with z or 1/z):

* stiffness: the hyperbolic closed form written as sums of positive terms below ``SERIES_LIMIT`` and
  with every term multiplied by 2 exp(-z) above it (no overflow, no loss of digits for short members);
* state along the member for z <= ``POLYNOMIAL_LIMIT``: the solution is carried from the NEARER member
  end with the functions C_j(h) = h^j sum_n (k h)^(2n) / (2n + j)!  (positive series; for k -> 0 they
  are the powers of the Euler beam).  The growth of the homogeneous solutions over half the member is
  at most exp(z / 2) <= e;
* state for z > ``POLYNOMIAL_LIMIT``: the two combinations
      r+ = B + (G J psi - T) / k        r+' = +k r+ + m / k
      r- = B - (G J psi - T) / k        r-' = -k r- - m / k
  are carried in their DECAYING direction (r- forward from end i, r+ backward from end j), T(x)
  follows from statics, and the twist from  G J (phi(x) - phi(0)) = int_0^x T ds + B(x) - B(0)
  (the integral of T = G J psi - B'), taken from the nearer end.  Nothing grows with z.
* fixed-end actions: the same two representations with phi = psi = 0 at both ends, solved in closed
  form for the end torque and the two end bimoments.

No value is ever recovered through sub-elements between stations.
"""
from __future__ import annotations

import math
from collections import namedtuple

import numpy as np

__all__ = ["stiffness", "fixed_end", "TorsionMember", "TorsionState", "TorsionValues", "uniform_limit",
           "SERIES_LIMIT", "POLYNOMIAL_LIMIT"]

SERIES_LIMIT = 3.0          # z below which the stiffness is evaluated from positive series
POLYNOMIAL_LIMIT = 2.0      # z up to which the state is carried from the nearer end with the C_j functions
_TERMS = 40                 # terms of the series (z <= 3: the 40th term is below 1e-60 of the sum)

TorsionValues = namedtuple("TorsionValues", "phi psi B Tsv Tw T")


def uniform_limit(GJ: float, L: float) -> np.ndarray:
    """The member without warping stiffness: G J / L [[1, -1], [-1, 1]] on (phi_i, phi_j)."""
    a = GJ / L
    return np.array([[a, -a], [-a, a]])


def _cfun(kappa: float):
    """(s0, ..., s5) with s_j = sum_n kappa^(2n) / (2n + j)!:  s0 = cosh, s1 = sinh / kappa,
    s2 = (cosh - 1) / kappa^2, s3 = (sinh - kappa) / kappa^3, s4 = (cosh - 1 - kappa^2/2) / kappa^4,
    s5 = (sinh - kappa - kappa^3/6) / kappa^5.  Positive terms only (kappa moderate)."""
    k2 = kappa * kappa
    out = []
    for j in range(6):
        term = 1.0 / math.factorial(j)
        s = term
        for n in range(1, _TERMS):
            term *= k2 / ((2 * n + j - 1) * (2 * n + j))
            s += term
            if term <= 1.0e-18 * s:
                break
        out.append(s)
    return out


def stiffness(GJ: float, ECw: float, L: float) -> np.ndarray:
    """Exact 4x4 stiffness of the member on (phi_i, psi_i, phi_j, psi_j).  Valid for any
    z = L sqrt(GJ / ECw) >= 0 (GJ = 0 gives the Euler beam matrix with ECw for EI)."""
    GJ, ECw, L = float(GJ), float(ECw), float(L)
    if not (ECw > 0.0 and L > 0.0 and GJ >= 0.0):
        raise ValueError("stiffness() needs ECw > 0, L > 0, GJ >= 0")
    z = L * math.sqrt(GJ / ECw)
    if z < SERIES_LIMIT:
        z2 = z * z
        # d = (z sinh z - 2 (cosh z - 1)) / z^4,  e = (z cosh z - sinh z) / z^3   as positive series
        d = e = 0.0
        term = 1.0                                   # z^(2m) / (2m)!
        for m in range(_TERMS):
            if m:
                term *= z2 / ((2 * m - 1) * (2 * m))
            d += term * (2 * m + 2) / ((2 * m + 1) * (2 * m + 2) * (2 * m + 3) * (2 * m + 4))
            e += term * (2 * m + 2) / ((2 * m + 1) * (2 * m + 2) * (2 * m + 3))
        s = _cfun(z)
        a = ECw * s[1] / (L ** 3 * d)
        b = ECw * s[2] / (L ** 2 * d)
        c = ECw * e / (L * d)
        g = ECw * s[3] / (L * d)
    else:
        k = z / L
        q = math.exp(-z)                             # every term times 2 exp(-z)
        D = z * (1.0 - q * q) - 2.0 * (1.0 - q) ** 2
        a = GJ * k * (1.0 - q * q) / D
        b = GJ * (1.0 - q) ** 2 / D
        c = GJ * (z * (1.0 + q * q) - (1.0 - q * q)) / (k * D)
        g = GJ * ((1.0 - q * q) - 2.0 * z * q) / (k * D)
    return np.array([[a, b, -a, b], [b, c, -b, g], [-a, -b, a, -b], [b, g, -b, c]])


def _e1(k: float, h: float) -> float:
    """int_0^h exp(-k u) du."""
    return -math.expm1(-k * h) / k


def _e2(k: float, h: float) -> float:
    """int_0^h u exp(-k u) du."""
    x = k * h
    if x < 1.0:
        term, s = 0.5, 0.5                           # sum_n (-x)^n (n + 1) / (n + 2)!
        for n in range(1, 30):
            term *= -x * (n + 1) / (n * (n + 2))
            s += term
            if abs(term) <= 1.0e-18 * abs(s):
                break
        return h * h * s
    return (1.0 - math.exp(-x) * (1.0 + x)) / (k * k)


def _clean(L, points, dists):
    pts = [(min(max(float(x), 0.0), L), float(M)) for x, M in points if float(M) != 0.0]
    dst = []
    for x1, x2, m1, m2 in dists:
        x1, x2, m1, m2 = float(x1), float(x2), float(m1), float(m2)
        if x2 > x1 and (m1 != 0.0 or m2 != 0.0):
            a, b = min(max(x1, 0.0), L), min(max(x2, 0.0), L)
            if b > a:
                s = (m2 - m1) / (x2 - x1)
                dst.append((a, b, m1 + s * (a - x1), m1 + s * (b - x1)))
    return tuple(pts), tuple(dst)


class _Loads:
    """Torque loads of one member seen from one of its ends (statics and the decaying sums).

    ``sgn`` = +1: seen from end i; -1: the mirrored member (seen from end j, x' = L - x).  Every
    distance is formed from the ORIGINAL coordinates (``sgn * (x - a)``), so that a load is counted on
    exactly one side of a station from both ends, whatever the rounding of L - x."""

    def __init__(self, L, k, points, dists, sgn=1.0):
        self.L, self.k, self.sgn = L, k, sgn
        self.points = points                              # (a, M), original coordinates
        self._given = tuple(dists)                        # (x1, x2, m1, m2), original coordinates
        if sgn > 0:                                       # (start, m at start, m at far end, length, far end)
            self.dists = tuple((x1, m1, m2, x2 - x1, x2) for x1, x2, m1, m2 in dists)
        else:                                             # starts at x2 and runs towards x1
            self.dists = tuple((x2, m2, m1, x2 - x1, x1) for x1, x2, m1, m2 in dists)

    def mirrored(self) -> "_Loads":
        return _Loads(self.L, self.k, self.points, self._given, -1.0)

    def before(self, a, x, side):
        """Distance from the load position a to the station (>= 0), or None when the load is not before
        the station as seen from this end."""
        h = self.sgn * (x - a)
        if h > 0.0 or (h == 0.0 and self.sgn * side > 0):
            return h
        return None

    def static_left(self, x, side):
        """(sum of the load torque before x, its first moment about x)."""
        tot = mom = 0.0
        for a, M in self.points:
            h = self.before(a, x, side)
            if h is not None:
                tot += M
                mom += M * h
        for a, m1, m2, ell, _ in self.dists:
            lever = self.sgn * (x - a)
            if lever > 0.0:
                h = min(lever, ell)
                me = m1 + (m2 - m1) * (h / ell)
                tot += 0.5 * (m1 + me) * h
                mom += 0.5 * m1 * h * (lever - h / 3.0) + 0.5 * me * h * (lever - 2.0 * h / 3.0)
        return tot, mom

    def total(self):
        return self.static_left(self.L if self.sgn > 0 else 0.0, self.sgn)

    def decay_left(self, x, side) -> float:
        """sum of M exp(-k (distance)) over the loads before x (line loads integrated)."""
        k, out = self.k, 0.0
        for a, M in self.points:
            h = self.before(a, x, side)
            if h is not None:
                out += M * math.exp(-k * h)
        for a, m1, m2, ell, _ in self.dists:
            lever = self.sgn * (x - a)
            if lever > 0.0:
                h = min(lever, ell)
                s = (m2 - m1) / ell
                me = m1 + s * h
                out += math.exp(-k * (lever - h)) * (me * _e1(k, h) - s * _e2(k, h))
        return out


class TorsionMember:
    """One member (or piece) with its torque loads: stiffness, fixed-end actions, state.

    points   iterable of (x, M): concentrated torque M about +x at x
    dists    iterable of (x1, x2, m1, m2): torque per unit length, linear from m1 at x1 to m2 at x2
    """

    def __init__(self, GJ: float, ECw: float, L: float, points=(), dists=()):
        self.GJ, self.ECw, self.L = float(GJ), float(ECw), float(L)
        self.K = stiffness(self.GJ, self.ECw, self.L)
        self.k = math.sqrt(self.GJ / self.ECw)
        self.z = self.k * self.L
        pts, dst = _clean(self.L, points, dists)
        self.loads = _Loads(self.L, self.k, pts, dst)
        self._mirror = self.loads.mirrored()
        self.loaded = bool(pts or dst)
        self.f = self._fixed_end() if self.loaded else np.zeros(4)

    # ------------------------------------------------------- carried from one end (z small)
    def _carry(self, loads: _Loads, y0, x, side):
        """(phi, psi, B, Tw, T) at the station (x, side) (original coordinate) for the state
        y0 = (phi, psi, B, T) just before the end ``loads`` looks from, in that end's orientation."""
        k, EC, GJ = self.k, self.ECw, self.GJ
        phi0, psi0, B0, T0 = y0

        def C(h):
            s = _cfun(k * h)
            return [s[0], h * s[1], h ** 2 * s[2], h ** 3 * s[3], h ** 4 * s[4], h ** 5 * s[5]]

        c = C(x if loads.sgn > 0 else self.L - x)
        phi = phi0 + psi0 * c[1] + (B0 * c[2] - T0 * c[3]) / EC
        psi = psi0 * c[0] + (B0 * c[1] - T0 * c[2]) / EC
        B = GJ * psi0 * c[1] + B0 * c[0] - T0 * c[1]
        Tw = -GJ * psi0 * c[0] - k * k * B0 * c[1] + T0 * c[0]
        T = T0
        for a, M in loads.points:
            h = loads.before(a, x, side)
            if h is not None:
                c = C(h)
                phi += M * c[3] / EC
                psi += M * c[2] / EC
                B += M * c[1]
                Tw -= M * c[0]
                T -= M
        for a, m1, m2, ell, b in loads.dists:
            lever = loads.sgn * (x - a)
            if lever > 0.0:
                # The loaded length before the station is h, its section nearest the station lies the
                # distance gap before the station and carries the intensity mn.  The line load is the
                # integral of concentrated torques, int_0^h m(t) C_j(gap + t) dt with
                # m(t) = mn (1 - t / h) + m1 t / h; C_j(gap + t) is expanded about gap, where the n-th
                # derivative of C_j is C_(j-n) and C_(-2p) = k^(2p) C_0, C_(-2p+1) = k^(2p) C_1:
                #     sum_n C_(j-n)(gap) h^(n+1) (mn + (n + 1) m1) / (n + 2)!
                # (two sums of positive terms).  The difference of two loads running on to the station
                # would lose digits with (lever / h)^2.
                if lever >= ell:
                    h, gap, mn = ell, max(loads.sgn * (x - b), 0.0), m2
                else:
                    h, gap, mn = lever, 0.0, m1 + (m2 - m1) * (lever / ell)
                c = C(gap)
                q = k * h
                near, far = [0.0] * 4, [0.0] * 4          # sums for j = 0 .. 3, factors of mn and of m1
                qp = [1.0, 1.0, 1.0, 1.0]                  # (k h)^(n - j) for n > j, per j
                hp = h                                     # h^(n+1), used for n <= 3
                fact = 2.0                                 # (n + 2)!
                for n in range(_TERMS + 4):
                    done = True
                    for j in range(4):
                        if n <= j:
                            t = c[j - n] * hp / fact
                        else:
                            beyond = n - j
                            if beyond > 1:
                                qp[j] *= q
                            else:
                                qp[j] = q
                            cj = c[0] if beyond % 2 == 0 else k * c[1]
                            t = cj * qp[j] * h ** (j + 1) / fact
                        near[j] += t
                        far[j] += (n + 1) * t
                        if n <= j + 1 or (n + 1) * t > 1.0e-18 * far[j]:
                            done = False
                    if done:
                        break
                    if n < 3:
                        hp *= h
                    fact *= n + 3
                conv = [mn * near[j] + m1 * far[j] for j in range(4)]
                phi += conv[3] / EC
                psi += conv[2] / EC
                B += conv[1]
                Tw -= conv[0]
                T -= 0.5 * (m1 + mn) * h
        return phi, psi, B, Tw, T

    # ------------------------------------------------------------------ fixed-end actions
    def _fixed_end(self) -> np.ndarray:
        L, k, EC = self.L, self.k, self.ECw
        ld = self.loads
        tot, mom = ld.total()                         # total load torque, its first moment about end j
        if self.z <= POLYNOMIAL_LIMIT:
            # phi(L) = psi(L) = 0 for the start state (0, 0, B0, T0): two equations, scaled to the beam
            s = _cfun(self.z)
            p, q, _, _, _ = self._carry(ld, (0.0, 0.0, 0.0, 0.0), L, +1)
            # [ L^2 s2   -L^3 s3 ] [B0]   = -EC [p]
            # [ L s1     -L^2 s2 ] [T0]         [q]
            a11, a12, a21, a22 = s[2], -s[3], s[1], -s[2]            # unknowns (B0 L^2, T0 L^3) / ... scaled
            r1, r2 = -EC * p / L ** 2, -EC * q / L                   # rows divided by L^2 and L; x = (B0, T0 L)
            det = a11 * a22 - a12 * a21
            B0 = (r1 * a22 - a12 * r2) / det
            T0 = (a11 * r2 - a21 * r1) / det / L
            _, _, BL, _, TL = self._carry(ld, (0.0, 0.0, B0, T0), L, +1)
            return np.array([-T0, -B0, TL, BL])
        e = math.exp(-self.z)
        Pm = -ld.decay_left(L, +1) / k                # load part of r- at L+
        Pp = -self._mirror.decay_left(0.0, -1) / k    # load part of r+ at 0-
        Mk = tot / k
        S = (Pm + Pp + (1.0 + e) * Mk) / (1.0 - e)    # B_i + B_j
        Dk = Pm - Pp + (1.0 - e) * Mk
        tau = ((1.0 + e) * mom - Dk) / (self.z * (1.0 + e) - 2.0 * (1.0 - e))     # T_i / k
        delta = (Dk - 2.0 * (1.0 - e) * tau) / (1.0 + e)                          # B_j - B_i
        Ti = k * tau
        return np.array([-Ti, -0.5 * (S - delta), Ti - tot, 0.5 * (S + delta)])

    def end_actions(self, d) -> np.ndarray:
        return self.K @ np.asarray(d, float) + self.f

    def state(self, d, actions=None) -> "TorsionState":
        """Closed-form field for the end displacement state d = (phi_i, psi_i, phi_j, psi_j);
        ``actions`` = the end actions to use instead of K d + f (the caller's own, e.g. with exact
        zeros at released ends)."""
        return TorsionState(self, np.asarray(d, float), actions)


class TorsionState:
    def __init__(self, member: TorsionMember, d: np.ndarray, actions=None):
        self.member, self.d = member, d
        self.end_actions = member.end_actions(d) if actions is None else np.asarray(actions, float)
        F = self.end_actions
        m = member
        self._yi = (d[0], d[1], -F[1], -F[0])                 # (phi, psi, B, T) just before x = 0
        self._yj = (d[2], -d[3], F[3], -F[2])                 # the same of the mirrored member
        if m.z > POLYNOMIAL_LIMIT:
            self._rm0 = -F[1] - (m.GJ * d[1] + F[0]) / m.k    # r- at 0-:  B_i - (GJ psi_i - T_i) / k
            self._rpL = F[3] + (m.GJ * d[3] - F[2]) / m.k     # r+ at L+:  B_j + (GJ psi_j - T_j) / k

    def at(self, x: float, side: int = -1) -> TorsionValues:
        m, d, F = self.member, self.d, self.end_actions
        L = m.L
        x = min(max(float(x), 0.0), L)
        if x == 0.0 and side < 0:
            T, B, psi = -F[0], -F[1], d[1]
            return TorsionValues(d[0], psi, B, m.GJ * psi, T - m.GJ * psi, T)
        if x == L and side > 0:
            T, B, psi = F[2], F[3], d[3]
            return TorsionValues(d[2], psi, B, m.GJ * psi, T - m.GJ * psi, T)
        near_i = x <= 0.5 * L
        if m.z <= POLYNOMIAL_LIMIT:
            if near_i:
                phi, psi, B, Tw, T = m._carry(m.loads, self._yi, x, side)
            else:
                phi, psi, B, Tw, T = m._carry(m._mirror, self._yj, x, side)
                psi, Tw, T = -psi, -Tw, -T
            Tsv = m.GJ * psi
            return TorsionValues(phi, psi, B, Tsv, Tw, Tsv + Tw)
        k = m.k
        rm = self._rm0 * math.exp(-k * x) - m.loads.decay_left(x, side) / k
        rp = self._rpL * math.exp(-k * (L - x)) - m._mirror.decay_left(x, side) / k
        B = 0.5 * (rp + rm)
        Tw = -0.5 * k * (rp - rm)
        if near_i:
            tot, mom = m.loads.static_left(x, side)
            T = -F[0] - tot
            phi = d[0] + ((-F[0]) * x - mom + B + F[1]) / m.GJ
        else:
            tot, mom = m._mirror.static_left(x, side)         # loads after x, first moment about x
            T = F[2] + tot
            phi = d[2] - (F[2] * (L - x) + mom + F[3] - B) / m.GJ
        Tsv = T - Tw
        return TorsionValues(phi, Tsv / m.GJ, B, Tsv, Tw, T)

    def values(self, stations) -> dict:
        rows = [self.at(x, side) for x, side in stations]
        return {name: np.array([r[c] for r in rows], float) for c, name in enumerate(TorsionValues._fields)}

    def closure(self):
        """(torque closure, twist closure, rate-of-twist closure): the state carried from end i to x = L
        minus the state of end j (zero for an exact solution; round-off measures)."""
        m, d, F = self.member, self.d, self.end_actions
        tot, mom = m.loads.total()
        tc = (-F[0] - tot) - F[2]
        if m.z <= POLYNOMIAL_LIMIT:
            phi, psi, _, _, _ = m._carry(m.loads, self._yi, m.L, +1)
            return tc, phi - d[2], psi - d[3]
        phi = d[0] + ((-F[0]) * m.L - mom + F[3] + F[1]) / m.GJ
        rm = self._rm0 * math.exp(-m.z) - m.loads.decay_left(m.L, +1) / m.k      # r- carried to L+
        psi = (F[2] + 0.5 * m.k * ((self._rpL) - rm)) / m.GJ
        return tc, phi - d[2], psi - d[3]

    def closure_scale(self) -> float:
        """A rotation: the sum of the ABSOLUTE values of the terms the twist closure and (times the
        member length) the rate-of-twist closure are summed from.  The rounding error of ``closure()``
        is a small multiple of the machine epsilon times this; when the member is (almost) unstrained
        -- a torque applied at a held end -- the closure is nothing else, and must be judged against
        this scale and not against a twist that is zero."""
        m, d, F = self.member, self.d, self.end_actions
        L = m.L
        load = sum(abs(M) for _, M in m.loads.points)
        load += sum(0.5 * (abs(m1) + abs(m2)) * ell for _, m1, m2, ell, _ in m.loads.dists)
        if m.z <= POLYNOMIAL_LIMIT:
            s = _cfun(m.z)
            c = [s[0], L * s[1], L ** 2 * s[2], L ** 3 * s[3]]
            tors = abs(F[0]) + load
            phi = abs(d[0]) + abs(d[2]) + abs(d[1]) * c[1] + (abs(F[1]) * c[2] + tors * c[3]) / m.ECw
            psi = abs(d[3]) + abs(d[1]) * c[0] + (abs(F[1]) * c[1] + tors * c[2]) / m.ECw
            return float(max(phi, psi * L))
        phi = abs(d[0]) + abs(d[2]) + ((abs(F[0]) + load) * L + abs(F[3]) + abs(F[1])) / m.GJ
        psi = abs(d[1]) + abs(d[3]) + (abs(F[0]) + abs(F[2]) + m.k * (abs(F[1]) + abs(F[3])) + load) / m.GJ
        return float(max(phi, psi * L))


def fixed_end(GJ: float, ECw: float, L: float, points=(), dists=()) -> np.ndarray:
    """Fixed-end actions (Mx_i, W_i, Mx_j, W_j) on the member (phi = psi = 0 at both ends)."""
    return TorsionMember(GJ, ECw, L, points, dists).f
