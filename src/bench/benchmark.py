#!/usr/bin/env python3
"""Benchmark local_provider cold runs; record first-pass failure rates."""
import json, sys, os, time
sys.path.insert(0, "src")
import importlib.util
def load(p,n):
    spec=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

runner_mod = load("src/llm/runner.py","runner")
local_mod = load("src/llm/local_provider.py","local")
from llm.runner import MockProvider
checks = {
  "verbatim": load("src/checks/verbatim_check.py","v"),
  "crossref": load("src/checks/crossref_check.py","x"),
  "coverage": load("src/checks/clause_coverage_check.py","c"),
}

BUNDLES = ["117.23", "117.25"]
schema = json.load(open("schema/rule.schema.json"))
results = {}
try:
    prov = local_mod.LocalProvider()
    for s in BUNDLES:
        txtname = "data/bundle_{}.txt".format(s.replace(".","_"))
        text = open(txtname).read()
        system = open("prompts/compile.md").read()
        t0 = time.time()
        try:
            try:
                raw = prov.complete(system, text, schema=schema)
            except TypeError:
                raw = prov.complete(system, text)
            elapsed = time.time() - t0
            compiled = json.loads(raw)
            bundle = json.load(open("data/bundle_{}.json".format(s.replace(".","_"))))
            errs = []
            if checks["verbatim"].check(compiled, bundle): errs.append("verbatim")
            if checks["crossref"].check(compiled, bundle): errs.append("crossref")
            if checks["coverage"].check(compiled, bundle): errs.append("coverage")
            results[s] = {"first_pass_ok": len(errs) == 0, "errors": errs, "elapsed": round(elapsed,2)}
        except Exception as e:
            results[s] = {"first_pass_ok": False, "errors": [str(e)], "elapsed": round(time.time()-t0,2)}
except Exception as e:
    results["error"] = str(e)
    print("No local model available:", e)

json.dump(results, open("data/benchmark_results.json","w"), indent=2)
print(json.dumps(results, indent=2))
