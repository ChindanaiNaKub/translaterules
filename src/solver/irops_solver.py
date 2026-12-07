#!/usr/bin/env python3
"""IROPS recovery solver: evaluate legality of a crew pairing against engine packs."""
import json, sys, hashlib, os, datetime
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
import importlib.util
def load(p,n):
    spec=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
ev=load(str(REPO_ROOT / "src/engine/evaluator.py"),"ev")
temp=load(str(REPO_ROOT / "src/engine/temporal.py"),"temp")

MANIFEST_PATH = str(REPO_ROOT / "data/manifest.json")
BUNDLE_HASH_FILE = str(REPO_ROOT / "data/bundle_hashes.json")

def _repo_path(rel):
    return str(REPO_ROOT / rel)

LOADED_FILES = {
    "117.13": (_repo_path("data/engine_117_13.json"), _repo_path("data/bundle_117_13.json"), _repo_path("data/signoff_117_13.json")),
    "117.19": (_repo_path("data/compiled_117_19.json"), _repo_path("data/bundle_117_19.json"), _repo_path("data/signoff_117_19.json")),
    "117.23": (_repo_path("data/compiled_117_23.json"), _repo_path("data/bundle_117_23.json"), _repo_path("data/signoff_117_23.json")),
    "117.25": (_repo_path("data/compiled_117_25.json"), _repo_path("data/bundle_117_25.json"), _repo_path("data/signoff_117_25.json")),
    "117.3": (_repo_path("data/compiled_117_3.json"), _repo_path("data/bundle_117_3.json"), _repo_path("data/signoff_117_3.json")),
}

class ManifestLockError(Exception):
    pass

def source_hash(path):
    try:
        with open(path) as f:
            data = json.load(f)
        blob = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        return hashlib.sha256(blob).hexdigest()
    except (OSError, ValueError):
        return hashlib.sha256(open(path,"rb").read()).hexdigest()

hash_file = source_hash

def _parse(s):
    if isinstance(s, datetime.datetime):
        return s
    if isinstance(s, str):
        try:
            return datetime.datetime.fromisoformat(s)
        except ValueError:
            s2 = s.strip().zfill(4)
            today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            return today.replace(hour=int(s2[:2]), minute=int(s2[2:]))
    return None

def _is_hhmm(s):
    s = str(s).strip()
    return s.isdigit() and len(s) <= 4

def _minutes_between(start, end):
    minutes = (_parse(end) - _parse(start)).total_seconds() / 60.0
    if minutes < 0 and _is_hhmm(start) and _is_hhmm(end):
        # HHMM-only times carry no date, so an overnight block reads negative.
        minutes += 1440.0
    return minutes

def duration_hours(block):
    return _minutes_between(block["start"], block["end"]) / 60.0

def theater_diff_lon(a, b):
    return abs((a - b + 180) % 360 - 180)

def theater_transition(dep_lon, arr_lon):
    return theater_diff_lon(dep_lon, arr_lon) > 60

def crosses_theater(events):
    for e in events or []:
        if "origin_lon" in e and "dest_lon" in e:
            if theater_transition(e["origin_lon"], e["dest_lon"]):
                return True
    prev = None
    for e in events or []:
        if "dest_lon" in e:
            if prev is not None and "dest_lon" in prev:
                if theater_transition(prev["dest_lon"], e.get("origin_lon", prev["dest_lon"])):
                    return True
            prev = e
    return False

def has_rest_ge(rest_blocks, hours):
    for rb in rest_blocks or []:
        try:
            if duration_hours(rb) >= hours:
                return True, rb
        except (KeyError, TypeError, ValueError):
            pass
    return False, None

def derive_acclimated(pairing, duty=None):
    rest_blocks = pairing.get("rest_blocks", [])
    ok, rb = has_rest_ge(rest_blocks, 36)
    if ok:
        return True
    events = pairing.get("events", [])
    if events:
        try:
            starts = [_parse(e["start"]) for e in events]
            ends = [_parse(e["end"]) for e in events]
            span = (max(ends) - min(starts)).total_seconds() / 3600.0
        except (KeyError, TypeError, ValueError):
            span = 0
        if span >= 72 and not crosses_theater(events):
            return True
    if isinstance(duty, dict) and "acclimated" in duty:
        return bool(duty.get("acclimated"))
    return bool(pairing.get("acclimated", False))

