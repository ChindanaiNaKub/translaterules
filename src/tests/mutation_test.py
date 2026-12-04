#!/usr/bin/env python3
"""Mutation testing: corrupt compiled JSON and ensure gates catch it."""
import json, copy, sys, importlib.util
sys.path.insert(0, "src")

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

ev = load("src/engine/evaluator.py", "ev")
cmod = load("src/compiler/compile_to_engine.py", "cmod")
vc = load("src/checks/verbatim_check.py", "vc")
cc = load("src/checks/crossref_check.py", "cc")
cov = load("src/checks/clause_coverage_check.py", "cov")
from checks.logic_checks import check_limits
import jsonschema

compiled = json.load(open("data/compiled_117_13.json"))
bundle = json.load(open("data/bundle_117_13.json"))

def run_case(name, mut_fn):
    c = copy.deepcopy(compiled)
    mut_fn(c)
    # schema
    try:
        jsonschema.validate(c, json.load(open("schema/rule.schema.json")))
    except Exception:
        print(f"{name}: caught by schema"); return True
    # verbatim
    if vc.check(c, bundle):
        print(f"{name}: caught by verbatim_check"); return True
    # crossref
    if cc.check(c, bundle):
        print(f"{name}: caught by crossref_check"); return True
    if cov.check(c, bundle):
        print(f"{name}: caught by clause_coverage"); return True
    pack = cmod.compile_rule(c)
    try:
        jsonschema.validate(pack, json.load(open("schema/engine.schema.json")))
    except Exception:
        print(f"{name}: caught by engine schema"); return True
    if check_limits(pack):
        print(f"{name}: caught by logic_checks"); return True
    fixture = json.load(open("data/fixtures/llm_outputs.json"))
    tests = fixture["blind"]["boundary_tests"]
    for t in tests:
        r = ev.evaluate(pack, t["report_time"], t["segments"], t["acclimated"],
                        t.get("scheduled_fdp_minutes"), t.get("last_acclimated_time"))
        if r["max_fdp_minutes"] != t["expected_max_fdp_minutes"] or r["allowed"] != t["expected_allowed"]:
            print(f"{name}: caught by boundary tests"); return True
    print(f"{name}: NOT CAUGHT (silent corruption!)")
    return False

mutations = {
  "shift_table_b_15min": lambda c: [r["values"].__setitem__(k, v+15) for r in c["tables"][0]["rows"] for k, v in list(r["values"].items())],
  "strip_117_15_clause": lambda c: c["cross_references"].pop() if c["cross_references"] else None,
  "paraphrase_quote": lambda c: c["clauses"][0].__setitem__("verbatim_quote", c["clauses"][0]["verbatim_quote"].replace("exceed", "surpass")),
  "swap_segment_columns": lambda c: [r["values"].__setitem__("1", r["values"]["7 +"]) for r in c["tables"][0]["rows"]],
  "drop_clause": lambda c: c["clauses"].pop(0),
}

caught = 0; total = len(mutations)
for name, fn in mutations.items():
    if run_case(name, fn):
        caught += 1
print(f"\ncaught {caught}/{total}")
assert caught == total, "some mutations not caught"
