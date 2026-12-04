#!/usr/bin/env python3
"""Automated logic checks on compiled engine rule pack: overlaps, gaps, boundaries."""
import json
import argparse


def check_limits(pack: dict) -> list[dict]:
    findings = []
    limits = pack["limits"]
    # group by segments
    by_seg = {}
    for l in limits:
        by_seg.setdefault(l["segments"], []).append(l)
    for seg, ls in by_seg.items():
        # sort by start
        ls_sorted = sorted(ls, key=lambda x: x["report_time_start"])
        # check coverage 0..1439 no gaps/overlaps
        cursor = 0
        for l in ls_sorted:
            if l["report_time_start"] > cursor:
                findings.append({"type": "gap", "segments": seg, "from": cursor, "to": l["report_time_start"]})
            if l["report_time_start"] < cursor:
                findings.append({"type": "overlap", "segments": seg, "at": l["report_time_start"]})
            cursor = max(cursor, l["report_time_end"] + 1)
        if cursor < 1440:
            findings.append({"type": "trailing_gap", "segments": seg, "from": cursor, "to": 1440})
        # check non-negative minutes
        for l in ls:
            if l["max_fdp_minutes"] < 0:
                findings.append({"type": "negative_limit", "segments": seg, "value": l["max_fdp_minutes"]})
    # check duplicate (start,end,segments)
    seen = set()
    for l in limits:
        key = (l["report_time_start"], l["report_time_end"], l["segments"])
        if key in seen:
            findings.append({"type": "duplicate", "key": key})
        seen.add(key)
    return findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    args = ap.parse_args()
    pack = json.load(open(args.pack))
    findings = check_limits(pack)
    print(json.dumps(findings, indent=2))
    if findings:
        print(f"FOUND {len(findings)} issues", file=__import__("sys").stderr)
        raise SystemExit(1)
    print("OK: no logic issues")


if __name__ == "__main__":
    main()
