import json

bundle = json.load(open("data/bundle_117_13.json"))
tbl = bundle["inlined_tables"][0]["tables"][0]
headers = tbl["headers"]  # time, 1..7+
seg_headers = headers[1:]

def to_min(h):
    return int(round(float(h) * 60))

rows = []
for r in tbl["rows"]:
    key = r["key"]  # "0000-0359"
    start, end = key.split("-")
    vals = {}
    for sh in seg_headers:
        vals[sh] = to_min(r["values"][sh])
    rows.append({"key": key, "values": {"report_time_start": start, "report_time_end": end, "segments": vals}})

# restructure: each row becomes segment-keyed limits
limits = []
for r in tbl["rows"]:
    start, end = r["key"].split("-")
    for sh in seg_headers:
        limits.append({
            "report_time_start": start,
            "report_time_end": end,
            "segments": int(sh.split()[0]) if sh.split()[0].isdigit() else 7,
            "max_fdp_minutes": to_min(r["values"][sh]),
            "citation": "14 CFR § 117.13(a); Table B to Part 117"
        })
# fix segments for "7 +"
for l in limits:
    pass

compiled = {
  "rule_id": "CFR_14_117_13",
  "citation": "14 CFR § 117.13",
  "title": "Flight duty period: Unaugmented operations",
  "source": "eCFR title 14 part 117",
  "fetched_date": "2026-12-02",
  "units": {"time": "minutes", "clock": "local_acclimated_HHMM", "distance": "nautical_miles"},
  "inputs": [
    {"name": "report_time", "type": "string", "unit": "local_acclimated_HHMM", "required": True, "description": "Scheduled time of start in acclimated local time, HHMM"},
    {"name": "segments", "type": "integer", "unit": "count", "required": True, "description": "Number of flight segments"},
    {"name": "acclimated", "type": "boolean", "unit": "flag", "required": True, "description": "Whether flightcrew member is acclimated"},
    {"name": "last_acclimated_theater_time", "type": "string", "unit": "local_acclimated_HHMM", "required": False, "description": "Local time at theater last acclimated (used if not acclimated)"}
  ],
  "outputs": [
    {"name": "max_fdp_minutes", "type": "integer", "unit": "minutes", "description": "Maximum flight duty period in minutes"},
    {"name": "allowed", "type": "boolean", "unit": "flag", "description": "Whether assignment is allowed"},
    {"name": "citation", "type": "string", "unit": "text", "description": "Citation for applied rule"},
    {"name": "verbatim_quote", "type": "string", "unit": "text", "description": "Verbatim regulation quote"}
  ],
  "tables": [
    {
      "id": "TableB",
      "citation": "Table B to Part 117",
      "verbatim_quote": "Table B to Part 117—Flight Duty Period: Unaugmented Operations",
      "name": "Flight Duty Period: Unaugmented Operations",
      "axes": [{"name": "report_time", "unit": "local_acclimated_HHMM"}, {"name": "segments", "unit": "count"}],
      "rows": [{"key": r["key"], "values": {sh: to_min(r["values"][sh]) for sh in seg_headers}} for r in tbl["rows"]]
    }
  ],
  "clauses": [
    {
      "id": "117.13.a",
      "citation": "14 CFR § 117.13(a)",
      "verbatim_quote": "(a) Except as provided for in § 117.15, no certificate holder may assign and no flightcrew member may accept an assignment for an unaugmented flight operation if the scheduled flight duty period will exceed the limits in Table B of this part.",
      "when": {"op": "exceeds_table_b", "inputs": ["report_time", "segments", "scheduled_fdp_minutes"]},
      "then": {"allowed": False, "citation": "14 CFR § 117.13(a)"},
      "effect": "deny if scheduled FDP exceeds Table B limit"
    },
    {
      "id": "117.13.b.1",
      "citation": "14 CFR § 117.13(b)(1)",
      "verbatim_quote": "(1) The maximum flight duty period in Table B of this part is reduced by 30 minutes.",
      "when": {"acclimated": False},
      "then": {"delta_minutes": -30},
      "effect": "reduce max FDP by 30 minutes if not acclimated"
    },
    {
      "id": "117.13.b.2",
      "citation": "14 CFR § 117.13(b)(2)",
      "verbatim_quote": "(2) The applicable flight duty period is based on the local time at the theater in which the flightcrew member was last acclimated.",
      "when": {"acclimated": False},
      "then": {"clock_basis": "last_acclimated_theater"},
      "effect": "use last acclimated theater local time for Table B lookup"
    }
  ],
  "cross_references": [
    {
      "ref": "§ 117.15",
      "citation": "14 CFR § 117.15",
      "resolved_text": "Split duty rest opportunity conditions; combined FDP + rest <= 14 hours."
    }
  ]
}

json.dump(compiled, open("data/compiled_117_13.json","w"), indent=2)
print("segments header map:", seg_headers)
# fix segments for 7 +
for l in limits:
    if l["segments"] == 7:
        l["segments"] = 7  # keep 7+ as 7
json.dump({"limits_preview": limits[:3]}, open("/tmp/opencode/limits.json","w"), indent=2)
print("limits count", len(limits))