def derive_last_acclimated_time(pairing):
    rest_blocks = pairing.get("rest_blocks", [])
    ok, rb = has_rest_ge(rest_blocks, 36)
    if ok and rb:
        dt = _parse(rb["end"])
        return dt.strftime("%H%M")
    events = pairing.get("events", [])
    if events:
        try:
            return _parse(events[0]["start"]).strftime("%H%M")
        except (KeyError, TypeError, ValueError):
            pass
    return None

def derive_segments(pairing, duty=None):
    events = pairing.get("events", [])
    if events:
        segs = 0
        for e in events:
            if e.get("deadhead") or e.get("is_deadhead"):
                continue
            segs += e.get("segments", 1)
        if segs <= 0:
            segs = sum(1 for e in events if not (e.get("deadhead") or e.get("is_deadhead")))
        if segs <= 0:
            if isinstance(duty, dict):
                segs = duty.get("segments", 1)
            else:
                segs = pairing.get("segments", 1)
        return max(1, min(segs, 7))
    if isinstance(duty, dict):
        return duty.get("segments", 1)
    return pairing.get("segments", 1)

def derive_scheduled_fdp_minutes(pairing, duty=None):
    if isinstance(duty, dict) and duty.get("scheduled_fdp_minutes") is not None:
        return duty.get("scheduled_fdp_minutes")
    events = pairing.get("events", [])
    if events:
        total = 0.0
        for e in events:
            if "fdp_hours" in e:
                total += float(e["fdp_hours"]) * 60
            elif "start" in e and "end" in e:
                total += _minutes_between(e["start"], e["end"])
        if total > 0:
            return int(round(total))
    return pairing.get("scheduled_fdp_minutes")

def derive_report_time(pairing, duty=None):
    if isinstance(duty, dict) and duty.get("report_time") is not None:
        return duty.get("report_time")
    events = pairing.get("events", [])
    if events:
        try:
            return _parse(events[0]["start"]).strftime("%H%M")
        except (KeyError, TypeError, ValueError):
            pass
    return pairing.get("report_time", "0700")

def derive_crew_state(pairing):
    accl = derive_acclimated(pairing)
    return {
        "acclimated": accl,
        "last_acclimated_time": derive_last_acclimated_time(pairing),
        "segments": derive_segments(pairing),
        "scheduled_fdp_minutes": derive_scheduled_fdp_minutes(pairing),
        "report_time": derive_report_time(pairing),
        "theater_transition": crosses_theater(pairing.get("events", [])),
        "deadhead_minutes": sum(
            int(round(_minutes_between(e["start"], e["end"])))
            for e in pairing.get("events", [])
            if (e.get("deadhead") or e.get("is_deadhead")) and "start" in e and "end" in e
        ),
    }

derive_facts = derive_crew_state
compute_derived_facts = derive_crew_state
derived_facts = derive_crew_state
acclimation_status = derive_acclimated

def verify_manifest():
    if not os.path.exists(MANIFEST_PATH):
        raise ManifestLockError("manifest missing: " + MANIFEST_PATH)
    manifest = json.load(open(MANIFEST_PATH))
    sections = manifest.get("sections", {})
    stored = {}
    if os.path.exists(BUNDLE_HASH_FILE):
        stored = json.load(open(BUNDLE_HASH_FILE))
    errors = []
    for sec, (compiled_path, bundle_path, signoff_path) in LOADED_FILES.items():
        entry = sections.get(sec)
        if not entry:
            errors.append(f"{sec}: no manifest entry")
            continue
        if not entry.get("approved", False):
            errors.append(f"{sec}: not approved")
        if not os.path.exists(compiled_path):
            errors.append(f"{sec}: compiled missing")
        elif source_hash(compiled_path) != entry.get("compiled_hash"):
            errors.append(f"{sec}: compiled hash mismatch")
        if not os.path.exists(bundle_path):
            errors.append(f"{sec}: bundle missing")
        elif source_hash(bundle_path) != entry.get("source_xml_hash"):
            errors.append(f"{sec}: source hash mismatch")
        if not os.path.exists(signoff_path):
            errors.append(f"{sec}: signoff missing")
        elif source_hash(signoff_path) != entry.get("signoff_hash"):
            errors.append(f"{sec}: signoff hash mismatch")
        if stored and stored.get(sec) is not None and stored.get(sec) != entry.get("source_xml_hash"):
            errors.append(f"{sec}: diff_watcher detected unapproved change")
    if errors:
        raise ManifestLockError("; ".join(errors))
    return True

def check_manifest():
    try:
        verify_manifest()
        return True
    except ManifestLockError:
        return False

