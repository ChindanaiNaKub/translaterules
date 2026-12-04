#!/usr/bin/env python3
"""Deterministic mapping from compiled rule JSON to IROPS engine rule pack."""
import json
import argparse


def hhmm_to_min(s: str) -> int:
    s = s.strip().zfill(4)
    return int(s[:2]) * 60 + int(s[2:])


def compile_rule(compiled: dict) -> dict:
    table = compiled["tables"][0]
    seg_headers = list(table["rows"][0]["values"].keys())
    limits = []
    for row in table["rows"]:
        key = row["key"]
        start_s, end_s = key.split("-")
        for seg_h, mins in row["values"].items():
            seg = 7 if "+" in seg_h else int(seg_h)
            limits.append({
                "report_time_start": hhmm_to_min(start_s),
                "report_time_end": hhmm_to_min(end_s),
                "segments": seg,
                "max_fdp_minutes": int(mins),
                "citation": "14 CFR § 117.13(a); Table B to Part 117"
            })
    modifiers = []
    for c in compiled["clauses"]:
        if c["id"] == "117.13.b.1":
            modifiers.append({"name": "not_acclimated", "delta_minutes": -30,
                             "citation": c["citation"], "condition": "acclimated == false"})
    pack = {
        "pack_id": compiled["rule_id"] + "_ENGINE",
        "rule_id": compiled["rule_id"],
        "version": compiled["fetched_date"],
        "citation_root": compiled["citation"],
        "limits": limits,
        "modifiers": modifiers,
        "extensions": [],
        "cumulative": []
    }
    return pack


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("compiled")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    compiled = json.load(open(args.compiled))
    pack = compile_rule(compiled)
    out = json.dumps(pack, indent=2)
    if args.out:
        open(args.out, "w").write(out)
        print(f"wrote {args.out}")
    else:
        print(out)


if __name__ == "__main__":
    main()
