"""Tasks of the benchmark (benchfea.bench.tasks): cases with a verified reference, the four task types,
what is public and what is hidden.  docs/BENCHMARK.md."""
import copy
import json

import pytest
from bench_helpers import CELLS, case, full_coverage_registry, leaves, task

from benchfea.bench import curveballs, generate
from benchfea.bench import tasks as T
from benchfea.bench.families._common import Draw
from benchfea.model import build_model
from benchfea.solve import analyze


# ------------------------------------------------------------------------------------------- cases
def test_derived_seed_chain_is_deterministic_and_carries_the_split():
    import hashlib

    from benchfea.bench import splits
    held = tuple(splits.load_splits()["heldOutCombinations"][0])
    train = next((f, c) for f, c in splits.combinations("train") if f == held[0])
    chain = [T.derived_seed(*train, 7, 2, k) for k in range(4)]
    assert chain == [T.derived_seed(*train, 7, 2, k) for k in range(4)]
    assert len(set(chain)) == 4 and all(0 <= s < 2 ** 31 for s in chain)
    assert 7 not in chain                                         # the instance seed is never the generator seed
    # the documented formula: 30 bits of SHA-256 of the text, then the split bit
    text = f"benchfea.bench|task-chain|{T.TASK_VERSION}|train|{train[0]}|7|2|1"
    assert chain[1] == (int.from_bytes(hashlib.sha256(text.encode()).digest()[:16], "big") >> 98) << 1
    assert T.derived_seed(*train, 8, 2, 1) != chain[1] and T.derived_seed(*train, 7, 3, 1) != chain[1]
    # the curve ball enters through the split only: train pairs of a family share the chain ...
    other = [p for p in splits.combinations("train") if p[0] == train[0] and p != train][0]
    assert [T.derived_seed(*other, 7, 2, k) for k in range(4)] == chain
    # ... a held-out combination with the same instance seed has its own, and so does a held-out seed
    for k in range(4):
        assert T.derived_seed(*train, 7, 2, k) % 2 == 0 and T.derived_seed(*train, 9, 2, k) % 2 == 1
        assert T.derived_seed(*held, 7, 2, k) % 2 == 1 and T.derived_seed(*held, 7, 2, k) != chain[k]
    # held-out pair and train pair agree on a held-out seed (same split, same base models)
    assert T.derived_seed(*held, 9, 2, 0) == T.derived_seed(*train, 9, 2, 0)


def test_case_is_verified_and_the_record_is_the_difference():
    c = case("change")
    assert c["status"] == "verified" and c["effectClass"] == "changes-analysis"
    v = c["verification"]
    assert v["status"] == "verified" and v["kind"] == "results" and set("CDE") <= set(v["tiersPassed"])
    assert not v["tiersNotPassed"]
    record = curveballs.ChangeRecord.from_dict(c["record"])
    assert record.apply(c["base"]["document"]) == c["perturbed"]["document"]
    assert record.revert(c["perturbed"]["document"]) == c["base"]["document"]
    # the served model does not carry the generator's name (it states the seed)
    assert "seed" not in c["perturbed"]["document"]["name"]
    # the reference is the results document the pipeline verified: the engine reproduces it
    model = build_model(copy.deepcopy(c["perturbed"]["document"]))
    assert analyze(model).to_document(model)["combinations"] == v["reference"]["combinations"]


def test_case_is_deterministic():
    a = T.build_case(*CELLS["mechanism"])                       # no cache: built again from nothing
    b = case("mechanism")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_mechanism_case_reference_is_the_verified_diagnosis():
    c = case("mechanism")
    v = c["verification"]
    assert c["effectClass"] == "creates-mechanism" and v["kind"] == "diagnosis" and v["status"] == "verified"
    assert v["tiersPassed"] == ["N", "K", "C", "E"]
    assert v["reference"]["diagnosis"]["nMechanisms"] >= 1
    types = T.task_types_for(c)
    assert types["predict"] and types["design"] and types["diagnose"] is None and types["repair"] is None
    with pytest.raises(T.TaskUnavailable):
        T.make_task(c, "predict", "tool-allowed")


