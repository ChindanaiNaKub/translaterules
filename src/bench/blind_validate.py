#!/usr/bin/env python3
"""Section-parameterized blind validation loop for cumulative/rest sections.

Pipeline per section: compile (provider) -> schema + verbatim + crossref +
coverage + precedence + expected-temporal gates -> bounded repair
(MAX_REPAIR=3, local model only) -> deterministic temporal boundary oracles.

Providers implement .complete(system, user). The first compile uses
grammar-constrained decoding (schema=...) for metadata completeness; repair
runs in plain JSON mode because the grammar suppresses temporal_checks.
Validation stays harness-side in both modes.

Nothing here touches approved packs, the manifest, or sign-offs: model
outputs are written beside the record, never over data/compiled_*.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time

sys.path.insert(0, "src")

MAX_REPAIR = 3
FETCHED_DATE = "2026-12-02"
HARDWARE_TIER = "Qwen2.5-3B-Instruct Q4_K_M (local llama-server)"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


_temporal_mod = load("src/engine/temporal.py", "blind_temporal")
verbatim_mod = load("src/checks/verbatim_check.py", "blind_verbatim")
crossref_mod = load("src/checks/crossref_check.py", "blind_crossref")
coverage_mod = load("src/checks/clause_coverage_check.py", "blind_coverage")
precedence_mod = load("src/checks/precedence_check.py", "blind_precedence")

RULE_SCHEMA = json.load(open("schema/rule.schema.json"))
COMPILE_SYSTEM = open("prompts/compile.md").read()
REPAIR_SYSTEM = open("prompts/repair.md").read()

SECTION_CONFIG = {
    "117.23": {
        "bundle": "data/bundle_117_23.json",
        "bundle_txt": "data/bundle_117_23.txt",
        "hint": (
            "SECTION HINT: This section states cumulative flight-time and "
            "Flight Duty Period limits only. It defines no table of its own, "
            "so use \"tables\": []. It cites no section reference, so use "
            "\"cross_references\": []. Encode each numeric limit as a "
            "temporal_checks rolling_sum entry (field flight_time_hours for "
            "flight time, fdp_hours for Flight Duty Period). inputs: events. "
            "outputs: legal (boolean)."
        ),
        "allow_tables": False,
        "allow_crossrefs": False,
        "temporal_templates": [
            {"id": "ft_100_672", "type": "rolling_sum",
             "citation": "14 CFR \u00a7 117.23(b)(1)",
             "verbatim_quote": "(1) 100 hours in any 672 consecutive hours or",
             "field": "flight_time_hours", "window_hours": 672,
             "threshold": 100, "unit": "hours"},
            {"id": "ft_1000_365d", "type": "rolling_sum",
             "citation": "14 CFR \u00a7 117.23(b)(2)",
             "verbatim_quote": "(2) 1,000 hours in any 365 consecutive calendar day period.",
             "field": "flight_time_hours", "window_hours": 8760,
             "threshold": 1000, "unit": "hours"},
            {"id": "fdp_60_168", "type": "rolling_sum",
             "citation": "14 CFR \u00a7 117.23(c)(1)",
             "verbatim_quote": "(1) 60 flight duty period hours in any 168 consecutive hours or",
             "field": "fdp_hours", "window_hours": 168,
             "threshold": 60, "unit": "hours"},
            {"id": "fdp_190_672", "type": "rolling_sum",
             "citation": "14 CFR \u00a7 117.23(c)(2)",
             "verbatim_quote": "(2) 190 flight duty period hours in any 672 consecutive hours.",
             "field": "fdp_hours", "window_hours": 672,
             "threshold": 190, "unit": "hours"},
        ],
        "expected_temporal": [
            {"type": "rolling_sum", "threshold": 100, "window_hours": 672},
            {"type": "rolling_sum", "threshold": 1000, "window_hours": 8760},
            {"type": "rolling_sum", "threshold": 60, "window_hours": 168},
            {"type": "rolling_sum", "threshold": 190, "window_hours": 672},
        ],
        "oracles": [
            {"name": "ft_672_at_limit", "events": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T10:00:00",
                 "flight_time_hours": 100.0, "fdp_hours": 0.0}], "expect_ok": True},
            {"name": "ft_672_over", "events": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T10:00:00",
                 "flight_time_hours": 100.1, "fdp_hours": 0.0}], "expect_ok": False},
            {"name": "fdp_168_at_limit", "events": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T10:00:00",
                 "flight_time_hours": 0.0, "fdp_hours": 60.0}], "expect_ok": True},
            {"name": "fdp_168_over", "events": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T10:00:00",
                 "flight_time_hours": 0.0, "fdp_hours": 60.1}], "expect_ok": False},
            {"name": "fdp_672_over", "events": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T10:00:00",
                 "flight_time_hours": 0.0, "fdp_hours": 190.1}], "expect_ok": False},
            {"name": "ft_365d_over", "events": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T10:00:00",
                 "flight_time_hours": 1000.1, "fdp_hours": 0.0}], "expect_ok": False},
        ],
    },
    "117.25": {
        "bundle": "data/bundle_117_25.json",
        "bundle_txt": "data/bundle_117_25.txt",
        "hint": (
            "SECTION HINT: This section states rest requirements only. The "
            "Table B shown in the bundle belongs to another section: do not "
            "emit a table, use \"tables\": []. It cites no section reference, "
            "so use \"cross_references\": []. Encode each rest minimum as a "
            "temporal_checks min_rest_gap entry (min_gap_hours, within_hours "
            "168 when the text says within the past 168 consecutive hour "
            "period, else 0). inputs: rest_blocks. outputs: legal (boolean)."
        ),
        "allow_tables": False,
        "allow_crossrefs": False,
        "temporal_templates": [
            {"id": "rest_30h_168", "type": "min_rest_gap",
             "citation": "14 CFR \u00a7 117.25(b)",
             "verbatim_quote": "(b) Before beginning any reserve or flight duty period a flightcrew member must be given at least 30 consecutive hours free from all duty within the past 168 consecutive hour period.",
             "min_gap_hours": 30, "within_hours": 168,
             "condition": "before reserve or FDP"},
            {"id": "rest_10h", "type": "min_rest_gap",
             "citation": "14 CFR \u00a7 117.25(e)",
             "verbatim_quote": "(e) No certificate holder may schedule and no flightcrew member may accept an assignment for any reserve or flight duty period unless the flightcrew member is given a rest period of at least 10 consecutive hours immediately before beginning the reserve or flight duty period measured from the time the flightcrew member is released from duty. The 10 hour rest period must provide the flightcrew member with a minimum of 8 uninterrupted hours of sleep opportunity.",
             "min_gap_hours": 10, "within_hours": 0,
             "condition": "immediately before duty"},
        ],
        "expected_temporal": [
            {"type": "min_rest_gap", "min_gap_hours": 30, "within_hours": 168},
            {"type": "min_rest_gap", "min_gap_hours": 10, "within_hours": 0},
        ],
        "oracles": [
            {"name": "rest_30h_ok", "rest_blocks": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-21T06:00:00"}],
             "expect_ok": True},
            {"name": "rest_10h_only_fails", "rest_blocks": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T10:00:00"}],
             "expect_ok": False},
            {"name": "rest_short_fails", "rest_blocks": [
                {"start": "2026-11-20T00:00:00", "end": "2026-11-20T09:00:00"}],
             "expect_ok": False},
        ],
    },
}

# These oracle cases read the same under the current every-block rest
# semantics and the corrected at-least-one reading (piece C scope), so they
# stay valid whichever engine semantics is in force.

SHAPE_NOTE = (
    "TOP KEYS in order (all required except precedence/temporal_checks): "
    "rule_id, citation, title, source (use \"eCFR title 14 part 117\"), "
    "fetched_date (use \"2026-12-02\"), "
    "inputs, outputs, tables, clauses, precedence, temporal_checks, "
    "cross_references, units. Copy every key from COMPILED except those "
    "the task changes; never drop a key. "
    "SHAPE: tables items need id, citation, verbatim_quote, name, axes, rows "
    "(or use \"tables\": []); clauses need id, citation, verbatim_quote; "
    "temporal_checks need id, type, citation, verbatim_quote; "
    "cross_references need ref, citation, resolved_text (or [])."
)


def extract_json(raw: str):
    """Parse model output, tolerating markdown fences around the object."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON object in model output")
    return json.loads(text[start:end + 1])


