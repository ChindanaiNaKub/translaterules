"""Cross-section approval tests for 117.3, 117.19 and corrected rest semantics.

Covers the sections-limits scope: 117.3 definitions, 117.19 extensions,
corrected 30-in-168 at-least-one rest check, and combined 117.13 + 117.23 +
117.25 pairings. Each test states its intent in its name and asserts solver
behavior, not source text.
"""
import json
import sys
sys.path.insert(0, "src")
import importlib.util


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


temp = _load("src/engine/temporal.py", "temp_cross")
solver = _load("src/solver/irops_solver.py", "solver_cross")


def _base_pairing(**over):
    pairing = {
        "id": "X-BASE",
        "duty_periods": [
            {
                "report_time": "0700",
                "segments": 2,
                "acclimated": True,
                "scheduled_fdp_minutes": 600,
            }
        ],
        "events": [
            {
                "start": "2026-01-05T07:00",
                "end": "2026-01-05T15:00",
                "flight_time_hours": 4,
                "fdp_hours": 8,
            }
        ],
        "rest_blocks": [
            {"start": "2026-01-03T00:00", "end": "2026-01-04T06:00"},
        ],
    }
    pairing.update(over)
    return pairing


def _packs():
    return solver.load_verified_packs()


def test_rest_30h_at_least_one_passes_with_short_plus_qualifying():
    # Intent: 117.25(b) needs at least one 30h block, not every block long.
    packs = _packs()
    pairing = _base_pairing(rest_blocks=[
        {"start": "2026-01-02T00:00", "end": "2026-01-02T10:00"},
        {"start": "2026-01-03T00:00", "end": "2026-01-04T06:00"},
    ])
    res = solver.evaluate_pairing(pairing, packs)
    t25 = next(t for t in res["trace"] if t["citation"] == "14 CFR \u00a7 117.25")
    assert t25["result"]["ok"] is True


def test_rest_30h_missing_fails_even_when_10h_passes():
    # Intent: a lone 10h block satisfies 117.25(e) but not 117.25(b).
    packs = _packs()
    pairing = _base_pairing(rest_blocks=[
        {"start": "2026-01-04T19:00", "end": "2026-01-05T05:00"},
    ])
    res = solver.evaluate_pairing(pairing, packs)
    assert res["legal"] is False
    t25 = next(t for t in res["trace"] if t["citation"] == "14 CFR \u00a7 117.25")
    assert t25["result"]["ok"] is False
    by_id = {c["id"]: c for c in t25["result"]["checks"]}
    assert by_id["rest_30h_168"]["ok"] is False
    assert by_id["rest_10h_sleep"]["ok"] is True


def test_rest_10h_immediate_uses_last_block_only():
    # Intent: 117.25(e) checks the last block before duty, while 117.25(b)
    # passes on any earlier 30h block.
    packs = _packs()
    pairing = _base_pairing(rest_blocks=[
        {"start": "2026-01-02T00:00", "end": "2026-01-03T06:00"},
        {"start": "2026-01-04T22:00", "end": "2026-01-05T03:00"},
    ])
    res = solver.evaluate_pairing(pairing, packs)
    t25 = next(t for t in res["trace"] if t["citation"] == "14 CFR \u00a7 117.25")
    by_id = {c["id"]: c for c in t25["result"]["checks"]}
    assert by_id["rest_30h_168"]["ok"] is True
    assert by_id["rest_10h_sleep"]["ok"] is False
    assert res["legal"] is False


def test_rest_anchor_window_contains_qualifying_block():
    # Intent: with an explicit duty-start anchor, a 30h block inside the
    # past 168h window passes and one outside it fails.
    inside = [{"start": "2026-01-08T00:00", "end": "2026-01-09T06:00"}]
    outside = [{"start": "2025-12-20T00:00", "end": "2025-12-21T06:00"}]
    anchor = "2026-01-10T07:00"
    assert temp.min_rest_gap(inside, 30, 168, anchor)["ok"] is True
    assert temp.min_rest_gap(outside, 30, 168, anchor)["ok"] is False


def test_cross_section_legal_baseline_passes_all_three():
    # Intent: Table B, cumulative and rest all pass together in one pairing.
    packs = _packs()
    res = solver.evaluate_pairing(_base_pairing(), packs)
    assert res["legal"] is True
    cites = [t["citation"] for t in res["trace"]]
    assert "14 CFR \u00a7 117.25" in cites
    assert "14 CFR \u00a7 117.23" in cites


def test_cross_section_table_b_fail_is_isolated():
    # Intent: an over-Table-B duty fails even when rest and cumulative pass.
    packs = _packs()
    pairing = _base_pairing()
    pairing["duty_periods"][0]["scheduled_fdp_minutes"] = 900
    res = solver.evaluate_pairing(pairing, packs)
    assert res["legal"] is False
    duty = next(t for t in res["trace"] if t["rule_id"] == "CFR_14_117_13")
    assert duty["result"]["allowed"] is False


def test_cross_section_cumulative_fdp_fail_is_isolated():
    # Intent: 60 FDP hours in 168h fails 117.23(c)(1) while Table B and rest pass.
    packs = _packs()
    events = []
    for day in range(1, 8):
        events.append({
            "start": f"2026-01-{day:02d}T06:00",
            "end": f"2026-01-{day:02d}T16:00",
            "flight_time_hours": 4,
            "fdp_hours": 10,
        })
    pairing = _base_pairing(events=events)
    pairing["duty_periods"][0]["report_time"] = "0600"
    pairing["duty_periods"][0]["segments"] = 3
    pairing["duty_periods"][0]["scheduled_fdp_minutes"] = 600
    res = solver.evaluate_pairing(pairing, packs)
    assert res["legal"] is False
    t23 = next(t for t in res["trace"] if t["citation"] == "14 CFR \u00a7 117.23")
    by_id = {c["id"]: c for c in t23["result"]["checks"]}
    assert by_id["fdp_168"]["ok"] is False
    assert by_id["ft_672"]["ok"] is True


