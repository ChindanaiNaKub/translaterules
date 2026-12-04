#!/usr/bin/env python3
"""Blind test loop harness: compile -> engine -> checks -> boundary tests, with bounded repair."""
import json, sys, importlib.util, re
sys.path.insert(0, "src")
from llm.runner import MockProvider

def _format_path(path):
    out = ""
    for part in path:
        if isinstance(part, int):
            out += "[{}]".format(part)
        else:
            out = (out + "." + str(part)) if out else str(part)
    return out

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

compiler_mod = load("src/compiler/compile_to_engine.py", "compiler")
evaluator_mod = load("src/engine/evaluator.py", "evaluator")
logic_mod = load("src/checks/logic_checks.py", "logic")
verbatim_mod = load("src/checks/verbatim_check.py", "verbatim")
crossref_mod = load("src/checks/crossref_check.py", "crossref")
coverage_mod = load("src/checks/clause_coverage_check.py", "coverage")
precedence_mod = load("src/checks/precedence_check.py", "precedence")

BUNDLE = "data/bundle_117_13.json"
BUNDLE_TXT = "data/bundle_117_13.txt"


def run_checks(compiled):
    errors = []
    try:
        import jsonschema
        jsonschema.validate(compiled, json.load(open("schema/rule.schema.json")))
    except jsonschema.ValidationError as e:
        path = _format_path(e.path)
        msg = e.message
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
    pack = compiler_mod.compile_rule(compiled)
    try:
        import jsonschema
        jsonschema.validate(pack, json.load(open("schema/engine.schema.json")))
    except jsonschema.ValidationError as e:
        path = _format_path(e.path)
        msg = e.message
        m = re.search(r"'([^']+)' is a required property", msg)
        if m and "is a required property" in msg:
            prop = m.group(1)
            loc = ("{}.{}".format(path, prop) if path else prop)
            errors.append("{} is a required property".format(loc))
        else:
            errors.append(("{}: {}".format(path, msg)) if path else msg)
        return errors
    except Exception as e:
        errors.append("engine schema: {}".format(e))
        return errors
    lf = logic_mod.check_limits(pack)
    if lf: errors.append(f"logic: {lf}")
    vf = verbatim_mod.check(compiled, json.load(open(BUNDLE)))
    if vf: errors.append(f"verbatim: {vf}")
    xf = crossref_mod.check(compiled, json.load(open(BUNDLE)))
    if xf: errors.append(f"crossref: {xf}")
    cf = coverage_mod.check(compiled, json.load(open(BUNDLE)))
    if cf: errors.append(f"coverage: {cf}")
    pf = precedence_mod.check(compiled)
    if pf: errors.append(f"precedence: {pf}")
    return errors


def main():
    provider = MockProvider("data/fixtures/llm_outputs.json")
    system_compile = open("prompts/compile.md").read()
    bundle_text = open(BUNDLE_TXT).read()
    compiled_raw = provider.complete(system_compile, bundle_text)
    compiled = json.loads(compiled_raw)

    # bounded repair loop
    MAX_REPAIR = 3
    for attempt in range(MAX_REPAIR + 1):
        errors = run_checks(compiled)
        if not errors:
            print(f"checks passed (attempt {attempt})")
            break
        if attempt == MAX_REPAIR:
            print("REPAIR EXHAUSTED:", errors)
            raise SystemExit(1)
        print(f"repair attempt {attempt+1}: {errors[0][:120]}")
        repair_sys = open("prompts/repair.md").read()
        snippet = bundle_text[:500]
        repair_user = f"COMPILED:\n{json.dumps(compiled)}\nERROR:\n{errors[0]}\nSNIPPET:\n{snippet}"
        out = provider.complete(repair_sys, repair_user)
        compiled = json.loads(out)
    else:
        raise SystemExit("no pass")

    pack = compiler_mod.compile_rule(compiled)
    # boundary tests
    system_blind = open("prompts/blind_test.md").read()
    blind_raw = provider.complete(system_blind, bundle_text)
    blind = json.loads(blind_raw)
    tests = blind["boundary_tests"]
    assert len(tests) == 15, len(tests)
    passn = 0
    for t in tests:
        res = evaluator_mod.evaluate(pack, t["report_time"], t["segments"], t["acclimated"],
                                    t.get("scheduled_fdp_minutes"), t.get("last_acclimated_time"))
        ok = (res["max_fdp_minutes"] == t["expected_max_fdp_minutes"] and
              res["allowed"] == t["expected_allowed"])
        if not ok:
            print("FAIL", t["report_time"], t["segments"], t["acclimated"], "got", res["max_fdp_minutes"], res["allowed"],
                  "expected", t["expected_max_fdp_minutes"], t["expected_allowed"])
        else:
            passn += 1
    print(f"boundary tests: {passn}/{len(tests)}")
    assert passn == len(tests)
    rt = blind["reverse_translation"]
    assert "14 CFR" in rt or "117.13" in rt
    print("reverse translation citation OK")

    # emit sign-off bundle
    signoff = {
        "rule_id": compiled["rule_id"],
        "citation_root": compiled["citation"],
        "checks": "all passed",
        "boundary_tests_passed": f"{passn}/{len(tests)}",
        "reverse_translation": rt,
        "source_citations": [c["citation"] for c in compiled.get("clauses", [])],
    }
    json.dump(signoff, open("data/signoff_117_13.json", "w"), indent=2)
    # update manifest hash lock for the regenerated sign-off
    try:
        import hashlib, json as _j
        man = _j.load(open("data/manifest.json"))
        man.setdefault("sections", {}).setdefault("117.13", {})
        man["sections"]["117.13"]["signoff_hash"] = hashlib.sha256(_j.dumps(signoff, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        man["sections"]["117.13"]["approved"] = True
        _j.dump(man, open("data/manifest.json", "w"), indent=2)
    except Exception as e:
        print("manifest update skipped:", e)
    print("sign-off bundle written")
    print("BLIND LOOP PASSED")


if __name__ == "__main__":
    main()
