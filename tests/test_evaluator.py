import json, sys
sys.path.insert(0, "src")
import importlib.util
spec = importlib.util.spec_from_file_location("ev", "src/engine/evaluator.py")
ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)

def test_exact_limit():
    pack = json.load(open("data/engine_117_13.json"))
    r = ev.evaluate(pack, "0700", 1, True, 840)
    assert r["max_fdp_minutes"] == 840 and r["allowed"] is True

def test_over_limit():
    pack = json.load(open("data/engine_117_13.json"))
    r = ev.evaluate(pack, "0700", 1, True, 841)
    assert r["allowed"] is False