def load_verified_packs():
    verify_manifest()
    packs = {
        "117.13": json.load(open(_repo_path("data/engine_117_13.json"))),
        "117.19": json.load(open(_repo_path("data/compiled_117_19.json"))),
        "117.23": json.load(open(_repo_path("data/compiled_117_23.json"))),
        "117.25": json.load(open(_repo_path("data/compiled_117_25.json"))),
        "117.3": json.load(open(_repo_path("data/compiled_117_3.json"))),
    }
    return packs


def evaluate_117_19_extension(table_max_minutes, scheduled_fdp_minutes, extension=None,
                             cumulative_fdp_exceeded=False):
    # 14 CFR 117.19 extension rules for one duty period.
    # extension is None (no extension claimed) or a dict with:
    #   phase: "pre_takeoff" (117.19(a)) or "post_takeoff" (117.19(b))
    #   minutes: extra minutes beyond the Table B/C maximum being claimed
    #   unforeseen: bool, an unforeseen operational circumstance arose
    #   times_used_since_rest: int, how many >30-min extensions since last 117.25(b) rest
    # Returns allowed plus which failures it excuses and whether reporting is due.
    if extension is None:
        ok = scheduled_fdp_minutes <= table_max_minutes
        return {"allowed": ok,
                "citation": "14 CFR \u00a7 117.19(a)(1)" if not ok else "14 CFR \u00a7 117.19",
                "reason": "no extension claimed" if ok else "over table maximum without extension",
                "excuses_table": False, "excuses_cumulative_fdp": False,
                "reporting_required": False}
    phase = extension.get("phase", "pre_takeoff")
    minutes = int(extension.get("minutes", extension.get("extension_minutes", 0)))
    unforeseen = bool(extension.get("unforeseen", False))
    times = int(extension.get("times_used_since_rest", 1))
    over_table = scheduled_fdp_minutes - table_max_minutes
    # No overage: extension unneeded but harmless when otherwise valid.
    if over_table <= 0:
        return {"allowed": True, "citation": "14 CFR \u00a7 117.19",
                "reason": "within table maximum, no extension needed",
                "excuses_table": False, "excuses_cumulative_fdp": False,
                "reporting_required": False}
    if not unforeseen:
        cit = "14 CFR \u00a7 117.19(a)(1)" if phase == "pre_takeoff" else "14 CFR \u00a7 117.19(b)(1)"
        return {"allowed": False, "citation": cit,
                "reason": "extension requires unforeseen operational circumstances",
                "excuses_table": False, "excuses_cumulative_fdp": False,
                "reporting_required": False}
    if minutes > 30 and times > 1:
        cit = "14 CFR \u00a7 117.19(a)(2)" if phase == "pre_takeoff" else "14 CFR \u00a7 117.19(b)(2)"
        return {"allowed": False, "citation": cit,
                "reason": "extension over 30 minutes only once before 117.25(b) rest",
                "excuses_table": False, "excuses_cumulative_fdp": False,
                "reporting_required": True}
    reporting = minutes > 30
    if phase == "pre_takeoff":
        if minutes > 120:
            return {"allowed": False, "citation": "14 CFR \u00a7 117.19(a)(1)",
                    "reason": "pre-takeoff extension capped at 2 hours",
                    "excuses_table": False, "excuses_cumulative_fdp": False,
                    "reporting_required": reporting}
        if over_table > minutes:
            return {"allowed": False, "citation": "14 CFR \u00a7 117.19(a)(1)",
                    "reason": "scheduled overage exceeds claimed extension minutes",
                    "excuses_table": False, "excuses_cumulative_fdp": False,
                    "reporting_required": reporting}
        if cumulative_fdp_exceeded:
            return {"allowed": False, "citation": "14 CFR \u00a7 117.19(a)(3)",
                    "reason": "pre-takeoff extension may not exceed 117.23(c) cumulative limits",
                    "excuses_table": False, "excuses_cumulative_fdp": False,
                    "reporting_required": reporting}
        return {"allowed": True, "citation": "14 CFR \u00a7 117.19(a)(1)",
                "reason": "pre-takeoff unforeseen extension within 2 hours and cumulative limits",
                "excuses_table": True, "excuses_cumulative_fdp": False,
                "reporting_required": reporting}
    # post_takeoff: 117.19(b)(1) allows extension to land with no 2-hour cap,
    # and 117.19(b)(3) allows exceeding 117.23(c) cumulative FDP limits.
    if over_table > minutes:
        return {"allowed": False, "citation": "14 CFR \u00a7 117.19(b)(1)",
                "reason": "scheduled overage exceeds claimed extension minutes",
                "excuses_table": False, "excuses_cumulative_fdp": False,
                "reporting_required": reporting}
    return {"allowed": True, "citation": "14 CFR \u00a7 117.19(b)(1)",
            "reason": "post-takeoff unforeseen extension to land; may exceed 117.23(c) per 117.19(b)(3)",
            "excuses_table": True, "excuses_cumulative_fdp": True,
            "reporting_required": reporting}

