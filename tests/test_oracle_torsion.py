"""The torsion line of the ODE oracle (benchfea.oracle.TorsionLine) against closed forms worked in the
docstrings, against the beam-in-tension identity solved by the existing beam oracle, and at the extremes
of k L.

Every closed form is derived in the docstring of its test from the equations stated in
benchfea/oracle/torsion.py (phi' = psi, E Cw psi' = B, B' = G J psi - T, T' = -m); none is quoted from a
reference, and no code of ``benchfea.solve`` is used in this file.
"""
import math

import pytest

from benchfea.oracle import Beam, OracleError, TorsionLine
from benchfea.oracle.torsion import MAX_KL

G, E = 77000.0, 200000.0
J, CW, L = 5.0e5, 4.0e11, 4000.0
GJ, EC = G * J, E * CW
K = math.sqrt(GJ / EC)
Z = K * L                       # 2.77
TOL = 5e-9


def rel(a, b, scale=None):
    return abs(a - b) / (abs(b) if scale is None else scale)


def test_cantilever_with_restrained_warping_at_the_root():
    """Twist and warping held at 0, torque T0 at the free end L (B(L) = 0).  T = T0 everywhere, so
    E Cw psi'' - G J psi = -T0: psi = T0/GJ (1 - cosh kx + tanh(kL) sinh kx)  (psi(0) = 0, psi'(L) = 0).
    Integrating: phi(L) = T0 L/GJ (1 - tanh(kL)/(kL));  B(0) = E Cw psi'(0) = (T0/k) tanh(kL)."""
    T0 = 5.0e6
    s = TorsionLine(L, GJ, EC).support(0.0).warping(0.0, "fixed").point(L, T0).solve()
    assert rel(s.phi(L), T0 * L / GJ * (1.0 - math.tanh(Z) / Z)) < TOL
    assert rel(s.B(0.0, +1), T0 / K * math.tanh(Z)) < TOL
    x = 0.3 * L
    psi = T0 / GJ * (1.0 - math.cosh(K * x) + math.tanh(Z) * math.sinh(K * x))
    assert rel(s.psi(x), psi) < TOL
    assert rel(s.Tsv(x), GJ * psi) < TOL and rel(s.Tw(x), T0 - GJ * psi) < TOL
    assert rel(s.T(x), T0) < TOL and abs(s.B(L)) < TOL * T0 / K
    assert rel(s.reactions[0.0], -T0) < TOL
    # the bimoment by the warping restraint on the member end, as an action that works on psi: -B(0)
    assert rel(s.bimoment_reactions[0.0][+1], -T0 / K * math.tanh(Z)) < TOL


def test_warping_free_at_both_ends_is_uniform_torsion():
    """B(0) = B(L) = 0 and T = T0: psi = T0/GJ satisfies E Cw psi'' = G J psi - T0 = 0 with B = 0."""
    T0 = 5.0e6
    s = TorsionLine(L, GJ, EC).support(0.0).point(L, T0).solve()
    for x in (0.0, 0.4 * L, L):
        side = +1 if x == 0.0 else -1
        assert rel(s.psi(x, side), T0 / GJ) < TOL and abs(s.B(x, side)) < TOL * T0 / K
        assert rel(s.phi(x, side), T0 * x / GJ, T0 * L / GJ) < TOL


def test_twist_held_at_both_ends_torque_at_midspan_warping_free():
    """By symmetry T = +-T0/2 and psi(L/2) = 0.  On 0 < x < L/2 with B(0) = 0, psi(L/2) = 0:
    psi = T0/(2GJ) (1 - cosh kx / cosh(kL/2)), so
    phi(L/2) = T0/(2GJ) (L/2 - tanh(kL/2)/k)  and  B(L/2) = -T0/(2k) tanh(kL/2)."""
    T0 = 2.0e6
    s = TorsionLine(L, GJ, EC).support(0.0).support(L).point(L / 2, T0).solve()
    assert rel(s.phi(L / 2), T0 / (2 * GJ) * (L / 2 - math.tanh(Z / 2) / K)) < TOL
    assert rel(s.B(L / 2), -T0 / (2 * K) * math.tanh(Z / 2)) < TOL
    # on the left of the load the torque is the reaction: T(0+) = -R(0) = +T0/2
    assert rel(s.T(L / 2, -1), T0 / 2) < TOL and rel(s.T(L / 2, +1), -T0 / 2) < TOL
    assert rel(s.reactions[0.0], -T0 / 2) < TOL and rel(s.reactions[L], -T0 / 2) < TOL


