"""The exact warping-torsion member (``benchfea.solve.torsion``): stiffness, fixed-end actions and the
closed-form state, against references that share no code with it (60-digit evaluation, a collocation
boundary-value solver, statics) and against the limits of the theory (THEORY.md section 18)."""
import math

import numpy as np
import pytest

from benchfea.solve import torsion as T
from benchfea.solve.torsion import TorsionMember, fixed_end, stiffness
from benchfea.solve.warping import TorsionLink
from warping_reference import bvp_member, decimal_k

L0, EC0 = 123.0, 4.5e11
SC = np.array([1.0, L0, 1.0, L0])


def _gj(z, L=L0, EC=EC0):
    return z * z * EC / L ** 2


# ------------------------------------------------------------------------------------ stiffness
@pytest.mark.parametrize("exponent", np.linspace(-7.0, 2.8, 50))
def test_stiffness_agrees_with_60_digits(exponent):
    z = 10.0 ** exponent                      # cosh(z) is representable in the 60-digit evaluation up to here
    K = stiffness(_gj(z), EC0, L0)
    ref = decimal_k(_gj(z), EC0, L0)
    assert np.abs(K / ref - 1.0).max() < 5e-15


@pytest.mark.parametrize("z", [1e3, 1e4, 1e6, 1e8])
def test_stiffness_of_a_long_member_does_not_overflow(z):
    GJ = _gj(z)
    K = stiffness(GJ, EC0, L0)
    assert np.isfinite(K).all()
    k = z / L0                               # asymptote: sinh = cosh, D = (z - 2) sinh z
    ref = GJ / (z - 2.0) * np.array([[k, 1, -k, 1], [1, (z - 1) / k, -1, 1 / k], [-k, -1, k, -1],
                                     [1, 1 / k, -1, (z - 1) / k]])
    assert np.abs(K / ref - 1.0).max() < 1e-12


@pytest.mark.parametrize("z", [1e-7, 1e-3, 0.5, 2.999, 3.001, 30.0, 800.0])
def test_stiffness_structure(z):
    K = stiffness(_gj(z), EC0, L0)
    assert np.array_equal(K, K.T)
    assert np.abs(K @ np.array([1.0, 0.0, 1.0, 0.0])).max() == 0.0          # a rigid twist costs nothing
    lam = np.linalg.eigvalsh(K / np.outer(SC, SC))
    assert abs(lam[0]) < 1e-12 * lam[-1] and (lam[1:] > 0.0).all()         # one zero, three positive


def test_series_and_scaled_forms_meet():
    a = stiffness(_gj(T.SERIES_LIMIT * (1 - 1e-12)), EC0, L0)
    b = stiffness(_gj(T.SERIES_LIMIT * (1 + 1e-12)), EC0, L0)
    assert np.abs(a / b - 1.0).max() < 1e-11


def test_limit_without_st_venant_stiffness_is_the_euler_beam():
    K = stiffness(0.0, EC0, L0)
    b = EC0 / L0 ** 3
    ref = b * np.array([[12, 6 * L0, -12, 6 * L0], [6 * L0, 4 * L0 ** 2, -6 * L0, 2 * L0 ** 2],
                        [-12, -6 * L0, 12, -6 * L0], [6 * L0, 2 * L0 ** 2, -6 * L0, 4 * L0 ** 2]])
    assert np.abs(K / ref - 1.0).max() < 1e-14
    assert np.abs(stiffness(_gj(1e-6), EC0, L0) / ref - 1.0).max() < 1e-12


@pytest.mark.parametrize("z", [1e-5, 0.01, 1.0, 2.5, 7.0, 60.0, 5e3])
def test_condensed_limits(z):
    """Warping free at both ends: exactly G J / L.  Fixed at one end or both: G J_eff / L with
    J_eff = J / (1 - f), f = tanh(z) / z or tanh(z/2) / (z/2)."""
    GJ = _gj(z)
    free = TorsionLink(GJ, EC0, L0, ("free", "free")).K
    # condensing psi out of the beam-like matrix subtracts numbers 12 / z^2 times larger than G J / L
    assert np.abs(free * L0 / GJ - [[1, -1], [-1, 1]]).max() < 1e-14 * max(1.0, 12.0 / z ** 2)

    def one_minus(y):                         # 1 - tanh(y) / y, as a series where the difference loses digits
        return 1.0 - math.tanh(y) / y if y > 0.05 else y ** 2 / 3 - 2 * y ** 4 / 15 + 17 * y ** 6 / 315

    for cond, y in ((("free", "fixed"), z), (("fixed", "free"), z), (("fixed", "fixed"), z / 2)):
        K = TorsionLink(GJ, EC0, L0, cond).K
        assert K[0, 0] * L0 / GJ == pytest.approx(1.0 / one_minus(y), rel=1e-9)
        assert np.abs(K / K[0, 0] - [[1, -1], [-1, 1]]).max() < 1e-12


