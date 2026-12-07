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
    for e in events:
        # window ends at the event end; sum events overlapping [wend-window, wend]
        wend = parse_dt(e["end"]) if "end" in e else parse_dt(e["start"])
        # shortcut: an event straddling the window edge counts fully,
        # upgrade to interval clipping if partial hours matter.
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


def _duration_hours(rb):
    return (parse_dt(rb["end"]) - parse_dt(rb["start"])).total_seconds() / 3600.0


def min_rest_gap(rest_blocks, min_gap_hours, within_hours, anchor=None):
    # 14 CFR 117.25 rest semantics:
    # - within_hours == 0 means "immediately before duty": the last rest block
    #   ending at or before the anchor (or the latest block when no anchor is
    #   given) must provide at least min_gap_hours of consecutive rest.
    # - within_hours > 0 means "at least one qualifying block within the past
    #   within_hours": at least one block of >= min_gap_hours must exist. When
    #   an anchor duty start is given the qualifying block must be contained in
    #   [anchor - within_hours, anchor]; without an anchor any qualifying block
    #   in the provided history satisfies the rule.
    # This corrects the old every-block reading, which failed any short block
    # even when a separate 30-hour block satisfied 117.25(b).
    blocks = list(rest_blocks or [])
    if not blocks:
        return {"ok": False, "min_gap_hours": min_gap_hours,
                "within_hours": within_hours, "short_blocks": [],
                "qualifying_blocks": []}
    durations = []
    for rb in blocks:
        try:
            durations.append((rb, _duration_hours(rb)))
        except (KeyError, TypeError, ValueError):
            continue
    if not durations:
        return {"ok": False, "min_gap_hours": min_gap_hours,
                "within_hours": within_hours, "short_blocks": [],
                "qualifying_blocks": []}
    short = [{"block": rb, "duration_hours": dur}
             for rb, dur in durations if dur < min_gap_hours]
    if (within_hours or 0) == 0:
        # Immediate-before-duty: latest block by end time governs.
        ordered = sorted(durations, key=lambda t: parse_dt(t[0]["end"]))
        if anchor is not None:
            try:
                anchor_dt = parse_dt(anchor) if isinstance(anchor, str) else anchor
                ordered = [t for t in ordered if parse_dt(t[0]["end"]) <= anchor_dt]
            except (TypeError, ValueError):
                pass
            if not ordered:
                return {"ok": False, "min_gap_hours": min_gap_hours,
                        "within_hours": within_hours, "short_blocks": short,
                        "qualifying_blocks": []}
        last_rb, last_dur = ordered[-1]
        ok = last_dur >= min_gap_hours
        qualifying = [{"block": last_rb, "duration_hours": last_dur}] if ok else []
        return {"ok": ok, "min_gap_hours": min_gap_hours,
                "within_hours": within_hours, "short_blocks": [] if ok else [
                    {"block": last_rb, "duration_hours": last_dur}],
                "qualifying_blocks": qualifying,
                "evaluated_block": {"block": last_rb, "duration_hours": last_dur}}
    # At-least-one within the past within_hours.
    qualifying = [{"block": rb, "duration_hours": dur}
                  for rb, dur in durations if dur >= min_gap_hours]
    if anchor is not None and qualifying:
        try:
            anchor_dt = parse_dt(anchor) if isinstance(anchor, str) else anchor
            window_start = anchor_dt - timedelta(hours=within_hours)
            windowed = []
            for rb, dur in durations:
                if dur < min_gap_hours:
                    continue
                try:
                    s = parse_dt(rb["start"])
                    e = parse_dt(rb["end"])
                except (KeyError, TypeError, ValueError):
                    continue
                if s >= window_start and e <= anchor_dt:
                    windowed.append({"block": rb, "duration_hours": dur})
            qualifying = windowed
        except (TypeError, ValueError):
            pass
    ok = len(qualifying) > 0
    return {"ok": ok, "min_gap_hours": min_gap_hours,
            "within_hours": within_hours,
            "short_blocks": [] if ok else short,
            "qualifying_blocks": qualifying}


def evaluate_temporal(pack, context):
    results = []
    anchor = None
    if isinstance(context, dict):
        anchor = context.get("anchor", context.get("duty_start"))
    for tc in pack.get("temporal_checks", []):
        if tc["type"] == "rolling_sum":
            r = rolling_sum(context.get("events", []), tc["field"], tc["window_hours"], tc["threshold"])
        elif tc["type"] == "min_rest_gap":
            r = min_rest_gap(context.get("rest_blocks", []), tc["min_gap_hours"], tc.get("within_hours", 0), anchor)
        else:
            r = {"ok": False, "error": "unknown type"}
        r["citation"] = tc["citation"]
        r["id"] = tc["id"]
        results.append(r)
    overall = all(r.get("ok", False) for r in results) if results else True
    return {"ok": overall, "checks": results}