def test_uniform_torque_with_twist_and_warping_held_at_both_ends():
    """m uniform, phi = psi = 0 at both ends.  T(x) = m (L/2 - x) by symmetry.  With u = x - L/2:
    E Cw psi'' - G J psi = m u  ->  psi = -m u/GJ + A sinh(k u),  psi(+-L/2) = 0 gives
    A = m L / (2 GJ sinh(kL/2)).  Midspan twist = -int_{-L/2}^{0} psi du
    = m L^2/(8 GJ) - m L (cosh(kL/2) - 1)/(2 GJ k sinh(kL/2)) = m L^2/(8GJ) (1 - tanh(kL/4)/(kL/4))."""
    m = 2000.0
    s = (TorsionLine(L, GJ, EC).support(0.0).support(L).warping(0.0, "fixed").warping(L, "fixed")
         .dist(0.0, L, m).solve())
    assert rel(s.phi(L / 2), m * L ** 2 / (8 * GJ) * (1.0 - math.tanh(Z / 4) / (Z / 4))) < TOL
    assert rel(s.T(0.0, +1), m * L / 2) < TOL
    # end bimoment: B(0) = E Cw psi'(0) = E Cw (-m/GJ + A k cosh(kL/2)) = (m/k^2) (kL/2 coth(kL/2) - 1)
    assert rel(s.B(0.0, +1), m / K ** 2 * (Z / 2 / math.tanh(Z / 2) - 1.0)) < TOL


def test_piece_without_warping_stiffness_next_to_a_warping_piece():
    """Two halves: the left one without warping stiffness, the right one with it and warping free at the
    junction (the default there) and at the end.  Twist held at 0, torque T0 at L: every piece is in
    uniform torsion, phi(L) = T0 (L/2)/GJ1 + T0 (L/2)/GJ2."""
    T0, GJ1 = 1.0e6, 2.0 * GJ
    s = (TorsionLine(L, [(0.0, L / 2, GJ1), (L / 2, L, GJ)], [(0.0, L / 2, 0.0), (L / 2, L, EC)])
         .support(0.0).point(L, T0).solve())
    assert rel(s.phi(L), T0 * L / 2 / GJ1 + T0 * L / 2 / GJ) < TOL
    assert abs(s.B(0.75 * L)) < TOL * T0 / K and s.B(0.25 * L) == 0.0
    with pytest.raises(OracleError):
        (TorsionLine(L, GJ, [(0.0, L / 2, 0.0), (L / 2, L, EC)]).support(0.0).warping(L / 2, "continuous", side=+1)
         .point(L, T0).solve())


def test_warping_interrupted_at_a_joint_differs_from_continuous_warping():
    """Twist held at both ends, torque at midspan.  With warping continuous at midspan the closed form
    of the test above holds; with both sides stated free there, each half is in uniform torsion and
    phi(L/2) = (T0/2)(L/2)/GJ."""
    T0 = 2.0e6
    s = TorsionLine(L, GJ, EC).support(0.0).support(L).point(L / 2, T0).warping(L / 2, "free").solve()
    assert rel(s.phi(L / 2), T0 * L / (4 * GJ)) < TOL
    assert abs(s.B(L / 2, -1)) < TOL * T0 / K and abs(s.B(L / 2, +1)) < TOL * T0 / K


def test_imposed_twist_and_twist_spring():
    """Twist held at 0 (warping free), twist spring c at L, imposed twist phi0 at 0: uniform torsion in
    series with the spring: T = -phi0 / (L/GJ + 1/c) ... the torque on the +x face that the spring
    receives is c phi(L); equilibrium of the end joint: T(L-) = -c phi(L) and phi(L) = phi0 + T L/GJ."""
    phi0, c = 1.0e-2, 3.0e8
    s = TorsionLine(L, GJ, EC).support(0.0, rotation=phi0).support(L, twist=c).solve()
    T = -phi0 / (L / GJ + 1.0 / c)
    assert rel(s.T(L / 2), T) < TOL and rel(s.phi(L), phi0 + T * L / GJ) < TOL
    assert rel(s.reactions[L], -c * (phi0 + T * L / GJ)) < TOL


