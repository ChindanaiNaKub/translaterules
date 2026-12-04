#!/usr/bin/env python3
"""Benchmark local-provider cold runs; record first-pass and post-repair pass rates.

Runs the section blind-validation loop (src/bench/blind_validate.py) for
117.23 and 117.25 against the local model and records the result in
data/benchmark_results.json. Local-only: no egress, no cloud fallback.
"""
import json
import os
import sys

sys.path.insert(0, "src")

from bench.blind_validate import blind_validate, HARDWARE_TIER

SECTIONS = ["117.23", "117.25"]
RECORD = "data/benchmark_results.json"
EMIT_DIR = "data/llm_runs"


def main():
    record = {}
    if os.path.exists(RECORD):
        try:
            record = json.load(open(RECORD))
        except Exception:
            record = {}
    from llm.local_provider import LocalProvider
    provider = LocalProvider()
    ok_all = True
    for section in SECTIONS:
        emit_path = os.path.join(
            EMIT_DIR, "compiled_{}.local.json".format(section.replace(".", "_")))
        print("validating {} ...".format(section), flush=True)
        try:
            res = blind_validate(section, provider, emit_path=emit_path)
        except Exception as e:
            res = {"hardware_tier": HARDWARE_TIER,
                   "first_pass_ok": False,
                   "first_pass_errors": [str(e)],
                   "post_repair_ok": False,
                   "post_repair_errors": [str(e)],
                   "errors": [str(e)],
                   "boundary": {"passed": 0, "total": 0, "failures": []},
                   "attempts": 0,
                   "elapsed": 0.0}
        entry = {k: v for k, v in res.items() if k != "section"}
        record[section] = entry
        print(json.dumps({section: {"post_repair_ok": res["post_repair_ok"],
                                    "boundary": res["boundary"],
                                    "elapsed": res.get("elapsed")}}, indent=2),
              flush=True)
        ok_all = ok_all and res["post_repair_ok"]
    json.dump(record, open(RECORD, "w"), indent=2)
    print("recorded {}".format(RECORD))
    if not ok_all:
        raise SystemExit(1)
    print("BENCHMARK PASSED")


if __name__ == "__main__":
    main()
