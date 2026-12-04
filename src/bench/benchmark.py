#!/usr/bin/env python3
"""Benchmark local_provider cold runs; record first-pass and post-repair pass rates."""
import json, sys, os, time, importlib.util
sys.path.insert(0, "src")

def load(p, n):
    spec = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

runner_mod = load("src/llm/runner.py", "runner")
local_mod = load("src/llm/local_provider.py", "local")
checks = {
    "verbatim": load("src/checks/verbatim_check.py", "v"),
    "crossref": load("src/checks/crossref_check.py", "x"),
    "coverage": load("src/checks/clause_coverage_check.py", "c"),
}
import jsonschema

BUNDLES = ["117.23", "117.25"]
schema = json.load(open("schema/rule.schema.json"))
MAX_REPAIR = 3

def run_checks(compiled, bundle):
    errors = []
    try:
        jsonschema.validate(compiled, schema)
    except jsonschema.ValidationError as e:
        path = ""
        out = ""
        for part in e.path:
            if isinstance(part, int):
                out += "[{}]".format(part)
            else:
                out = (out + "." + str(part)) if out else str(part)
        path = out
        msg = e.message
        import re
        m = re.search(r"'([^']+)' is a required property", msg)
        if m and "is a required property" in msg:
            prop = m.group(1)
            loc = ("{}.{}".format(path, prop) if path else prop)
            errors.append("{} is a required property".format(loc))
        else:
            errors.append(("{}: {}".format(path, msg)) if path else msg)
        return errors
    except Exception as e:
        errors.append("schema: {}".format(e))
        return errors
    vf = checks["verbatim"].check(compiled, bundle)
    if vf: errors.append("verbatim: {}".format(vf))
    xf = checks["crossref"].check(compiled, bundle)
    if xf: errors.append("crossref: {}".format(xf))
    cf = checks["coverage"].check(compiled, bundle)
    if cf: errors.append("coverage: {}".format(cf))
    return errors

results = {}
try:
    prov = local_mod.LocalProvider()
    for s in BUNDLES:
        txtname = "data/bundle_{}.txt".format(s.replace(".", "_"))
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
            bundle = json.load(open("data/bundle_{}.json".format(s.replace(".", "_"))))
            errs = run_checks(compiled, bundle)
            first_ok = len(errs) == 0
            first_errs = list(errs)
            post_ok = first_ok
            post_errs = list(errs)
            if not first_ok:
                for attempt in range(MAX_REPAIR):
                    repair_sys = open("prompts/repair.md").read()
                    snippet = text[:500]
                    repair_user = "COMPILED:\n{}\nERROR:\n{}\nSNIPPET:\n{}".format(json.dumps(compiled), errs[0], snippet)
                    try:
                        out = prov.complete(repair_sys, repair_user)
                        compiled = json.loads(out)
                    except Exception as e:
                        post_errs = [str(e)]
                        post_ok = False
                        break
                    errs = run_checks(compiled, bundle)
                    post_errs = errs
                    if not errs:
                        post_ok = True
                        break
                else:
                    post_ok = False
            results[s] = {
                "hardware_tier": "Qwen2.5-3B-Instruct Q4_K_M (local llama-server)",
                "first_pass_ok": first_ok,
                "first_pass_errors": first_errs,
                "post_repair_ok": post_ok,
                "post_repair_errors": post_errs,
                "errors": post_errs,
                "elapsed": round(elapsed, 2),
            }
        except Exception as e:
            results[s] = {"first_pass_ok": False, "first_pass_errors": [str(e)],
                          "post_repair_ok": False, "post_repair_errors": [str(e)],
                          "errors": [str(e)], "elapsed": round(time.time() - t0, 2)}
except Exception as e:
    results["error"] = str(e)
    print("No local model available:", e)

json.dump(results, open("data/benchmark_results.json", "w"), indent=2)
print(json.dumps(results, indent=2))