def test_large_z_is_the_st_venant_member_with_end_layers():
    K = TorsionLink(_gj(1e5), EC0, L0, ("fixed", "fixed")).K
    assert K[0, 0] * L0 / _gj(1e5) == pytest.approx(1.0, rel=1e-4)        # J_eff -> J as Cw -> 0


# ---------------------------------------------------------------------------- fixed-end actions
def _loads(L, kind):
    if kind == "point":
        return [(0.37 * L, 2.0e5)], []
    if kind == "uniform":
        return [], [(0.0, L, 40.0, 40.0)]
    if kind == "linear":
        return [], [(0.0, L, -30.0, 90.0)]
    if kind == "partial":
        return [], [(0.2 * L, 0.75 * L, 20.0, 70.0)]
    return [(0.0, 1.0e5), (0.6 * L, -3.0e5), (L, 5.0e4)], [(0.1 * L, 0.5 * L, 10.0, 50.0), (0.3 * L, L, -25.0, 5.0)]


def _total(points, dists):
    return sum(M for _, M in points) + sum(0.5 * (m1 + m2) * (b - a) for a, b, m1, m2 in dists)


@pytest.mark.parametrize("kind", ["point", "uniform", "linear", "partial", "mixed"])
@pytest.mark.parametrize("z", [1e-6, 1e-2, 0.7, 1.999, 2.001, 5.0, 40.0, 900.0, 1e6])
def test_fixed_end_actions_are_in_equilibrium_and_finite(kind, z):
    points, dists = _loads(L0, kind)
    f = fixed_end(_gj(z), EC0, L0, points, dists)
    assert np.isfinite(f).all()
    tot = _total(points, dists)
    scale = sum(abs(M) for _, M in points) + sum(0.5 * (abs(m1) + abs(m2)) * (b - a) for a, b, m1, m2 in dists)
    assert abs(f[0] + f[2] + tot) < 1e-12 * scale                         # torque equilibrium


@pytest.mark.parametrize("z", [1e-6, 0.3, 1.999, 2.001, 9.0, 300.0])
def test_fixed_end_actions_of_symmetric_loads_are_symmetric(z):
    for points, dists in (([(0.5 * L0, 1.0e5)], []), ([], [(0.0, L0, 40.0, 40.0)]),
                          ([], [(0.25 * L0, 0.75 * L0, 12.0, 12.0)])):
        f = fixed_end(_gj(z), EC0, L0, points, dists)
        assert f[0] == pytest.approx(f[2], rel=1e-11)
        assert f[1] == pytest.approx(-f[3], rel=1e-11)                    # W_i = -B(0), W_j = +B(L), B symmetric


def test_fixed_end_actions_without_st_venant_stiffness_are_those_of_the_beam():
    # GJ -> 0: the clamped Euler beam under the "transverse load" m: uniform load q -> end "moments" q L^2 / 12
    q = 40.0
    f = fixed_end(_gj(1e-7), EC0, L0, [], [(0.0, L0, q, q)])
    assert f[0] == pytest.approx(-q * L0 / 2, rel=1e-10) and f[2] == pytest.approx(-q * L0 / 2, rel=1e-10)
    assert f[1] == pytest.approx(-q * L0 ** 2 / 12, rel=1e-10) and f[3] == pytest.approx(q * L0 ** 2 / 12, rel=1e-10)
    P, a = 2.0e5, 0.3 * L0                    # point load: the beam's fixed-end moments P a b^2 / L^2, P a^2 b / L^2
    b = L0 - a
    f = fixed_end(_gj(1e-7), EC0, L0, [(a, P)], [])
    assert f[1] == pytest.approx(-P * a * b ** 2 / L0 ** 2, rel=1e-10)
    assert f[3] == pytest.approx(P * a ** 2 * b / L0 ** 2, rel=1e-10)
    assert f[0] == pytest.approx(-P * b ** 2 * (3 * a + b) / L0 ** 3, rel=1e-10)