@pytest.mark.parametrize("case", ["cantilever", "fixed-fixed uniform", "point and linear", "interrupted"])
def test_beam_under_tension_identity_with_the_beam_oracle(case):
    """E Cw phi'''' - G J phi'' = m is the beam under a tensile force N: E I v'''' - N v'' = q with
    EI = E Cw, N = G J, v = phi, theta = psi, M = B and Q (the force along the undeformed axis) = T.
    The existing second-order beam oracle therefore solves the same problem; the two integrations must
    agree (both are collocation solutions with tolerance 1e-10, accurate to about 1e-8)."""
    t = TorsionLine(L, GJ, EC)
    b = Beam(L, EI=EC, N=GJ, second_order=True)
    if case == "cantilever":
        t.support(0.0).warping(0.0, "fixed").point(L, 5.0e6)
        b.support(0.0, v="fixed", r="fixed").point(L, P=5.0e6)
    elif case == "fixed-fixed uniform":
        t.support(0.0).support(L).warping(0.0, "fixed").warping(L, "fixed").dist(0.0, L, 2000.0)
        b.support(0.0, v="fixed", r="fixed").support(L, v="fixed", r="fixed").dist(0.0, L, 2000.0)
    elif case == "point and linear":
        t.support(0.0).support(L).warping(0.0, "fixed").point(0.3 * L, 4.0e6).dist(0.25 * L, 0.6 * L, 500.0, 1500.0)
        b.support(0.0, v="fixed", r="fixed").support(L, v="fixed").point(0.3 * L, P=4.0e6).dist(0.25 * L, 0.6 * L,
                                                                                              500.0, 1500.0)
    else:
        # warping free on both sides of an interior joint = an internal hinge of the beam
        t.support(0.0).support(L).warping(0.0, "fixed").warping(0.4 * L, "free").point(0.4 * L, 3.0e6)
        b.support(0.0, v="fixed", r="fixed").support(L, v="fixed").hinge(0.4 * L).point(0.4 * L, P=3.0e6)
    s, r = t.solve(), b.solve()
    scale_t = 5.0e6
    for x in (0.0, 0.1 * L, 0.3 * L, 0.4 * L, 0.6 * L, 0.9 * L, L):
        for side in (-1, +1):
            if (x == 0.0 and side < 0) or (x == L and side > 0):
                continue
            assert rel(s.phi(x, side), r.v(x, side), scale_t * L / GJ) < 1e-7
            assert rel(s.psi(x, side), r.theta(x, side), scale_t / GJ) < 1e-7
            assert rel(s.B(x, side), r.M(x, side), scale_t / K) < 1e-7
            assert rel(s.T(x, side), r.Q(x, side), scale_t) < 1e-7


@pytest.mark.parametrize("z", [1e-6, 1e-3, 0.1, 30.0, 300.0, 500.0])
def test_extremes_of_kl(z):
    """Cantilever closed form of the first test over nine decades of k L.  For k L -> 0 the member is
    the Euler beam in E Cw (phi(L) -> T0 L^3/(3 E Cw)); for large k L the warping restraint is a
    boundary layer of length 1/k and phi(L) -> T0 (L - 1/k)/GJ.  tanh(z)/z is evaluated by its series
    below 1e-2 so that the reference itself has no cancellation."""
    T0 = 5.0e6
    ec = GJ * L * L / z ** 2
    s = TorsionLine(L, GJ, ec).support(0.0).warping(0.0, "fixed").point(L, T0).solve()
    one_minus = z * z / 3.0 - 2.0 * z ** 4 / 15.0 if z < 1e-2 else 1.0 - math.tanh(z) / z
    assert rel(s.phi(L), T0 * L / GJ * one_minus) < 2e-8
    assert rel(s.B(0.0, +1), T0 * L / z * math.tanh(z)) < 2e-8


def test_beyond_the_resolved_range_is_refused_not_guessed():
    ec = GJ * L * L / (2.0 * MAX_KL) ** 2
    with pytest.raises(OracleError, match="beyond the range"):
        TorsionLine(L, GJ, ec).support(0.0).warping(0.0, "fixed").point(L, 1.0).solve()


def test_a_line_that_can_spin_is_not_solved():
    with pytest.raises(OracleError):
        TorsionLine(L, GJ, EC).warping(0.0, "fixed").point(L, 1.0e6).solve()
