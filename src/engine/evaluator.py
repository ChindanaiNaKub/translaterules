#!/usr/bin/env python3
"""Deterministic evaluator for an IROPS engine rule pack."""
import json


def evaluate(pack: dict, report_time: str, segments: int, acclimated: bool,
            scheduled_fdp_minutes: int | None = None,
            last_acclimated_time: str | None = None) -> dict:
    # clock basis
    clock = report_time
    if not acclimated and last_acclimated_time:
        clock = last_acclimated_time
    mins = int(clock[:2]) * 60 + int(clock[2:])
    seg = min(max(segments, 1), 7)
    # find limit
    limit = None
    for l in pack["limits"]:
        if l["segments"] == seg and l["report_time_start"] <= mins <= l["report_time_end"]:
            limit = l
            break
    if limit is None:
        return {"allowed": False, "max_fdp_minutes": 0, "citation": "NO_LIMIT_FOUND", "verbatim_quote": ""}
    max_fdp = limit["max_fdp_minutes"]
    for m in pack["modifiers"]:
        if m["name"] == "not_acclimated" and not acclimated:
            max_fdp += m["delta_minutes"]
    # allowed?
    allowed = True
    if scheduled_fdp_minutes is not None and scheduled_fdp_minutes > max_fdp:
        allowed = False
    citation = limit["citation"]
    return {"allowed": allowed, "max_fdp_minutes": max_fdp, "citation": citation,
            "limit_row": {"start": limit["report_time_start"], "end": limit["report_time_end"]}}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument("--report", required=True)
    ap.add_argument("--segments", type=int, required=True)
    ap.add_argument("--acclimated", type=lambda x: x.lower() == "true", default=True)
    ap.add_argument("--scheduled", type=int, default=None)
    args = ap.parse_args()
    pack = json.load(open(args.pack))
    print(json.dumps(evaluate(pack, args.report, args.segments, args.acclimated, args.scheduled), indent=2))