@pytest.mark.parametrize("kind", ["point", "uniform", "linear", "partial", "mixed"])
@pytest.mark.parametrize("z", [0.4, 1.9, 2.1, 6.0, 25.0])
def test_fixed_end_actions_and_state_against_a_boundary_value_solver(kind, z):
    """Independent route: collocation solution of the differential equation on every load-free span,
    joined at the load break points by the interface conditions (scipy.integrate.solve_bvp)."""
    L, EC = 2000.0, 3.0e15
    GJ = _gj(z, L, EC)
    points, dists = _loads(L, kind)
    inner = [(a, M) for a, M in points if 0.0 < a < L]
    M0 = sum(M for a, M in points if a == 0.0)
    ML = sum(M for a, M in points if a == L)
    for d in (np.zeros(4), np.array([0.011, 2.0e-6, -0.007, -3.0e-6])):
        st = TorsionMember(GJ, EC, L, points, dists).state(d)
        ref = bvp_member(GJ, EC, L, d, inner, dists)
        stations = [(x, -1) for x in np.linspace(0.0, L, 21)] + [(a, s) for a, _ in inner for s in (-1, +1)]
        refs = np.array([ref(x, side) for x, side in stations])
        got = np.array([[v.phi, v.psi, v.B, v.T] for v in (st.at(x, side) for x, side in stations)])
        got[0, 3] -= M0             # the station (0, -1) is before a torque applied at x = 0; the reference
        #                             has no load at the very ends and starts just inside
        for c, name in enumerate(("phi", "psi", "B", "T")):
            scale = np.abs(refs[:, c]).max()
            assert np.abs(got[:, c] - refs[:, c]).max() < 2e-7 * scale, (name, d[0])
        # end actions (the end torques include the concentrated torques applied at x = 0 and x = L)
        a0, aL = ref(0.0, -1), ref(L, +1)
        F = st.end_actions
        scale_T, scale_B = max(abs(a0[3]), abs(aL[3])), max(abs(a0[2]), abs(aL[2]))
        assert abs(-F[0] - (a0[3] + M0)) < 2e-7 * scale_T and abs(F[2] - (aL[3] - ML)) < 2e-7 * scale_T
        assert abs(-F[1] - a0[2]) < 2e-7 * scale_B and abs(F[3] - aL[2]) < 2e-7 * scale_B


# ---------------------------------------------------------------------------------------- state
@pytest.mark.parametrize("z", [1e-7, 1e-3, 0.9, 1.9999, 2.0001, 4.0, 37.0, 710.0, 1e4, 1e6])
def test_state_identities_at_every_station(z):
    """T = Tsv + Tw, Tsv = G J psi, torque statics, and the end values, for any kL -- including
    stations 5.7e-17 L from an end, where a recovery through sub-elements fails."""
    L, EC = 3000.0, 2.4e16
    GJ = _gj(z, L, EC)
    points, dists = _loads(L, "mixed")
    tm = TorsionMember(GJ, EC, L, points, dists)
    d = np.array([0.02, 1.0e-6, -0.01, 4.0e-6])
    st = tm.state(d)
    F = st.end_actions
    tscale = np.abs(F[[0, 2]]).max() + sum(abs(M) for _, M in points)
    bscale = np.abs(F[[1, 3]]).max()
    stations = ([(0.0, -1), (0.0, +1), (5.7e-17 * L, -1), (1e-12 * L, -1), (L * (1 - 2e-16), -1), (L, -1), (L, +1)]
                + [(L * t, -1) for t in np.linspace(0.01, 0.99, 23)] + [(0.6 * L, -1), (0.6 * L, +1)])
    for x, side in stations:
        v = st.at(x, side)
        assert all(math.isfinite(q) for q in v)
        assert abs(v.T - (v.Tsv + v.Tw)) < 1e-12 * tscale
        assert abs(v.Tsv - GJ * v.psi) < 1e-12 * tscale
        left = sum(M for a, M in points if a < x or (a == x and side > 0))
        left += sum(0.5 * (m1 + (m1 + (m2 - m1) * (min(x, b) - a) / (b - a))) * (min(x, b) - a)
                    for a, b, m1, m2 in dists if x > a)
        assert abs(v.T - (-F[0] - left)) < 1e-11 * tscale                 # statics from end i
    a = st.at(0.0, -1)
    assert (a.phi, a.psi, a.B, a.T) == (d[0], d[1], -F[1], -F[0])
    b = st.at(L, +1)
    assert (b.phi, b.psi, b.B, b.T) == (d[2], d[3], F[3], F[2])
    near = st.at(5.7e-17 * L, -1)                                         # next to end i: the end values
    assert abs(near.B - (-F[1])) < 1e-9 * max(bscale, 1e-300) and abs(near.phi - d[0]) < 1e-12 * abs(d[0])
    # jump at the concentrated torque at 0.6 L: T drops by the load, phi / psi / B are continuous
    lo, hi = st.at(0.6 * L, -1), st.at(0.6 * L, +1)
    assert abs((lo.T - hi.T) - (-3.0e5)) < 1e-11 * tscale
    assert abs(lo.B - hi.B) < 1e-11 * max(bscale, 1e-300) and abs(lo.psi - hi.psi) <= 1e-11 * abs(lo.psi) + 1e-300
    tc, pc, sc = st.closure()
    assert abs(tc) < 1e-11 * tscale