def test_design_only_case_is_quarantined_when_tier_f_does_not_cover_it():
    """The reference of a design-only curve ball is the design results.  On a model that uses limit
    states without tier-F coverage they are not verified, so every attempt of the chain is skipped and
    the skip is logged."""
    name = "design_only_not_covered"
    c = case(name)
    assert c["status"] == "unavailable" and "perturbed" not in c
    assert len(c["skips"]) == T.MAX_ATTEMPTS
    assert [s["attempt"] for s in c["skips"]] == list(range(T.MAX_ATTEMPTS))
    assert [s["generatorSeed"] for s in c["skips"]] == [T.derived_seed(*CELLS[name], k)
                                                         for k in range(T.MAX_ATTEMPTS)]
    covered = [s for s in c["skips"] if s["stage"] == "verify"]
    assert covered and all(s["category"] in ("not-covered", "disagreement", "not-representable") for s in covered)
    assert any(s["category"] == "not-covered" and "tier F" in s["reason"] for s in covered)
    with pytest.raises(T.TaskUnavailable):
        T.make_task(c, "diagnose", "tool-allowed")


def test_design_only_case_is_served_on_its_verified_design_results():
    """Where tier F is passed, the design results are the reference of a design-only case: the predict
    task asks for a design ratio only, and a repair is served only if the curve ball moved a governing
    ratio beyond the zero-credit error."""
    c = case("design_only")
    assert c["status"] == "verified" and c["effectClass"] == "design-only"
    assert c["designVerification"]["status"] == "verified" and "F" in c["designVerification"]["tiersPassed"]
    assert c["base"]["designVerification"]["status"] == "verified"
    # the analysis did not change at all, the design did
    assert c["verification"]["reference"]["combinations"] == c["base"]["verification"]["reference"]["combinations"]
    public, answers = task("design_only", "predict")
    assert [q["kind"] for q in public["quantities"]] == ["designRatio"]
    q = public["quantities"][0]
    value = answers["reference"]["values"][q["id"]]["value"]
    given = c["designVerification"]["designReference"]["members"][q["designMember"]]["governing"]["ratio"]
    base = c["base"]["designVerification"]["designReference"]["members"][q["designMember"]]["governing"]["ratio"]
    assert value == given and abs(given - base) >= 0.05 * max(abs(given), abs(base))
    assert "design results" in public["verification"]["scope"]
    assert task("design_only", "diagnose")[1]["reference"]["category"] == c["record"]["category"]
    move = abs(given - base) / max(abs(given), abs(base))
    if move >= 1.5 * T.REPAIR_TOLERANCE["zero"]:
        rp, ra = task("design_only", "repair")
        assert [x["kind"] for x in rp["quantities"]] == ["designRatio"] and ra["reference"]["designCriterion"] is True
    else:
        with pytest.raises(T.TaskUnavailable, match="design data only"):
            T.make_task(c, "repair", "tool-allowed")


def test_unknown_names_are_errors():
    with pytest.raises(KeyError):
        T.build_case("continuous_beam", "no_such_curve_ball", 0, 1)
    with pytest.raises(ValueError):
        T.make_task(case("change"), "guess", "tool-allowed")
    with pytest.raises(ValueError):
        T.make_task(case("change"), "predict", "with-solver")


# ----------------------------------------------------------------------------------------- predict
HIDDEN_KEYS = ("changeRecord", "curveBall", "generatorSeed", "reference", "intendedModel", "skips", "tiersPassed")


