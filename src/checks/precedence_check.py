#!/usr/bin/env python3
"""Ensure override layers reference a base and are declared in precedence list."""
import json, sys, argparse

def check(compiled: dict) -> list[dict]:
    findings = []
    ids = {c["id"] for c in compiled.get("clauses", [])}
    overrides = [c for c in compiled.get("clauses", []) if c.get("layer") == "override"]
    for o in overrides:
        if not o.get("overrides") or o["overrides"] not in ids:
            findings.append({"type": "override_missing_base", "clause": o["id"]})
    prec = compiled.get("precedence", [])
    for o in overrides:
        if not any(p.get("override") == o["id"] for p in prec):
            findings.append({"type": "override_not_in_precedence", "clause": o["id"]})
    for p in prec:
        if p.get("override") not in ids:
            findings.append({"type": "precedence_unknown_override", "override": p.get("override")})
    return findings

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("compiled")
    args = ap.parse_args()
    c = json.load(open(args.compiled))
    f = check(c)
    print(json.dumps(f, indent=2))
    if f: raise SystemExit(1)
    print("OK: precedence complete")

if __name__ == "__main__":
    main()