@pytest.mark.parametrize("z", [0.02, 0.8, 1.99, 2.01, 5.0, 14.0])
def test_state_satisfies_the_differential_relations(z):
    """psi = phi', B = E Cw psi', Tw = -B' by central differences of the closed-form state."""
    L, EC = 3000.0, 2.4e16
    GJ = _gj(z, L, EC)
    tm = TorsionMember(GJ, EC, L, [(0.25 * L, 2.0e5)], [(0.4 * L, 0.9 * L, 30.0, -80.0)])
    st = tm.state(np.array([0.01, 3.0e-6, 0.03, -2.0e-6]))
    h = 1.0e-4 * L
    for x in (0.1 * L, 0.33 * L, 0.6 * L, 0.8 * L, 0.95 * L):
        a, b, v = st.at(x - h), st.at(x + h), st.at(x)
        ref = [abs(st.at(t * L).psi) for t in (0.1, 0.5, 0.9)]
        assert abs((b.phi - a.phi) / (2 * h) - v.psi) < 1e-6 * max(ref)
        refB = max(abs(st.at(t * L).B) for t in (0.0, 0.25, 0.5, 1.0))
        assert abs(EC * (b.psi - a.psi) / (2 * h) - v.B) < 1e-5 * refB
        refT = max(abs(st.at(t * L).T) for t in (0.0, 0.5, 1.0))
        assert abs(-(b.B - a.B) / (2 * h) - v.Tw) < 1e-5 * refT


def test_the_two_representations_of_the_state_meet():
    """Just below and just above ``POLYNOMIAL_LIMIT`` the state is computed by different formulas."""
    L, EC = 3000.0, 2.4e16
    points, dists = _loads(L, "mixed")
    d = np.array([0.02, 1.0e-6, -0.01, 4.0e-6])
    out = []
    for z in (T.POLYNOMIAL_LIMIT * (1 - 1e-13), T.POLYNOMIAL_LIMIT * (1 + 1e-13)):
        st = TorsionMember(_gj(z, L, EC), EC, L, points, dists).state(d)
        out.append(np.array([list(st.at(x)) for x in np.linspace(0.0, L, 41)[1:-1]]))
    scale = np.abs(out[0]).max(axis=0)
    assert (np.abs(out[0] - out[1]).max(axis=0) < 1e-9 * scale).all()


@pytest.mark.parametrize("z", [0.5, 1.99, 2.01, 20.0])
def test_mirrored_member_gives_the_mirrored_state(z):
    """x -> L - x: phi and B keep their sign, psi and the torques change it; loads keep their sign."""
    L, EC = 3000.0, 2.4e16
    GJ = _gj(z, L, EC)
    points, dists = _loads(L, "mixed")
    d = np.array([0.02, 1.0e-6, -0.01, 4.0e-6])
    a = TorsionMember(GJ, EC, L, points, dists).state(d)
    b = TorsionMember(GJ, EC, L, [(L - x, M) for x, M in points],
                      [(L - x2, L - x1, m2, m1) for x1, x2, m1, m2 in dists]).state(np.array([d[2], -d[3], d[0], -d[1]]))
    for x in np.linspace(0.05 * L, 0.95 * L, 13):
        va, vb = a.at(x, -1), b.at(L - x, +1)
        s = max(abs(q) for q in va)
        for name, sign in (("phi", 1), ("psi", -1), ("B", 1), ("Tsv", -1), ("Tw", -1), ("T", -1)):
            ref = max(abs(getattr(a.at(t * L), name)) for t in (0.0, 0.3, 0.7, 1.0)) or s
            assert abs(getattr(va, name) - sign * getattr(vb, name)) < 1e-9 * ref, name


