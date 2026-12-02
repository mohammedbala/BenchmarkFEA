#!/usr/bin/env python3
"""Evidence for the quarantine diagnoses of verification/problems/mgz/ex-7-4-*, ex-7-5-* and ex-7-6-*
(not a verification tier).

    python3 verification/derive/mgz_warping_diagnosis.py

The source (McGuire, Gallagher, Ziemian, Matrix Structural Analysis, 2nd ed., Section 7.4) computes its
Examples 7.4 to 7.6 with an APPROXIMATE member: the twist is a cubic polynomial between the nodes, and
it says on p. 191 that this field does not satisfy internal equilibrium.  To find out which of its
printed numbers are values of that approximation, such a member is built here from mechanics -- the
virtual work of the St. Venant torque and of the bimoment on a cubic twist field,

    K = int ( G J N'^T N' + E Cw N''^T N'' ) dx,      N = the four cubic Hermite polynomials,

integrated numerically (six Gauss points; nothing is copied from the source's printed matrix) -- and
assembled with one and with four members per shaft.  The exact solution next to it comes from the
torsion line of the ODE oracle (``benchfea.oracle.TorsionLine``).  No code of ``benchfea.solve`` is used.

Data printed by the source (pp. 192-193): E = 29,000 ksi, nu = 0.3, L = 136 in; W8x67 J = 5.06 in^4,
Cw = 1440 in^6; W14x68 J = 3.02, Cw = 5380; W24x68 J = 1.87, Cw = 9430.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from benchfea.oracle import TorsionLine  # noqa: E402

E = 29000.0
G = E / 2.6
L = 136.0
SHAFTS = {"W8x67": (5.06, 1440.0), "W14x68": (3.02, 5380.0), "W24x68": (1.87, 9430.0)}


def hermite(xi, h):
    """First and second derivatives of the four cubic Hermite polynomials on a member of length h, and
    the polynomials themselves; DOFs (twist_1, rate_1, twist_2, rate_2)."""
    n = np.array([1 - 3 * xi ** 2 + 2 * xi ** 3, (xi - 2 * xi ** 2 + xi ** 3) * h, 3 * xi ** 2 - 2 * xi ** 3,
                  (-xi ** 2 + xi ** 3) * h])
    d1 = np.array([-6 * xi + 6 * xi ** 2, (1 - 4 * xi + 3 * xi ** 2) * h, 6 * xi - 6 * xi ** 2,
                   (-2 * xi + 3 * xi ** 2) * h]) / h
    d2 = np.array([-6 + 12 * xi, (-4 + 6 * xi) * h, 6 - 12 * xi, (-2 + 6 * xi) * h]) / h ** 2
    return n, d1, d2


def member(GJ, EC, h):
    gp, gw = np.polynomial.legendre.leggauss(6)
    K = np.zeros((4, 4))
    for p, w in zip(gp, gw):
        _, d1, d2 = hermite(0.5 * (p + 1.0), h)
        K += 0.5 * w * h * (GJ * np.outer(d1, d1) + EC * np.outer(d2, d2))
    return K


def cubic(GJ, EC, n, held, loads):
    """n cubic members; ``held`` = DOF numbers set to zero, ``loads`` = {dof: value}.  Returns the DOFs
    (twist and rate of twist per node) and the reactions."""
    h = L / n
    nd = 2 * (n + 1)
    K = np.zeros((nd, nd))
    for e in range(n):
        idx = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        K[np.ix_(idx, idx)] += member(GJ, EC, h)
    f = np.zeros(nd)
    for d, v in loads.items():
        f[d] = v
    free = [d for d in range(nd) if d not in held]
    u = np.zeros(nd)
    u[free] = np.linalg.solve(K[np.ix_(free, free)], f[free])
    return u, K @ u - f, h


def at(u, h, x):
    """(twist, rate of twist) of the cubic field at x."""
    n = len(u) // 2 - 1
    e = min(int(x / h), n - 1)
    N, d1, _ = hermite((x - e * h) / h, h)
    return float(N @ u[2 * e:2 * e + 4]), float(d1 @ u[2 * e:2 * e + 4])


def main():
    q = (0.25, 0.5, 0.75, 1.0)
    print("Examples 7.4 / 7.5: shaft held against twist and warping at x = 0, unit torque at x = L")
    print("  values: end twist GJ/(T L) | end twist x 1e3 per unit torque | end rate GJ/T | B(0)/(T L) | "
          "twist GJ/(T L) at L/4, L/2, 3L/4 | T_sv/T at L/4, L/2, 3L/4, L")
    for name, (J, Cw) in SHAFTS.items():
        GJ, EC = G * J, E * Cw
        rows = []
        for n in (1, 4):
            u, r, h = cubic(GJ, EC, n, [0, 1], {2 * n: 1.0})
            rows.append((f"{n} cubic member(s)", u[2 * n] * GJ / L, u[2 * n] * 1e3, u[2 * n + 1] * GJ, -r[1] / L,
                         [at(u, h, x * L)[0] * GJ / L for x in q[:3]], [at(u, h, x * L * (1 - 1e-12))[1] * GJ for x in q]))
        s = TorsionLine(L, GJ, EC).support(0.0).warping(0.0, "fixed").point(L, 1.0).solve()
        rows.append(("exact (ODE oracle)", s.phi(L) * GJ / L, s.phi(L) * 1e3, s.psi(L) * GJ, s.B(0.0, +1) / L,
                     [s.phi(x * L) * GJ / L for x in q[:3]], [s.Tsv(x * L) for x in q]))
        free = TorsionLine(L, GJ, EC).support(0.0).point(L, 1.0).solve()
        print(f"  {name}: alpha = 2.6 Cw / (J L^2) = {2.6 * Cw / (J * L * L):.4f}; warping free: end twist x 1e3 = "
              f"{free.phi(L) * 1e3:.4f}")
        for label, a, b, c, d, tw, tsv in rows:
            print(f"    {label:20s} {a:.4f} | {b:.4f} | {c:.4f} | {d:.4f} | " + ", ".join(f"{v:.4f}" for v in tw)
                  + " | " + ", ".join(f"{v:.4f}" for v in tsv))
    print("  the source's printed cubic of Example 7.4 evaluated with its printed end values 0.515 and 0.727: twist "
          "at L/4, L/2, 3L/4 = " + ", ".join(
              f"{(3 * x * x - 2 * x ** 3) * 0.515 + (x ** 3 - x * x) * 0.727:.4f}" for x in q[:3]))
    print("  the source's printed product for B_1: -1.600 x 0.515 + 0.467 x 0.727 = "
          f"{-1.600 * 0.515 + 0.467 * 0.727:.4f}")
    J, Cw = SHAFTS["W14x68"]
    GJ, EC = G * J, E * Cw
    print("Example 7.6: W14x68 held against twist at both ends, unit torque at L/4")
    for case, held in (("warping free ", [0, 8]), ("warping fixed", [0, 1, 8, 9])):
        u, _, h = cubic(GJ, EC, 4, held, {2: 1.0})
        t = TorsionLine(L, GJ, EC).support(0.0).support(L).point(L / 4, 1.0)
        if "fixed" in case:
            t.warping(0.0, "fixed").warping(L, "fixed")
        s = t.solve()
        ex = [s.phi(x * L) * GJ / L for x in q[:3]]
        print(f"  {case}: twist GJ/(T L) at L/4, L/2, 3L/4: 4 cubic members "
              + ", ".join(f"{u[2 * k] * GJ / L:.4f}" for k in (1, 2, 3)) + "; exact " + ", ".join(f"{v:.5f}" for v in ex)
              + "; exact x 4 " + ", ".join(f"{4 * v:.4f}" for v in ex))
        print(f"  {case}: T_sv/T at 0, L/4, L/2, 3L/4, L: 4 cubic members "
              + ", ".join(f"{u[2 * k + 1] * GJ:.4f}" for k in range(5)) + "; exact "
              + ", ".join(f"{s.Tsv(x * L, +1 if x == 0.0 else -1):.4f}" for x in (0.0,) + q))
    return 0


if __name__ == "__main__":
    sys.exit(main())