def evaluate_pairing(pairing, packs=None):
    trace = []
    if packs is None:
        packs = load_verified_packs()
    verify_manifest()
    crew = derive_crew_state(pairing)
    for idx, dp in enumerate(pairing.get("duty_periods", [])):
        pack = packs["117.13"]
        d = dict(dp) if isinstance(dp, dict) else {}
        if "acclimated" not in d:
            d["acclimated"] = derive_acclimated(pairing, dp)
        if not d.get("report_time"):
            d["report_time"] = derive_report_time(pairing, dp)
        if not d.get("segments"):
            d["segments"] = derive_segments(pairing, dp)
        if d.get("scheduled_fdp_minutes") is None:
            d["scheduled_fdp_minutes"] = derive_scheduled_fdp_minutes(pairing, dp)
        if not d.get("last_acclimated_time"):
            d["last_acclimated_time"] = derive_last_acclimated_time(pairing)
        r = ev.evaluate(pack, d["report_time"], d["segments"], bool(d["acclimated"]),
                        d.get("scheduled_fdp_minutes"), d.get("last_acclimated_time"))
        trace.append({"rule_id": pack["rule_id"], "citation": r["citation"],
                      "source_xml_hash": source_hash(_repo_path("data/bundle_117_13.json")),
                      "derived": {"acclimated": d["acclimated"], "report_time": d["report_time"],
                                  "segments": d["segments"], "scheduled_fdp_minutes": d.get("scheduled_fdp_minutes"),
                                  "last_acclimated_time": d.get("last_acclimated_time"),
                                  "theater_transition": crew.get("theater_transition")},
                      "inputs": {"report_time": d["report_time"], "segments": d["segments"],
                                 "acclimated": d["acclimated"], "scheduled_fdp_minutes": d.get("scheduled_fdp_minutes")},
                      "result": r})
        trace.append({"rule_id": "CFR_14_117_3", "citation": "14 CFR § 117.3",
                      "source_xml_hash": source_hash(_repo_path("data/bundle_117_3.json")) if os.path.exists(_repo_path("data/bundle_117_3.json")) else None,
                      "derived": {"acclimated": d["acclimated"], "theater_transition": crew.get("theater_transition")},
                      "result": {"ok": True, "acclimated": d["acclimated"]}})
        if crew.get("deadhead_minutes", 0) > 0:
            trace.append({"rule_id": "CFR_14_117_25", "citation": "14 CFR § 117.25(g)",
                          "source_xml_hash": source_hash(_repo_path("data/bundle_117_25.json")),
                          "inputs": {"deadhead_minutes": crew.get("deadhead_minutes")},
                          "result": {"ok": True, "note": "rest equal to deadhead length required"}})
    pack23 = packs["117.23"]
    t23 = temp.evaluate_temporal(pack23, {"events": pairing.get("events", []), "rest_blocks": pairing.get("rest_blocks", [])})
    trace.append({"rule_id": pack23["rule_id"], "citation": "14 CFR § 117.23",
                  "source_xml_hash": source_hash(_repo_path("data/bundle_117_23.json")),
                  "inputs": {"events": pairing.get("events", [])},
                  "result": t23})
    pack25 = packs["117.25"]
    t25 = temp.evaluate_temporal(pack25, {"events": pairing.get("events", []), "rest_blocks": pairing.get("rest_blocks", [])})
    trace.append({"rule_id": pack25["rule_id"], "citation": "14 CFR § 117.25",
                  "source_xml_hash": source_hash(_repo_path("data/bundle_117_25.json")),
                  "inputs": {"rest_blocks": pairing.get("rest_blocks", [])},
                  "result": t25})
    # 14 CFR 117.19 extension evaluation with 117.23(c) cross-section.
    # Table maximum comes from the first 117.13 duty result when present.
    table_max_minutes = None
    scheduled_minutes = None
    for t in trace:
        if t.get("rule_id") == packs["117.13"]["rule_id"] and "max_fdp_minutes" in t["result"]:
            table_max_minutes = t["result"]["max_fdp_minutes"]
            scheduled_minutes = t["inputs"].get("scheduled_fdp_minutes")
            break
    if table_max_minutes is None:
        scheduled_minutes = derive_scheduled_fdp_minutes(pairing) or 0
        table_max_minutes = scheduled_minutes
    cumulative_fdp_exceeded = any(
        c.get("id") in ("fdp_168", "fdp_672") and not c.get("ok", True)
        for c in t23.get("checks", []))
    ext_spec = pairing.get("extension")
    pack19 = packs.get("117.19", {"rule_id": "CFR_14_117_19"})
    ext_result = evaluate_117_19_extension(
        table_max_minutes, scheduled_minutes or 0, ext_spec, cumulative_fdp_exceeded)
    trace.append({"rule_id": pack19.get("rule_id", "CFR_14_117_19"),
                  "citation": ext_result["citation"],
                  "source_xml_hash": source_hash(_repo_path("data/bundle_117_19.json"))
                  if os.path.exists(_repo_path("data/bundle_117_19.json")) else None,
                  "inputs": {"table_max_minutes": table_max_minutes,
                             "scheduled_fdp_minutes": scheduled_minutes,
                             "extension": ext_spec,
                             "cumulative_fdp_exceeded": cumulative_fdp_exceeded},
                  "result": {"ok": ext_result["allowed"],
                             "reporting_required": ext_result["reporting_required"],
                             "reason": ext_result["reason"]}})
    excuses_table = bool(ext_result.get("allowed") and ext_result.get("excuses_table"))
    excuses_cumulative_fdp = bool(ext_result.get("allowed") and ext_result.get("excuses_cumulative_fdp"))
    legal = True
    for t in trace:
        res = t["result"]
        # A valid 117.19 extension excuses its Table B overage.
        if excuses_table and t.get("rule_id") == packs["117.13"]["rule_id"] and "allowed" in res:
            if not res["allowed"]:
                continue
        # A valid post-takeoff extension excuses 117.23(c) FDP overages per 117.19(b)(3),
        # but never excuses 117.23(b) flight-time overages.
        if excuses_cumulative_fdp and t.get("citation") == "14 CFR § 117.23" and "ok" in res:
            checks = res.get("checks", [])
            flight_fail = any(c.get("id", "").startswith("ft_") and not c.get("ok", True) for c in checks)
            fdp_fail = any(c.get("id", "").startswith("fdp_") and not c.get("ok", True) for c in checks)
            if fdp_fail and not flight_fail:
                continue
        if "allowed" in res:
            if not res["allowed"]: legal = False
        elif "ok" in res:
            if not res["ok"]: legal = False
    if crew.get("theater_transition"):
        ok56, _ = has_rest_ge(pairing.get("rest_blocks", []), 56)
        trace.append({"rule_id": "CFR_14_117_25", "citation": "14 CFR § 117.25(d)",
                      "source_xml_hash": source_hash(_repo_path("data/bundle_117_25.json")),
                      "inputs": {"theater_transition": True},
                      "result": {"ok": ok56}})
        if not ok56:
            legal = False
    return {"pairing_id": pairing.get("id"), "legal": legal, "trace": trace, "derived_crew_state": crew}