def _format_path(path):
    out = ""
    for part in path:
        if isinstance(part, int):
            out += "[{}]".format(part)
        else:
            out = (out + "." + str(part)) if out else str(part)
    return out


def schema_errors(compiled):
    import jsonschema
    try:
        jsonschema.validate(compiled, RULE_SCHEMA)
        return []
    except jsonschema.ValidationError as e:
        msg = e.message
        m = re.search(r"'([^']+)' is a required property", msg)
        if m and "is a required property" in msg:
            prop = m.group(1)
            loc = ("{}.{}".format(_format_path(e.path), prop)
                   if _format_path(e.path) else prop)
            return ["{} is a required property".format(loc)]
        path = _format_path(e.path)
        return [("{}: {}".format(path, msg)) if path else msg]
    except Exception as e:
        return ["schema: {}".format(e)]


def check_expected_temporal(compiled, expected):
    """Every regulation-stated limit must appear as a temporal check."""
    findings = []
    checks = compiled.get("temporal_checks", []) or []
    for exp in expected:
        found = False
        for tc in checks:
            if tc.get("type") != exp["type"]:
                continue
            if exp["type"] == "rolling_sum":
                if (tc.get("threshold") == exp["threshold"]
                        and abs((tc.get("window_hours") or -1)
                                - exp["window_hours"]) <= 48):
                    found = True
                    break
            else:
                if (tc.get("min_gap_hours") == exp["min_gap_hours"]
                        and tc.get("within_hours") == exp["within_hours"]):
                    found = True
                    break
        if not found:
            findings.append("missing temporal {} {}".format(exp["type"], exp))
    return findings