def test_state_against_multiprecision_when_available():
    """Piecewise general solution with continuity conditions in 140-digit arithmetic (needs mpmath)."""
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 140
    worst = 0.0
    for z in (1e-6, 0.03, 1.0, 1.999, 2.001, 3.5, 17.0, 400.0, 1e5):
        L, EC = 800.0, 7.0e12
        GJ = _gj(z, L, EC)
        a = 0.37 * L
        M, d = 2.0e5, [0.01, 3.0e-6, -0.02, 5.0e-6]
        k = mp.sqrt(mp.mpf(GJ) / EC)
        # two spans, unknown coefficients (c1 + c2 x + c3 exp(-k x) + c4 exp(-k (h - x))) per span
        spans = [(mp.mpf(0), mp.mpf(a)), (mp.mpf(a), mp.mpf(L))]

        def row(span, x, der):
            x0, x1 = spans[span]
            xi, h = x - x0, x1 - x0
            e1, e2 = mp.exp(-k * xi), mp.exp(-k * (h - xi))
            return [[1, xi, e1, e2], [0, 1, -k * e1, k * e2], [0, 0, k * k * e1, k * k * e2],
                    [0, 0, -k ** 3 * e1, k ** 3 * e2]][der]

        A, rhs = mp.zeros(8, 8), mp.zeros(8, 1)
        def put(r, span, x, der, f=1):
            for c, v in enumerate(row(span, x, der)):
                A[r, 4 * span + c] += f * v
        put(0, 0, 0, 0); rhs[0] = d[0]
        put(1, 0, 0, 1); rhs[1] = d[1]
        put(2, 1, mp.mpf(L), 0); rhs[2] = d[2]
        put(3, 1, mp.mpf(L), 1); rhs[3] = d[3]
        for r, der in ((4, 0), (5, 1), (6, 2)):
            put(r, 0, mp.mpf(a), der); put(r, 1, mp.mpf(a), der, -1)
        put(7, 1, mp.mpf(a), 1, GJ); put(7, 1, mp.mpf(a), 3, -EC)
        put(7, 0, mp.mpf(a), 1, -GJ); put(7, 0, mp.mpf(a), 3, EC)
        rhs[7] = -M
        c = mp.lu_solve(A, rhs)

        def ref(x):
            span = 0 if x <= a else 1
            v = [sum(c[4 * span + q] * row(span, mp.mpf(x), der)[q] for q in range(4)) for der in range(4)]
            return float(v[0]), float(v[1]), float(EC * v[2]), float(GJ * v[1] - EC * v[3])

        st = TorsionMember(GJ, EC, L, [(a, M)], []).state(np.array(d))
        xs = [5.7e-17 * L, 0.1 * L, 0.3 * L, 0.5 * L, 0.9 * L, L * (1 - 1e-13)]
        refs = np.array([ref(x) for x in xs])
        got = np.array([[v.phi, v.psi, v.B, v.T] for v in (st.at(x) for x in xs)])
        # round-off of the end actions K d + f is relative to |K| |d|
        Kd = (np.abs(st.member.K) @ np.abs(d) + np.abs(st.member.f))
        scales = [np.abs(refs[:, 0]).max(), np.abs(refs[:, 1]).max(), max(np.abs(refs[:, 2]).max(), Kd[1]),
                  max(np.abs(refs[:, 3]).max(), Kd[0])]
        worst = max(worst, max(np.abs(got[:, q] - refs[:, q]).max() / scales[q] for q in range(4)))
    assert worst < 1e-10, worst


