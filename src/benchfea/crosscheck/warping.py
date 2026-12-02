"""The warping conditions of the member ends, resolved from the model by the rule of the input format.

This is a second implementation of the joint rule of ``analysis.torsion = "warping"``
(docs/INPUT_REFERENCE.md, docs/THEORY.md 18), written from the rule as documented and sharing no code
with ``benchfea.solve.warping``.  The verification layer uses it for three things:

* to say whether a foreign solver, which has no warping degree of freedom, can represent a model
  (``prepare``): it can when every member that could warp has both warping ends free and carries no
  torque load, because that member IS a St. Venant member;
* to compare the conditions the engine recorded with the rule (tier D);
* to set up the torsion line of the ODE oracle (tier A).

The rule.  A member's torsion can include warping when it is a frame member whose section is a doubly
symmetric I-shape, or a section given by its properties, with Cw > 0.  Each end of such a member states
"auto" (default), "free" or "fixed".  "auto" means: continuous with the ONE other "auto" end at the same
node that belongs to a member of the same section and material, lying on the same axis on the other
side of the node, with the same web plane, where neither end has a rigid offset or a released or
spring-connected twist -- and only if that other end has no second candidate either.  An "auto" end at
a node whose support states ``warping: "fixed"`` is fixed (also when it would have been continuous).
Every other "auto" end is free.
"""
from __future__ import annotations

import math

import numpy as np

__all__ = ["warping_capable_member", "warping_conditions", "torsion_is_uniform", "PARALLEL_TOL"]

PARALLEL_TOL = 1.0e-9          # 1 - |cos| below which two directions are parallel (the documented value)


def warping_capable_member(model, member) -> bool:
    if member.type != "frame":
        return False
    sec = model.sections[member.section]
    cw = getattr(sec, "Cw", None)
    return bool(cw is not None and cw > 0.0 and sec.family in ("I", "general"))


def warping_conditions(model) -> dict:
    """``{(member id, "i" | "j"): (condition, partner)}`` for the members whose torsion can include
    warping; ``condition`` is "free", "fixed" or "continuous", ``partner`` the (member id, end) a
    continuous end shares its warping with (else None).  Empty with ``analysis.torsion = "uniform"``."""
    if getattr(model.analysis, "torsion", "uniform") != "warping":
        return {}
    ends_at: dict = {}
    data: dict = {}
    for mid, m in model.members.items():
        if not warping_capable_member(model, m):
            continue
        R = np.asarray(m.R, float)
        for end, node, stated, offset, k_twist, leaving in (
                ("i", m.i, m.warping_i, m.offset_i, m.k_end_i[3], R[0]),
                ("j", m.j, m.warping_j, m.offset_j, m.k_end_j[3], -R[0])):
            data[(mid, end)] = {"node": node, "stated": stated, "section": m.section, "material": m.material,
                                "eligible": stated == "auto" and not np.any(offset) and math.isinf(k_twist),
                                "leaving": leaving, "web": R[1]}
            ends_at.setdefault(node, []).append((mid, end))
    candidates: dict = {}
    for node, keys in ends_at.items():
        for a in keys:
            da = data[a]
            if not da["eligible"]:
                continue
            candidates[a] = [
                b for b in keys if b != a and data[b]["eligible"]
                and data[b]["section"] == da["section"] and data[b]["material"] == da["material"]
                and float(np.dot(da["leaving"], data[b]["leaving"])) <= -1.0 + PARALLEL_TOL
                and abs(float(np.dot(da["web"], data[b]["web"]))) >= 1.0 - PARALLEL_TOL]
    out = {}
    for key, d in data.items():
        sup = model.supports.get(d["node"])
        if d["stated"] != "auto":
            out[key] = (d["stated"], None)
        elif sup is not None and getattr(sup, "warping", "free") == "fixed":
            out[key] = ("fixed", None)
        else:
            c = candidates.get(key, [])
            if len(c) == 1 and len(candidates.get(c[0], [])) == 1:
                out[key] = ("continuous", c[0])
            else:
                out[key] = ("free", None)
    return out


def torsion_is_uniform(model, member_id: str, conditions: dict, has_torque_load: bool) -> bool:
    """Is the torsion of this member exactly uniform (St. Venant) torsion?  Yes when it cannot warp, and
    when both warping ends are free and no torque acts on it between its ends: with B = 0 at both ends
    and T constant, the solution of E Cw phi'''' - G J phi'' = 0 is the linear twist T x / GJ."""
    a, b = conditions.get((member_id, "i")), conditions.get((member_id, "j"))
    if a is None or b is None:
        return True
    return a[0] == "free" and b[0] == "free" and not has_torque_load