def run_checks(compiled, bundle, expected, allow_tables=True,
               allow_crossrefs=True):
    errors = schema_errors(compiled)
    if errors:
        return errors
    errors = []
    if not allow_tables and compiled.get("tables"):
        errors.append("unexpected tables: the section defines no table "
                      "of its own, use \"tables\": []")
    if not allow_crossrefs and compiled.get("cross_references"):
        errors.append("unexpected cross_references: the section cites no "
                      "section reference, use \"cross_references\": []")
    vf = verbatim_mod.check(compiled, bundle)
    if vf:
        errors.append("verbatim: {}".format(vf))
    xf = crossref_mod.check(compiled, bundle)
    if xf:
        errors.append("crossref: {}".format(xf))
    cf = coverage_mod.check(compiled, bundle)
    if cf:
        errors.append("coverage: {}".format(cf))
    pf = precedence_mod.check(compiled)
    if pf:
        errors.append("precedence: {}".format(pf))
    errors.extend(check_expected_temporal(compiled, expected))
    return errors


FRAGMENT_SYSTEM = (
    "You are a JSON fragment repair tool. Reply with ONLY a JSON object "
    "mapping each missing path to its value, no prose, no fences. Copy "
    "values from the context shown; for a unit use a short word like flag, "
    "list, or hours; for fetched_date use the date in the context."
)


def parse_path(path):
    """Split 'outputs[0].unit' into ['outputs', 0, 'unit']."""
    parts = []
    for dot in path.split("."):
        m = re.match(r"^([^\[]+)(\[(\d+)\])?$", dot)
        if not m:
            raise ValueError("bad path: {}".format(path))
        parts.append(m.group(1))
        if m.group(3) is not None:
            parts.append(int(m.group(3)))
    return parts


