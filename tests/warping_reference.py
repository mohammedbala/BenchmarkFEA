"""Independent references for the warping-torsion tests (no engine code is used here).

``bvp``          the torsion equation E Cw phi'''' - G J phi'' = m as a boundary-value problem solved by
                 ``scipy.integrate.solve_bvp`` (collocation; nothing in common with the closed forms of
                 ``benchfea.solve.torsion``).
``decimal_k``    the hyperbolic closed form of the 4x4 member stiffness evaluated with 60 significant
                 digits (``decimal``), where the plain formula has no rounding problem.
``beam``         small input documents (two nodes or a chain of collinear members) used by several test files.
"""
from __future__ import annotations

from decimal import Decimal, getcontext

import numpy as np
from scipy.integrate import solve_bvp

E, G = 200000.0, 77000.0
SECTION = {"type": "I", "d": 300.0, "bf": 150.0, "tf": 10.0, "tw": 7.0}


def bvp(GJ, EC, L, bc, m=None, breaks=(), n=400, tol=1e-11):
    """Solve the torsion equation on [0, L].  ``bc(a, b)`` gets the physical end states
    a = (phi, psi, B, T) at x = 0 and b at x = L and returns 4 residuals (scale them to order one);
    ``m(x)`` = torque per length; ``breaks`` = positions the mesh must contain.  Returns f(x) -> (phi,
    psi, B, T).  Variables are scaled with L so that the system is well conditioned."""
    z2 = GJ * L * L / EC

    def rhs(xi, y):
        q = 0.0 * xi if m is None else np.array([m(v * L) for v in xi]) * L ** 4 / EC
        return np.vstack([y[1], y[2], y[3], z2 * y[2] + q])

    def phys(y):
        return y[0], y[1] / L, EC * y[2] / L ** 2, GJ * y[1] / L - EC * y[3] / L ** 3

    xs = np.unique(np.concatenate([np.linspace(0.0, 1.0, n), np.asarray(breaks, float) / L]))
    sol = solve_bvp(rhs, lambda ya, yb: np.array(bc(phys(ya), phys(yb))), xs, np.zeros((4, len(xs))), tol=tol,
                    max_nodes=400000)
    assert sol.status == 0, sol.message
    return lambda x: phys(sol.sol(x / L))


def bvp_member(GJ, EC, L, d, points=(), dists=(), tol=1e-10, free=(False, False)):
    """The member with given end displacements d = (phi_i, psi_i, phi_j, psi_j), concentrated torques
    ``points`` = [(x, M)] strictly inside and line torques ``dists`` = [(x1, x2, m1, m2)]: a multi-point
    boundary-value problem.  Every span between two load break points is mapped to [0, 1]; the unknowns of
    all spans are stacked and joined by the interface conditions (phi, psi, B continuous, T drops by the
    concentrated torque).  ``free[e]`` replaces the condition on psi at that end by B = 0 (warping free).
    Returns f(x, side=-1) -> (phi, psi, B, T)."""
    brk = sorted({0.0, float(L)} | {float(x) for x, _ in points} | {float(v) for q in dists for v in q[:2]})
    n = len(brk) - 1
    h = np.diff(brk)
    jump = [sum(M for x, M in points if x == brk[k]) for k in range(1, n)]

    def load(k, xi):
        x = brk[k] + xi * h[k]
        out = 0.0 * xi
        for x1, x2, m1, m2 in dists:
            if x1 <= brk[k] and brk[k + 1] <= x2:
                out = out + m1 + (m2 - m1) * (x - x1) / (x2 - x1)
        return out

    def rhs(xi, y):
        rows = []
        for k in range(n):
            a = y[4 * k:4 * k + 4]
            rows += [a[1], a[2], a[3], (GJ * h[k] ** 2 / EC) * a[2] + load(k, xi) * h[k] ** 4 / EC]
        return np.vstack(rows)

    def phys(k, a):
        return a[0], a[1] / h[k], EC * a[2] / h[k] ** 2, GJ * a[1] / h[k] - EC * a[3] / h[k] ** 3

    # scales of the residuals: a twist and a torque of the size of the solution
    fl = max([abs(M) for _, M in points] + [abs(m1) * L + abs(m2) * L for _, _, m1, m2 in dists] + [0.0])
    ps = max(abs(d[0]), abs(d[2]), abs(d[1]) * L, abs(d[3]) * L, fl * L ** 3 / (EC + GJ * L * L))
    fs = max(fl, (GJ / L + EC / L ** 3) * ps)

    def bc(ya, yb):
        a0, bn = phys(0, ya[:4]), phys(n - 1, yb[4 * n - 4:])
        res = [(a0[0] - d[0]) / ps, a0[2] / (fs * L) if free[0] else (a0[1] - d[1]) * L / ps,
               (bn[0] - d[2]) / ps, bn[2] / (fs * L) if free[1] else (bn[1] - d[3]) * L / ps]
        for k in range(1, n):
            left, right = phys(k - 1, yb[4 * k - 4:4 * k]), phys(k, ya[4 * k:4 * k + 4])
            res += [(left[0] - right[0]) / ps, (left[1] - right[1]) * L / ps, (left[2] - right[2]) / (fs * L),
                    (right[3] - left[3] + jump[k - 1]) / fs]
        return np.array(res)

    xs = np.linspace(0.0, 1.0, 60)
    sol = solve_bvp(rhs, bc, xs, np.zeros((4 * n, len(xs))), tol=tol, max_nodes=200000)
    assert sol.status == 0, sol.message

    def f(x, side=-1):
        k = max(q for q in range(n) if brk[q] < x or (brk[q] == x and (side > 0 or q == 0)))
        k = min(k, n - 1)
        return phys(k, sol.sol((x - brk[k]) / h[k])[4 * k:4 * k + 4])
    return f