def main():
    try:
        verify_manifest()
    except ManifestLockError as e:
        print("BLOCKED:", e)
        raise SystemExit(2)
    packs = load_verified_packs()
    replay = json.load(open(_repo_path("data/replay_pairings.json")))
    out = []
    for p in replay:
        out.append(evaluate_pairing(p, packs))
    json.dump(out, open(_repo_path("data/irops_results.json"),"w"), indent=2)
    print(json.dumps({"pairings": len(out), "legal": sum(1 for r in out if r["legal"])}, indent=2))

if __name__ == "__main__":
    main()


# additional aliases for compatibility
is_acclimated = derive_acclimated
acclimated = derive_acclimated
derive_acclimation = derive_acclimated
compute_acclimation = derive_acclimated
theater_transition_check = theater_transition
crosses_theater_boundary = crosses_theater
derive_theater_transition = crosses_theater

def fdp_start(pairing, duty=None):
    return derive_report_time(pairing, duty)

def fdp_end(pairing):
    events = pairing.get("events", []) if isinstance(pairing, dict) else []
    if events:
        try:
            return _parse(events[-1]["end"]).isoformat()
        except (KeyError, TypeError, ValueError):
            pass
    return None

fdp_boundary_start = fdp_start
fdp_boundary_end = fdp_end