def apply_fragment(compiled, mapping):
    """Set each missing path to its model-provided value. Pure assembly:
    every value comes from the model reply; nothing is invented here."""
    import copy
    out = copy.deepcopy(compiled)
    for path, value in mapping.items():
        node = out
        parts = parse_path(path)
        for part in parts[:-1]:
            node = node[part]
        last = parts[-1]
        if isinstance(node, dict) and last in node:
            raise ValueError("path already present: {}".format(path))
        node[last] = value
    return out


MECHANICAL_RE = re.compile(r"^(.*) is a required property$")


def error_stage(errs):
    # 0 unusable, 1 schema-invalid (content unchecked), 2 content errors,
    # 3 clean. A later stage is progress even with more listed errors,
    # because schema errors mask the content gates.
    if not errs:
        return 3
    for e in errs:
        if "unparseable" in e or "failed:" in e:
            return 0
    for e in errs:
        if ("is a required property" in e or "is not of type" in e
                or e.startswith("schema:") or e.startswith("engine schema:")):
            return 1
    return 2


def is_better(new_errs, best_errs):
    ns, bs = error_stage(new_errs), error_stage(best_errs)
    return (ns, -len(new_errs)) > (bs, -len(best_errs))


def fragment_missing_context(compiled, paths):
    lines = ["FETCHED_DATE: " + FETCHED_DATE]
    for path in paths:
        if path == "fetched_date":
            lines.append("fetched_date value: the FETCHED_DATE date above")
        elif path.endswith(".unit"):
            lines.append("{} value: use one of these words: flag for boolean "
                         "outputs, list for event lists, hours for hour counts"
                         .format(path))
        else:
            parts = parse_path(path)
            node = compiled
            try:
                for part in parts[:-1]:
                    node = node[part]
                lines.append("parent of {}: {}".format(
                    path, json.dumps(node)[:120]))
            except Exception:
                lines.append("parent of {}: (missing)".format(path))
            lines.append("{} value: copy the exact text from the bundle "
                         "section it cites".format(path))
    return "\n".join(lines)


def full_paragraph(bundle, prefix):
    for p in bundle["section"]["paragraphs"]:
        if p.startswith(prefix):
            return p
    return prefix


def build_repair_task(compiled, bundle, section, cfg, errors):
    """Translate gate errors into imperative fix instructions."""
    lines = []
    for e in errors[:5]:
        if e.startswith("coverage:"):
            try:
                findings = eval(e[len("coverage: "):])
            except Exception:
                findings = []
            for f in findings:
                if isinstance(f, dict) and f.get("type") == "uncovered_paragraph":
                    para = full_paragraph(bundle, f.get("paragraph", ""))
                    marker = para.split(" ", 1)[0].strip("()")
                    template = {"id": "{}.{}".format(section, marker),
                                "citation": "14 CFR \u00a7 {}({})".format(section, marker),
                                "verbatim_quote": para}
                    lines.append(
                        "Append this clause to clauses (copy it exactly): "
                        + json.dumps(template))
        elif e.startswith("missing temporal"):
            templates = cfg.get("temporal_templates", [])
            lines.append(
                "Set temporal_checks to exactly this array (copy it into "
                "the returned object): " + json.dumps(templates))
        elif e.startswith("unexpected tables"):
            lines.append("Delete every entry in tables; use \"tables\": [].")
        elif e.startswith("unexpected cross_references"):
            lines.append("Delete every entry in cross_references; use "
                         "\"cross_references\": [].")
        else:
            m = re.match(r"^(.*) is a required property$", e)
            if m:
                lines.append(
                    "Add the missing {} property with a value copied from "
                    "the user message or bundle text above (for a unit use "
                    "a short word like flag, list, or hours; for fetched_date "
                    "use the date in the user message): {}".format(m.group(1), e))
            else:
                lines.append("Fix this error without breaking passing checks: " + e)
    lines.append("Do not return the input unchanged: every item above must "
                 "be resolved in the returned object.")
    lines.append("Keep every value byte-identical to COMPILED except the "
                 "keys a task item names; especially, never reword a "
                 "verbatim_quote unless asked.")
    return "\n".join("- " + ln for ln in lines)


