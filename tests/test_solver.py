import json, sys, shutil, os
sys.path.insert(0, "src")
import importlib.util
spec = importlib.util.spec_from_file_location("solver", "src/solver/irops_solver.py")
solver = importlib.util.module_from_spec(spec); spec.loader.exec_module(solver)

BACKUP_DIR = "/tmp/opencode/tamper_backup"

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

def test_hhmm_overnight_block_duration():
    # HHMM-only times carry no date; 2300 -> 0100 is a 2h block, not -22h.
    assert solver.duration_hours({"start": "2300", "end": "0100"}) == 2.0

def test_post_takeoff_extension_needs_claimed_minutes():
    # A post-takeoff extension with 0 claimed minutes cannot excuse an overage.
    r = solver.evaluate_117_19_extension(
        600, 660, {"phase": "post_takeoff", "minutes": 0, "unforeseen": True})
    assert r["allowed"] is False

def _backup(path):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    dst = os.path.join(BACKUP_DIR, os.path.basename(path))
    shutil.copy2(path, dst)
    return dst

def _restore(path):
    src = os.path.join(BACKUP_DIR, os.path.basename(path))
    shutil.copy2(src, path)

def test_tampered_bundle_blocks_solver():
    target = "data/bundle_117_23.json"
    _backup(target)
    try:
        data = json.load(open(target))
        data["_tampered"] = True
        json.dump(data, open(target, "w"))
        try:
            solver.verify_manifest()
        except solver.ManifestLockError:
            pass
        else:
            raise AssertionError("tampered bundle did not raise ManifestLockError")
        try:
            solver.load_verified_packs()
            raise AssertionError("load_verified_packs did not raise on tampered bundle")
        except solver.ManifestLockError:
            pass
    finally:
        _restore(target)

def test_tampered_signoff_blocks_solver():
    target = "data/signoff_117_23.json"
    _backup(target)
    try:
        data = json.load(open(target))
        data["_tampered"] = True
        json.dump(data, open(target, "w"))
        try:
            solver.verify_manifest()
        except solver.ManifestLockError:
            pass
        else:
            raise AssertionError("tampered signoff did not raise ManifestLockError")
    finally:
        _restore(target)