def decimal_k(GJ, EC, L, digits=60):
    """4x4 stiffness on (phi_i, psi_i, phi_j, psi_j) from the hyperbolic closed form, as floats."""
    getcontext().prec = digits
    GJ, EC, L = Decimal(GJ), Decimal(EC), Decimal(L)
    k = (GJ / EC).sqrt()
    z = k * L
    ez = z.exp()
    s, c = (ez - 1 / ez) / 2, (ez + 1 / ez) / 2
    D = 2 * (1 - c) + z * s
    g = GJ / D
    a, b, cc, d = k * s, c - 1, (z * c - s) / k, (s - z) / k
    M = [[a, b, -a, b], [b, cc, -b, d], [-a, -b, a, -b], [b, d, -b, cc]]
    return np.array([[float(g * v) for v in row] for row in M])


def beam(n=1, L=3000.0, torsion="warping", loads=None, supports=None, warping=None, releases=None,
         section=None, analysis=None, combination=None, version="1.1.0", reverse=(), roll=None):
    """A straight beam along global X made of ``n`` equal collinear members M0..M(n-1), nodes N0..Nn.
    Default supports: both end nodes fixed in all six DOFs (twist held; warping as the model says)."""
    nodes = {f"N{k}": {"x": L * k / n, "y": 0.0, "z": 0.0} for k in range(n + 1)}
    members = {}
    for k in range(n):
        i, j = (f"N{k + 1}", f"N{k}") if k in reverse else (f"N{k}", f"N{k + 1}")
        members[f"M{k}"] = {"i": i, "j": j, "section": "S", "material": "steel"}
    for mid, v in (warping or {}).items():
        members[mid]["warping"] = v
    for mid, v in (releases or {}).items():
        members[mid]["releases"] = v
    for mid, v in (roll or {}).items():
        members[mid]["orientation"] = {"roll": v}
    doc = {"formatVersion": version, "units": {"force": "N", "length": "mm"}, "conventions": {"verticalAxis": "Z"},
           "nodes": nodes,
           "supports": supports if supports is not None else {"N0": {"type": "fixed"}, f"N{n}": {"type": "fixed"}},
           "materials": {"steel": {"E": E, "G": G, "Fy": 345.0}},
           "sections": {"S": dict(section or SECTION)},
           "members": members,
           "loadCases": {"A": {"loads": loads if loads is not None else []}},
           "combinations": {"C": {"factors": {"A": 1.0}, **(combination or {})}},
           "analysis": {"shearDeformation": False, **(analysis or {})}}
    if torsion is not None:
        doc["analysis"]["torsion"] = torsion
    return doc


def stiffnesses(model, section="S", material="steel"):
    """(G J, E Cw) of a section of a built model."""
    sec, mat = model.sections[section], model.materials[material]
    return mat.G * sec.J, mat.E * sec.Cw
