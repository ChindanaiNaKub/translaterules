import json

def make_23():
    bundle = json.load(open("data/bundle_117_23.json"))
    paras = bundle["section"]["paragraphs"]
    clauses = []
    mapping = [
      ("117.23.a","14 CFR § 117.23(a)", paras[0]),
      ("117.23.b","14 CFR § 117.23(b)", paras[1]),
      ("117.23.b.1","14 CFR § 117.23(b)(1)", paras[2]),
      ("117.23.b.2","14 CFR § 117.23(b)(2)", paras[3]),
      ("117.23.c","14 CFR § 117.23(c)", paras[4]),
      ("117.23.c.1","14 CFR § 117.23(c)(1)", paras[5]),
      ("117.23.c.2","14 CFR § 117.23(c)(2)", paras[6]),
    ]
    for cid, cit, q in mapping:
        clauses.append({"id": cid, "citation": cit, "verbatim_quote": q, "layer": "base"})
    tc = [
      {"id": "ft_672", "type": "rolling_sum", "citation": "14 CFR § 117.23(b)(1)", "verbatim_quote": paras[2], "field": "flight_time_hours", "window_hours": 672, "threshold": 100, "unit": "hours"},
      {"id": "ft_365d", "type": "rolling_sum", "citation": "14 CFR § 117.23(b)(2)", "verbatim_quote": paras[3], "field": "flight_time_hours", "window_hours": 8760, "threshold": 1000, "unit": "hours"},
      {"id": "fdp_168", "type": "rolling_sum", "citation": "14 CFR § 117.23(c)(1)", "verbatim_quote": paras[5], "field": "fdp_hours", "window_hours": 168, "threshold": 60, "unit": "hours"},
      {"id": "fdp_672", "type": "rolling_sum", "citation": "14 CFR § 117.23(c)(2)", "verbatim_quote": paras[6], "field": "fdp_hours", "window_hours": 672, "threshold": 190, "unit": "hours"},
    ]
    compiled = {
      "rule_id": "CFR_14_117_23",
      "citation": "14 CFR § 117.23",
      "title": "Cumulative limitations",
      "source": "eCFR title 14 part 117",
      "fetched_date": "2026-12-02",
      "units": {"time": "minutes", "clock": "UTC", "distance": "nautical_miles"},
      "inputs": [{"name": "events", "type": "string", "unit": "list", "required": True, "description": "Crew duty events"}],
      "outputs": [{"name": "legal", "type": "boolean", "unit": "flag", "description": "Whether cumulative limits respected"}],
      "tables": [],
      "clauses": clauses,
      "temporal_checks": tc,
      "cross_references": []
    }
    json.dump(compiled, open("data/compiled_117_23.json","w"), indent=2)

def make_25():
    bundle = json.load(open("data/bundle_117_25.json"))
    paras = bundle["section"]["paragraphs"]
    clauses = []
    for i, p in enumerate(paras):
        clauses.append({"id": f"117.25.p{i}", "citation": f"14 CFR § 117.25", "verbatim_quote": p, "layer": "base"})
    # fix citations for specific paragraphs by index? Keep simple.
    tc = [
      {"id": "rest_30h_168", "type": "min_rest_gap", "citation": "14 CFR § 117.25(b)", "verbatim_quote": paras[1], "min_gap_hours": 30, "within_hours": 168, "condition": "before reserve or FDP"},
      {"id": "rest_10h_sleep", "type": "min_rest_gap", "citation": "14 CFR § 117.25(e)", "verbatim_quote": paras[4], "min_gap_hours": 10, "within_hours": 0, "condition": "immediately before duty"},
    ]
    compiled = {
      "rule_id": "CFR_14_117_25",
      "citation": "14 CFR § 117.25",
      "title": "Rest period",
      "source": "eCFR title 14 part 117",
      "fetched_date": "2026-12-02",
      "units": {"time": "minutes", "clock": "UTC", "distance": "nautical_miles"},
      "inputs": [{"name": "rest_blocks", "type": "string", "unit": "list", "required": True, "description": "Rest blocks"}],
      "outputs": [{"name": "legal", "type": "boolean", "unit": "flag", "description": "Whether rest requirements met"}],
      "tables": [],
      "clauses": clauses,
      "temporal_checks": tc,
      "cross_references": []
    }
    json.dump(compiled, open("data/compiled_117_25.json","w"), indent=2)

make_23()
make_25()
print("done")