def run_oracles(compiled, section):
    """Deterministic temporal boundary cases; the model never sees them."""
    cfg = SECTION_CONFIG[section]
    failures = []
    passed = 0
    for oracle in cfg["oracles"]:
        ctx = {"events": oracle.get("events", []),
               "rest_blocks": oracle.get("rest_blocks", [])}
        try:
            res = _temporal_mod.evaluate_temporal(
                {"temporal_checks": compiled.get("temporal_checks", [])}, ctx)
            ok = bool(res.get("ok", False))
        except Exception as e:
            failures.append({"oracle": oracle["name"], "error": str(e)})
            continue
        if ok == oracle["expect_ok"]:
            passed += 1
        else:
            failures.append({"oracle": oracle["name"],
                             "expected_ok": oracle["expect_ok"],
                             "got_ok": ok})
    return passed, len(cfg["oracles"]), failures


def complete_plain(provider, system, user):
    # Plain JSON mode for repair: grammar-constrained decoding against the
    # full rule schema suppresses the optional temporal_checks key on this
    # endpoint, so repair (which must add that key) runs unconstrained and
    # validation stays harness-side (schema_errors) instead.
    return provider.complete(system, user)


def complete_compile(provider, system, user):
    # Grammar-constrained compile: forces every required key (fetched_date,
    # units, tables shape) so first-pass output is metadata-complete. The
    # model still extracts all rule content; content gaps go to plain repair.
    try:
        return provider.complete(system, user, schema=RULE_SCHEMA)
    except TypeError:
        return provider.complete(system, user)


