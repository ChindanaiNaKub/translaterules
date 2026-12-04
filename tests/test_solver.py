import json, sys
sys.path.insert(0, "src")
import importlib.util
spec = importlib.util.spec_from_file_location("solver", "src/solver/irops_solver.py")
solver = importlib.util.module_from_spec(spec); spec.loader.exec_module(solver)

def test_manifest_lock():
    assert solver.verify_manifest() is True

def test_derived_acclimation():
    pairing = json.load(open("data/replay_pairings.json"))
    p3 = next(p for p in pairing if p["id"] == "P3")
    assert solver.derive_acclimated(p3) is False

def test_trace_citations():
    pairing = json.load(open("data/replay_pairings.json"))
    packs = solver.load_verified_packs()
    p3 = next(p for p in pairing if p["id"] == "P3")
    res = solver.evaluate_pairing(p3, packs)
    cites = [t["citation"] for t in res["trace"]]
    assert "14 CFR § 117.3" in cites
    assert "14 CFR § 117.25(d)" in cites

def test_deadhead_trace():
    pairing = json.load(open("data/replay_pairings.json"))
    packs = solver.load_verified_packs()
    p4 = next(p for p in pairing if p["id"] == "P4")
    res = solver.evaluate_pairing(p4, packs)
    cites = [t["citation"] for t in res["trace"]]
    assert "14 CFR § 117.25(g)" in cites

def test_interrupted_rest_fails():
    pairing = json.load(open("data/replay_pairings.json"))
    packs = solver.load_verified_packs()
    p5 = next(p for p in pairing if p["id"] == "P5")
    res = solver.evaluate_pairing(p5, packs)
    assert res["legal"] is False
