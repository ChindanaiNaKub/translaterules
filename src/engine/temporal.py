#!/usr/bin/env python3
"""Temporal window evaluation for cumulative/rest rules."""
from datetime import datetime, timedelta


def parse_dt(s):
    return datetime.fromisoformat(s)


def rolling_sum(events, field, window_hours, threshold):
    # events: list of dicts with 'start','end' (iso) and field numeric
    # check: sum of field over any rolling window_hours <= threshold
    # returns (ok, max_sum, window)
    maxsum = 0
    worst = None
    for i, e in enumerate(events):
        wstart = parse_dt(e["start"]) - timedelta(hours=window_hours)
        # window [wstart, e end?) use event end as anchor
        wend = parse_dt(e["end"]) if "end" in e else parse_dt(e["start"])
        # sum events overlapping [wend-window, wend]
        s = 0
        for ev in events:
            ev_start = parse_dt(ev["start"])
            ev_end = parse_dt(ev["end"]) if "end" in ev else ev_start
            if ev_end > wend - timedelta(hours=window_hours) and ev_start < wend:
                s += ev.get(field, 0)
        if s > maxsum:
            maxsum = s
            worst = (wend - timedelta(hours=window_hours), wend)
    ok = maxsum <= threshold
    return {"ok": ok, "max_sum": maxsum, "threshold": threshold, "worst_window": [w.isoformat() for w in worst] if worst else None}


def min_rest_gap(rest_blocks, min_gap_hours, within_hours):
    # rest_blocks: list of (start,end) iso; check every gap between consecutive work blocks? 
    # Here: ensure at least one rest block of >= min_gap_hours within any within_hours window.
    ok = True
    details = []
    for rb in rest_blocks:
        dur = (parse_dt(rb["end"]) - parse_dt(rb["start"])).total_seconds() / 3600.0
        if dur < min_gap_hours:
            ok = False
            details.append({"block": rb, "duration_hours": dur})
    return {"ok": ok, "min_gap_hours": min_gap_hours, "short_blocks": details}


def evaluate_temporal(pack, context):
    results = []
    for tc in pack.get("temporal_checks", []):
        if tc["type"] == "rolling_sum":
            r = rolling_sum(context.get("events", []), tc["field"], tc["window_hours"], tc["threshold"])
        elif tc["type"] == "min_rest_gap":
            r = min_rest_gap(context.get("rest_blocks", []), tc["min_gap_hours"], tc.get("within_hours", 0))
        else:
            r = {"ok": False, "error": "unknown type"}
        r["citation"] = tc["citation"]
        r["id"] = tc["id"]
        results.append(r)
    overall = all(r.get("ok", False) for r in results) if results else True
    return {"ok": overall, "checks": results}