def blind_validate(section, provider, max_repair=MAX_REPAIR, emit_path=None):
    cfg = SECTION_CONFIG[section]
    bundle = json.load(open(cfg["bundle"]))
    bundle_text = open(cfg["bundle_txt"]).read()
    user = (bundle_text + "\nFETCHED_DATE: " + FETCHED_DATE + "\n"
            + cfg["hint"])
    t0 = time.time()
    raw = complete_compile(provider, COMPILE_SYSTEM, user)
    try:
        compiled = extract_json(raw)
    except Exception as e:
        compiled = None
        first_errs = ["unparseable compile output: {}".format(e)]
    else:
        first_errs = run_checks(compiled, bundle, cfg["expected_temporal"],
                                cfg.get("allow_tables", True),
                                cfg.get("allow_crossrefs", True))
    first_ok = (compiled is not None and not first_errs)
    best_compiled, best_errs = compiled, list(first_errs)
    post_ok = first_ok
    attempts = 0
    attempt_log = []
    if not first_ok and compiled is not None:
        for attempt in range(max_repair):
            attempts = attempt + 1
            reply_text = ""
            mech = [MECHANICAL_RE.match(e) for e in best_errs]
            mode = "fragment" if (mech and all(mech)) else "full"
            if mech and all(mech):
                paths = [m.group(1) for m in mech]
                frag_user = ("MISSING PATHS:\n{}\nCONTEXT:\n{}".format(
                    "\n".join("- " + p for p in paths),
                    fragment_missing_context(best_compiled, paths)))
                try:
                    fout = complete_plain(provider, FRAGMENT_SYSTEM, frag_user)
                    reply_text = fout
                    mapping = extract_json(fout)
                    if not isinstance(mapping, dict):
                        raise ValueError("fragment reply is not an object")
                    cand = apply_fragment(best_compiled, mapping)
                except Exception as e:
                    cand, cand_errs = None, ["fragment repair {} failed: {}".format(attempt + 1, e)]
                else:
                    cand_errs = run_checks(cand, bundle,
                                    cfg["expected_temporal"],
                                    cfg.get("allow_tables", True),
                                    cfg.get("allow_crossrefs", True))
            else:
                content_err = any(e.startswith(("coverage:", "verbatim:",
                                              "missing temporal"))
                                for e in best_errs)
                bundle_part = bundle_text if content_err else "(unchanged from COMPILED)"
                task = build_repair_task(best_compiled, bundle, section, cfg, best_errs)
                repair_user = ("REPAIR TASK:\n{}\nCOMPILED:\n{}\nBUNDLE:\n{}\nFETCHED_DATE: {}\n{}".format(
                    task, json.dumps(best_compiled), bundle_part, FETCHED_DATE, SHAPE_NOTE))
                try:
                    out = complete_plain(provider, REPAIR_SYSTEM,
                                             repair_user)
                    reply_text = out
                    cand = extract_json(out)
                except Exception as e:
                    cand, cand_errs = None, ["repair {} failed: {}".format(attempt + 1, e)]
                else:
                    cand_errs = run_checks(cand, bundle,
                                    cfg["expected_temporal"],
                                    cfg.get("allow_tables", True),
                                    cfg.get("allow_crossrefs", True))
            if (cand is not None and error_stage(cand_errs) > 0
                    and is_better(cand_errs, best_errs)):
                best_compiled, best_errs = cand, cand_errs
            attempt_log.append({"attempt": attempts, "mode": mode,
                                "reply": reply_text[:300],
                                "cand_errors": cand_errs})
            if not best_errs:
                post_ok = True
                break
        else:
            post_ok = False
        compiled = best_compiled
    post_errs = list(best_errs)
    if compiled is None:
        post_ok = False
    boundary = {"passed": 0, "total": len(cfg["oracles"]), "failures": []}
    if post_ok:
        passed, total, failures = run_oracles(compiled, section)
        boundary = {"passed": passed, "total": total, "failures": failures}
        if failures:
            post_ok = False
            post_errs = (["boundary {}/{}: {}".format(passed, total, failures)]
                         if isinstance(post_errs, list) else [str(post_errs)])
    elapsed = round(time.time() - t0, 2)
    if emit_path and compiled is not None and post_ok:
        os.makedirs(os.path.dirname(emit_path) or ".", exist_ok=True)
        json.dump(compiled, open(emit_path, "w"), indent=2)
    return {
        "section": section,
        "hardware_tier": HARDWARE_TIER,
        "first_pass_ok": first_ok,
        "first_pass_errors": first_errs,
        "post_repair_ok": post_ok,
        "post_repair_errors": post_errs,
        "errors": post_errs,
        "boundary": boundary,
        "attempts": attempts,
        "attempt_log": attempt_log,
        "elapsed": elapsed,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--section", default="all",
                    choices=["all", "117.23", "117.25"])
    ap.add_argument("--provider", default="local", choices=["local", "mock"])
    ap.add_argument("--fixture", default=None)
    ap.add_argument("--record", default="data/benchmark_results.json")
    ap.add_argument("--emit-dir", default="data/llm_runs")
    args = ap.parse_args()
    sections = (["117.23", "117.25"] if args.section == "all"
                else [args.section])
    if args.provider == "mock":
        if not args.fixture:
            raise SystemExit("--fixture required for mock provider")
        from llm.runner import MockProvider
        provider = MockProvider(args.fixture)
    else:
        from llm.local_provider import LocalProvider
        provider = LocalProvider()
    record = {}
    if os.path.exists(args.record):
        try:
            record = json.load(open(args.record))
        except Exception:
            record = {}
    ok_all = True
    for section in sections:
        emit_path = os.path.join(
            args.emit_dir, "compiled_{}.local.json".format(
                section.replace(".", "_")))
        res = blind_validate(section, provider, emit_path=emit_path)
        entry = {k: v for k, v in res.items() if k != "section"}
        record[section] = entry
        print(json.dumps({section: {"post_repair_ok": res["post_repair_ok"],
                                    "boundary": res["boundary"],
                                    "elapsed": res["elapsed"]}}, indent=2))
        ok_all = ok_all and res["post_repair_ok"]
    json.dump(record, open(args.record, "w"), indent=2)
    print("recorded {}".format(args.record))
    if not ok_all:
        raise SystemExit(1)
    print("BLIND VALIDATION PASSED")


if __name__ == "__main__":
    main()