# ------------------------------------------------------------- short partial loads (review round)
def _beam_limit_fixed_end(L, a, b, m1, m2):
    """Fixed-end actions for G J = 0 (the clamped Euler beam, E Cw phi'''' = m) in exact rational
    arithmetic: start state (0, 0, B0, T0), phi(L) = psi(L) = 0 with the load integrals in closed form."""
    from fractions import Fraction as Fr
    L, a, b, m1, m2 = (Fr(v) for v in (L, a, b, m1, m2))
    s = (m2 - m1) / (b - a)

    def integral(p):                          # int_a^b m(u) (L - u)^p du, m(u) = m1 + s (u - a)
        # with t = L - u:  m = m1 + s (L - a - t);  int_{L-b}^{L-a} (m1 + s (L - a)) t^p - s t^(p+1) dt
        lo, hi, c = L - b, L - a, m1 + s * (L - a)
        return c * (hi ** (p + 1) - lo ** (p + 1)) / (p + 1) - s * (hi ** (p + 2) - lo ** (p + 2)) / (p + 2)

    # phi(L) EC = B0 L^2/2 - T0 L^3/6 + I3/6 = 0;  psi(L) EC = B0 L - T0 L^2/2 + I2/2 = 0
    I0, I1, I2, I3 = (integral(p) for p in range(4))
    T0 = (3 * L * I2 - 2 * I3) / L ** 3
    B0 = (T0 * L ** 2 / 2 - I2 / 2) / L
    TL = T0 - I0
    BL = B0 - T0 * L + I1
    return [float(v) for v in (-T0, -B0, TL, BL)]


@pytest.mark.parametrize("width", [0.3, 1e-3, 1e-6, 3e-9])
@pytest.mark.parametrize("where", ["start", "inside", "end"])
def test_short_partial_load_on_the_beam_limit_against_exact_arithmetic(width, where):
    """A line torque over a short part of the member must not lose digits with the ratio of the member
    length to the loaded length (the difference of two loads running on to the member end does)."""
    L = 3170.0
    w = width * L
    a = {"start": 0.0, "inside": 0.41 * L, "end": L - w}[where]
    b = L if where == "end" else a + w
    m1, m2 = 5.0e8, 9.0e8
    f = fixed_end(0.0, 7.3e15, L, [], [(a, b, m1, m2)])
    ref = _beam_limit_fixed_end(L, a, b, m1, m2)
    tot = 0.5 * (m1 + m2) * (b - a)
    scale = np.array([tot, tot * L, tot, tot * L])
    assert (np.abs(f - ref) < 1e-13 * scale).all(), np.abs(f - ref) / scale


@pytest.mark.parametrize("z", [1e-3, 0.6, 1.99, 2.01, 30.0])
@pytest.mark.parametrize("width", [1e-2, 1e-5, 1e-9])
def test_short_partial_load_is_the_integral_of_concentrated_torques(z, width):
    """Superposition: the fixed-end actions and the field of a line torque are the integral of those of
    concentrated torques over the loaded length (Gauss-Legendre quadrature; the integrand is smooth)."""
    L, EC = 3170.0, 7.3e15
    GJ = _gj(z, L, EC)
    a = 0.41 * L
    b = a + width * L
    w = b - a                                 # the loaded length as the member sees it (b is rounded)
    m1, m2 = 5.0e8, -2.0e8
    xs, ws = np.polynomial.legendre.leggauss(8)
    us = a + 0.5 * w * (xs + 1.0)
    weights = 0.5 * w * ws * (m1 + (m2 - m1) * 0.5 * (xs + 1.0))
    f = fixed_end(GJ, EC, L, [], [(a, b, m1, m2)])
    ref = sum(wt * fixed_end(GJ, EC, L, [(u, 1.0)], []) for u, wt in zip(us, weights))
    tot = 0.5 * (abs(m1) + abs(m2)) * w
    lam = min(L, L / z)
    scale = np.array([tot, tot * lam, tot, tot * lam])
    assert (np.abs(f - ref) < 1e-12 * scale).all(), np.abs(f - ref) / scale
    zero = np.zeros(4)
    st = TorsionMember(GJ, EC, L, [], [(a, b, m1, m2)]).state(zero)
    parts = [TorsionMember(GJ, EC, L, [(u, 1.0)], []).state(zero) for u in us]
    for x in (0.05 * L, 0.3 * L, 0.6 * L, 0.97 * L):
        got = np.array(st.at(x))
        want = sum(wt * np.array(p.at(x)) for p, wt in zip(parts, weights))
        psi = tot * lam ** 2 / EC
        sc = np.array([psi * lam, psi, tot * lam, tot, tot, tot])
        assert (np.abs(got - want) < 1e-12 * sc).all(), (x / L, np.abs(got - want) / sc)