def _keys(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from _keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from _keys(v)


@pytest.mark.parametrize("name,task_type", [("change", "predict"), ("change", "diagnose"), ("change", "repair"),
                                            ("mechanism", "diagnose"), ("mechanism", "repair")])
def test_public_task_holds_nothing_of_the_hidden_part(name, task_type):
    public, answers = task(name, task_type)
    keys = set(_keys(public))
    assert not keys & set(HIDDEN_KEYS)
    text = json.dumps(public)
    cb = CELLS[name][1]
    assert cb not in text and answers["changeRecord"]["target"] not in text
    assert public["id"] == answers["id"] and cb not in public["id"]
    assert public["verification"]["status"] == "verified" and "tiers" not in json.dumps(public["verification"]["status"])
    assert "kind" not in public["verification"]                   # would tell a mechanism from a stable model
    assert answers["verification"]["status"] == "verified" and answers["verification"]["tiersPassed"]
    assert all("tolerances" in t for t in answers["verification"]["tiers"].values())
    assert public["model"] == case(name)["perturbed"]["document"]


def test_predict_quantities_are_those_of_the_given_model():
    public, answers = task("change", "predict")
    ref = answers["reference"]["values"]
    assert [q["id"] for q in public["quantities"]] == list(ref)
    # analysis quantities, then one design ratio: the design results of this model are verified (tier F)
    analysis = [q for q in public["quantities"] if q["kind"] != "designRatio"]
    assert 3 <= len(analysis) <= 6 and public["quantities"] == analysis + public["quantities"][-1:]
    dq = public["quantities"][-1]
    assert dq["kind"] == "designRatio" and "design results" in public["verification"]["scope"]
    design = case("change")["designVerification"]["designReference"]
    assert ref[dq["id"]]["value"] == design["members"][dq["designMember"]]["governing"]["ratio"] > 0
    model = build_model(copy.deepcopy(public["model"]))
    results = analyze(model).to_document(model)
    base = case("change")["base"]["verification"]["reference"]
    moved = 0
    for q in analysis:
        assert "value" not in q and "floor" not in q and q["id"] in public["statement"]
        value = T.extract(q, results)
        assert value == pytest.approx(ref[q["id"]]["value"], rel=1e-12)
        assert ref[q["id"]]["floor"] > 0 and abs(value) >= 50 * ref[q["id"]]["floor"] * 0.999   # significant: >= 5 % of scale
        moved += abs(value - T.extract(q, base)) >= 0.05 * max(abs(value), abs(T.extract(q, base)))
    assert moved == len(analysis)                                # the curve ball matters for what is asked
    for mode in T.MODES:
        assert T.make_task(case("change"), "predict", mode)[0]["quantities"] == public["quantities"]
    assert T.make_task(case("change"), "predict", "no-solver")[0]["id"] != public["id"]
    # a model whose design results are not verified: analysis quantities only
    public2, _ = task("no_design", "predict")
    assert 3 <= len(public2["quantities"]) <= 6 and "designRatio" not in {q["kind"] for q in public2["quantities"]}
    assert "design" not in public2["verification"]["scope"]


def test_select_quantities_is_seeded_and_one_per_entity():
    ref = case("change")["verification"]["reference"]
    a = T.select_quantities(ref, None, Draw(1))
    assert a == T.select_quantities(ref, None, Draw(1))
    entities = [(q["kind"], q.get("node") or q.get("member")) for q in a]
    assert len(set(entities)) == len(entities)
    assert {q["kind"] for q in a} <= set(T.QUANTITY_KINDS)


def test_extract_and_units():
    ref = case("change")["verification"]["reference"]
    cid = next(iter(ref["combinations"]))
    mid = next(iter(ref["combinations"][cid]["members"]))
    q = {"kind": "memberMaxMoment", "combination": cid, "member": mid, "component": "My"}
    assert T.extract(q, ref) == max(abs(x) for x in ref["combinations"][cid]["members"][mid]["stations"]["My"])
    with pytest.raises(KeyError):
        T.extract({"kind": "displacement", "combination": cid, "node": "nope", "component": "ux"}, ref)
    kn_m, kip_in = {"force": "kN", "length": "m"}, {"force": "kip", "length": "in"}
    assert T.convert_value(1.0, "length", kn_m, {"force": "kN", "length": "mm"}) == pytest.approx(1000.0)
    assert T.convert_value(1.0, "force", kip_in, kn_m) == pytest.approx(4.4482216152605)
    assert T.convert_value(1.0, "moment", kip_in, kn_m) == pytest.approx(4.4482216152605 * 0.0254)
    assert T.convert_value(0.37, "dimensionless", kip_in, kn_m) == 0.37


# ---------------------------------------------------------------------------------------- describe
@pytest.mark.parametrize("family,seed,level", [("continuous_beam", 1, 2), ("portal_frame", 1, 2),
                                               ("stair_frame", 1, 1), ("braced_frame", 1, 2)])
def test_description_states_every_value_of_the_model(family, seed, level):
    doc = generate(family, seed, level).document
    text = T.describe(doc)
    name = doc.pop("name")
    # (a load type such as "memberDistributed" is written in words: "member distributed")
    missing = [v for v in leaves(doc) if not isinstance(v, bool) and T._num(v) not in text
               and T._words(str(v)) not in text]
    assert not missing
    for section in ("nodes", "members", "sections", "materials", "loadCases", "combinations", "supports"):
        assert all(str(k) in text for k in doc[section])
    assert name not in text


def test_diagnose_task_gives_the_intended_design_in_words_not_the_file():
    public, answers = task("change", "diagnose")
    c = case("change")
    assert public["intendedDesign"] == T.describe(c["base"]["document"]) and public["intendedDesign"] in public["statement"]
    assert json.dumps(c["base"]["document"]) not in json.dumps(public)
    ref = answers["reference"]
    assert ref["category"] == c["record"]["category"] == "supports" and ref["direction"] == "changed"
    assert ref["mechanism"] is None
    assert ref["entities"] == c["record"]["entities"] and ref["entities"]["supports"]
    for word in list(T.CATEGORY_TEXT) + list(T.DIRECTIONS):
        assert word in public["statement"]
    _, m = task("mechanism", "diagnose")
    assert m["reference"]["mechanism"] == case("mechanism")["verification"]["reference"]["diagnosis"]


def test_change_direction():
    d = T.change_direction
    assert d([{"op": "add", "path": "/a", "after": 1}]) == "added"
    assert d([{"op": "remove", "path": "/a", "before": 1}, {"op": "remove", "path": "/b", "before": 2}]) == "removed"
    assert d([{"op": "replace", "path": "/a", "before": 2.0, "after": -2.0}]) == "reversed"
    assert d([{"op": "replace", "path": "/a", "before": 2.0, "after": 5}]) == "increased"
    assert d([{"op": "replace", "path": "/a", "before": -2.0, "after": 1}]) == "decreased"
    assert d([{"op": "replace", "path": "/a", "before": "B1", "after": "B2"}]) == "changed"
    assert d([{"op": "replace", "path": "/a", "before": True, "after": False}]) == "changed"
    assert d([{"op": "add", "path": "/a", "after": 1}, {"op": "replace", "path": "/b", "before": 1, "after": 2}]) == "changed"


# ------------------------------------------------------------------------------------------ repair
def test_repair_task_is_judged_on_the_verified_intended_design():
    public, answers = task("change", "repair")
    c = case("change")
    assert c["base"]["verification"]["status"] == "verified"
    ref = answers["reference"]
    assert ref["intendedModel"] == c["base"]["document"] and answers["baseVerification"]["status"] == "verified"
    # the design results of the intended design are verified here (tier F), so they are a criterion
    assert c["base"]["designVerification"]["status"] == "verified"
    assert ref["designCriterion"] is True and "every design check passes" in public["criteria"]["design"]
    assert answers["baseDesignVerification"]["status"] == "verified"
    base, given = c["base"]["verification"]["reference"], c["verification"]["reference"]
    dbase, dgiven = c["base"]["designVerification"]["designReference"], c["designVerification"]["designReference"]
    assert {q["kind"] for q in ref["quantities"]} - {"designRatio"}
    for q in ref["quantities"]:
        v = T.extract(q, base, dbase)
        assert v == ref["values"][q["id"]]["value"]
        # the model as given is beyond the zero-credit error on every quantity asked, a design ratio included
        assert abs(T.extract(q, given, dgiven) - v) > T.REPAIR_TOLERANCE["zero"] * abs(v)
    # where the design results of the intended design are NOT verified, nothing is scored on them
    public2, answers2 = task("no_design", "repair")
    assert answers2["reference"]["designCriterion"] is False and "not a criterion" in public2["criteria"]["design"]
    assert not [q for q in public2["quantities"] if q["kind"] == "designRatio"]
    assert json.dumps(ref["values"]) not in json.dumps(public)
    assert all(str(r["value"]) not in public["statement"] for r in ref["values"].values())


# ------------------------------------------------------------------------------------------ design
def test_design_task_is_not_served_without_verified_design_results(monkeypatch):
    c = case("no_design")
    assert c["verification"]["status"] == "verified"
    assert c["designVerification"]["status"] == "quarantined"
    assert c["designVerification"]["quarantine"]["category"] == "not-covered"
    with pytest.raises(T.TaskUnavailable) as e:
        T.make_task(c, "design", "tool-allowed")
    assert "tier F" in e.value.reason
    # a predict task on it asks for no design ratio
    assert not [q for q in task("no_design", "predict")[0]["quantities"] if q["kind"] == "designRatio"]
    # the registry is what decides: with the test device that counts everything as covered (see
    # bench_helpers.FullCoverage) the same cell has "verified" design results -- and another key
    import benchfea.verify.tier_f as tier_f
    monkeypatch.setattr(tier_f, "coverage_registry", full_coverage_registry)
    d = T.build_case(*CELLS["no_design"])
    assert d["designVerification"]["status"] == "verified"
    assert d["key"] != c["key"] and d["key"]["versions"]["designCoverage"] != c["key"]["versions"]["designCoverage"]
    assert T.task_id(d["key"], "predict", "tool-allowed") != T.task_id(c["key"], "predict", "tool-allowed")


def test_design_task_and_reference_search():
    """A design task on a model whose design results pass tier F with the real registry.  Checks the
    reference search, not any design value."""
    c = case("change")
    assert c["designVerification"]["status"] == "verified"
    public, answers = task("change", "design")
    cat, ref = public["catalogue"], answers["reference"]
    assert set(cat["groups"]) == {m["section"] for m in public["model"]["members"].values()}
    assert all(len(o) > 5 for o in cat["options"].values())
    assert "not a proven optimum" in ref["search"] and "not a proven optimum" in public["criteria"]["weight"]
    doc = T.design_document(public["model"], cat, ref["sections"])
    assert T.design_feasible(doc)[0] and T.model_weight(doc) == ref["weight"]
    given_ok = T.design_feasible(public["model"])[0]
    assert ref["givenWeight"]["feasible"] is given_ok
    assert ("every design check passes" if given_ok else "at least one design check fails") in public["statement"]
    # one size lighter in any single group is not feasible (the search stops only there), unless a
    # lighter section further down was infeasible too -- so check the first lighter one of each group
    for sid, members in cat["groups"].items():
        current = ref["sections"][members[0]]
        i = cat["options"][sid].index(current)
        for lighter in cat["options"][sid][:i]:
            trial = dict(ref["sections"], **{m: lighter for m in members})
            assert not T.design_feasible(T.design_document(public["model"], cat, trial))[0]
    # the search is deterministic
    assert T.reference_design(public["model"], cat)["sections"] == ref["sections"]
    with pytest.raises(ValueError):
        T.design_document(public["model"], cat, {"nope": "x"})
    with pytest.raises(ValueError):
        T.design_document(public["model"], cat, {next(iter(public["model"]["members"])): "I-not-in-the-catalogue"})
    assert answers["referenceDesignVerification"]["status"] == "verified"
    # a predict task on this case also asks for a design ratio
    p, pa = task("change", "predict")
    assert p["quantities"][-1]["kind"] == "designRatio" and 0 < pa["reference"]["values"][p["quantities"][-1]["id"]]["value"]