def test_117_19_pre_takeoff_extension_within_limits_is_allowed():
    # Intent: 117.19(a)(1) excuses a Table B overage inside 2h when cumulative passes.
    packs = _packs()
    pairing = _base_pairing()
    pairing["duty_periods"][0]["scheduled_fdp_minutes"] = 900
    pairing["extension"] = {
        "phase": "pre_takeoff",
        "minutes": 60,
        "unforeseen": True,
        "times_used_since_rest": 1,
    }
    res = solver.evaluate_pairing(pairing, packs)
    ext = next(t for t in res["trace"] if t["rule_id"] == "CFR_14_117_19")
    assert ext["result"]["ok"] is True
    assert ext["citation"] == "14 CFR \u00a7 117.19(a)(1)"
    assert res["legal"] is True


def test_117_19_pre_takeoff_cannot_exceed_cumulative():
    # Intent: 117.19(a)(3) blocks a pre-takeoff extension that would exceed 117.23(c).
    packs = _packs()
    events = []
    for day in range(1, 8):
        events.append({
            "start": f"2026-01-{day:02d}T06:00",
            "end": f"2026-01-{day:02d}T16:00",
            "flight_time_hours": 4,
            "fdp_hours": 10,
        })
    pairing = _base_pairing(events=events)
    pairing["duty_periods"][0]["report_time"] = "0600"
    pairing["duty_periods"][0]["segments"] = 3
    pairing["duty_periods"][0]["scheduled_fdp_minutes"] = 780
    pairing["extension"] = {
        "phase": "pre_takeoff",
        "minutes": 60,
        "unforeseen": True,
        "times_used_since_rest": 1,
    }
    res = solver.evaluate_pairing(pairing, packs)
    ext = next(t for t in res["trace"] if t["rule_id"] == "CFR_14_117_19")
    assert ext["result"]["ok"] is False
    assert ext["citation"] == "14 CFR \u00a7 117.19(a)(3)"
    assert res["legal"] is False


def test_117_19_post_takeoff_may_exceed_cumulative_fdp():
    # Intent: 117.19(b)(3) lets a post-takeoff extension to land exceed 117.23(c) FDP.
    packs = _packs()
    events = []
    for day in range(1, 8):
        events.append({
            "start": f"2026-01-{day:02d}T06:00",
            "end": f"2026-01-{day:02d}T16:00",
            "flight_time_hours": 4,
            "fdp_hours": 10,
        })
    pairing = _base_pairing(events=events)
    pairing["duty_periods"][0]["report_time"] = "0600"
    pairing["duty_periods"][0]["segments"] = 3
    pairing["duty_periods"][0]["scheduled_fdp_minutes"] = 780
    pairing["extension"] = {
        "phase": "post_takeoff",
        "minutes": 60,
        "unforeseen": True,
        "times_used_since_rest": 1,
    }
    res = solver.evaluate_pairing(pairing, packs)
    ext = next(t for t in res["trace"] if t["rule_id"] == "CFR_14_117_19")
    assert ext["result"]["ok"] is True
    assert "117.19(b)(1)" in ext["citation"]
    assert res["legal"] is True


def test_117_19_second_over_30min_extension_before_rest_is_denied():
    # Intent: 117.19(a)(2) allows only one over-30-minute extension before 117.25(b) rest.
    packs = _packs()
    pairing = _base_pairing()
    pairing["duty_periods"][0]["scheduled_fdp_minutes"] = 900
    pairing["extension"] = {
        "phase": "pre_takeoff",
        "minutes": 45,
        "unforeseen": True,
        "times_used_since_rest": 2,
    }
    res = solver.evaluate_pairing(pairing, packs)
    ext = next(t for t in res["trace"] if t["rule_id"] == "CFR_14_117_19")
    assert ext["result"]["ok"] is False
    assert ext["citation"] == "14 CFR \u00a7 117.19(a)(2)"
    assert res["legal"] is False


def test_117_3_acclimation_definitions_hold():
    # Intent: 117.3 acclimation is 36h rest or 72h in theater.
    assert solver.derive_acclimated({"rest_blocks": [
        {"start": "2026-01-01T00:00", "end": "2026-01-02T12:00"},
    ], "events": []}) is True
    assert solver.derive_acclimated({"rest_blocks": [
        {"start": "2026-01-01T00:00", "end": "2026-01-01T10:00"},
    ], "events": []}) is False


def test_117_3_and_117_19_packs_pass_gates():
    # Intent: the approved 117.3 and 117.19 packs meet schema and content gates.
    import jsonschema

    for section, compiled_path, bundle_path in [
        ("117.3", "data/compiled_117_3.json", "data/bundle_117_3.json"),
        ("117.19", "data/compiled_117_19.json", "data/bundle_117_19.json"),
    ]:
        compiled = json.load(open(compiled_path))
        bundle = json.load(open(bundle_path))
        jsonschema.validate(compiled, json.load(open("schema/rule.schema.json")))
        vc = _load("src/checks/verbatim_check.py", f"vc_{section}")
        cc = _load("src/checks/crossref_check.py", f"cc_{section}")
        cov = _load("src/checks/clause_coverage_check.py", f"cov_{section}")
        assert vc.check(compiled, bundle) == []
        assert cc.check(compiled, bundle) == []
        assert cov.check(compiled, bundle) == []
