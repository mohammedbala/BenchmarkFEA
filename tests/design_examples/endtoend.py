"""End-to-end reproductions of the AISC Design Examples (Version 16.0) with the member given by its
STANDARD SHAPE NAME.

Path of every test that uses this module::

    input document (kip, in.; section {"type": "standard", "shape": <name>})
        -> benchfea.model.build_model      (the shape is looked up in the USER'S shapes database at run time)
        -> benchfea.solve.analyze          (required strengths from the example's loads)
        -> benchfea.design.check           (every limit state of the member)

and the values the example PRINTS are compared with ``assert_printed`` -- the single tolerance policy of
``tests/design_examples/__init__.py``, unchanged.

The records are in ``aisc_design_examples_v16_endtoend.json``: per example the shape designation, material,
length, bracing and loads the example states and the values it prints.  No section property is recorded
there: the properties come from the database, which is NOT part of the repository
(data/user/README.md), so these tests are skipped without it (fixture ``shapes_db``).

One member model serves every example: a simply supported member along global X (pinned at A, roller at
B, twist held at A), vertical axis Z, so that a load along Z bends the member about its major axis.
"""
import json
from pathlib import Path

from . import FT, POLICY, REL_TOL, assert_printed          # noqa: F401  (the one policy)

_DATA = json.loads((Path(__file__).parent / "aisc_design_examples_v16_endtoend.json").read_text(encoding="utf-8"))
SOURCE = _DATA["source"]
E_KSI, G_KSI = 29000.0, 11200.0


def example(example_id: str) -> dict:
    return _DATA["examples"][example_id]


def model_data(shape, length, *, Fy, Fu=None, method="LRFD", loads=None, design=None, second_order=False,
               service=None, overrides=None):
    """Input document of the one-member model (kip, in.).

    ``loads`` (all optional): ``w_major`` / ``w_minor`` uniform load (kip/in., magnitude) bending the member
    about its major / minor axis; ``points_major``: [(relative position, kip)]; ``axial``: force at the
    roller end, tension positive; ``M_major`` / ``M_minor``: equal and opposite end moments (kip-in., a
    uniform moment diagram); ``torque``: torsional moment (kip-in.) applied at the roller end, where the
    twist is free (the twist is held at A: a constant torsional moment along the member).
    ``service``: the same keys, a serviceability combination.
    ``design``: the design variables of the member (Lb, Cb, Kx, bracing, An, U, ...).
    """
    def case(spec):
        out = []
        if spec.get("w_major"):
            out.append({"type": "memberDistributed", "member": "m", "direction": "Z", "w1": -spec["w_major"]})
        if spec.get("w_minor"):
            out.append({"type": "memberDistributed", "member": "m", "direction": "Y", "w1": -spec["w_minor"]})
        for rel, p in spec.get("points_major", ()):
            out.append({"type": "memberPoint", "member": "m", "direction": "Z", "value": -p, "position": rel})
        if spec.get("axial"):
            out.append({"type": "nodal", "node": "B", "Fx": spec["axial"]})
        if spec.get("torque"):
            out.append({"type": "nodal", "node": "B", "Mx": spec["torque"]})
        for key, comp in (("M_major", "My"), ("M_minor", "Mz")):
            if spec.get(key):
                out.append({"type": "nodal", "node": "A", comp: spec[key]})
                out.append({"type": "nodal", "node": "B", comp: -spec[key]})
        return out

    material = {"E": E_KSI, "G": G_KSI, "Fy": Fy}
    if Fu is not None:
        material["Fu"] = Fu
    section = {"type": "standard", "shape": shape}
    if overrides:
        section["overrides"] = dict(overrides)
    strength = {"factors": {"R": 1.0}}
    if second_order:
        strength["analysisType"] = "secondOrder"
    data = {
        "formatVersion": "1.0.0", "units": {"force": "kip", "length": "in"}, "conventions": {"verticalAxis": "Z"},
        "nodes": {"A": {"x": 0, "y": 0, "z": 0}, "B": {"x": length, "y": 0, "z": 0}},
        "supports": {"A": {"dofs": {"ux": "fixed", "uy": "fixed", "uz": "fixed", "rx": "fixed"}},
                     "B": {"dofs": {"uy": "fixed", "uz": "fixed"}}},
        "materials": {"steel": material},
        "sections": {"sec": section},
        "members": {"m": {"i": "A", "j": "B", "section": "sec", "material": "steel"}},
        "loadCases": {"R": {"loads": case(loads or {})}},
        "combinations": {"required": strength},
        "analysis": {"shearDeformation": False},
        "design": {"defaults": {"method": method}, "members": {"m": dict(design or {})}},
    }
    if service:
        data["loadCases"]["S"] = {"loads": case(service)}
        data["combinations"]["service"] = {"factors": {"S": 1.0}, "purpose": "serviceability"}
    return data


class Run:
    """Result of one end-to-end run: ``check(name)`` is the envelope check of that limit state; the
    accessors return numbers in kip and in. (the units of the Design Examples)."""

    def __init__(self, data):
        from benchfea import design, solve
        from benchfea.model import build_model
        self.model = build_model(data)
        self.results = solve.analyze(self.model)
        self.out = design.check(self.model, self.results)
        self.member = self.out.members["m"]
        self.units = self.model.units

    def check(self, name):
        hits = [c for c in self.member.checks if c.name == name]
        assert len(hits) == 1, f"{name!r}: {[c.name for c in self.member.checks]}"
        return hits[0]

    def names(self):
        return [c.name for c in self.member.checks]

    def conv(self, value, dimension):
        return float(self.units.from_internal(value, dimension))

    def capacity(self, c):
        return self.conv(c.capacity, c.dimension)

    def nominal(self, c):
        return self.conv(c.nominal, c.dimension)

    def demand(self, c):
        return self.conv(c.demand, c.dimension)

    def detail(self, c, prefix):
        """The intermediate value of ``c`` with the key ``prefix``, else the one whose key starts with
        ``prefix`` (exactly one), in kip, in."""
        hits = [(k, v) for k, v in c.details.items() if k == prefix]
        hits = hits or [(k, v) for k, v in c.details.items() if k.startswith(prefix)]
        assert len(hits) == 1, f"{prefix!r}: {list(c.details)}"
        value, dimension = hits[0][1][0], hits[0][1][1]
        return self.conv(value, dimension) if isinstance(value, (int, float)) else value

    def input(self, c, name):
        value, dimension, source = c.inputs[name]
        return (self.conv(value, dimension) if isinstance(value, (int, float)) else value), source


def run(shape, length, **kw) -> Run:
    return Run(model_data(shape, length, **kw))
