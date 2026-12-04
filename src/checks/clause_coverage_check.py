#!/usr/bin/env python3
"""Ensure every regulation paragraph is covered by a compiled clause."""
import json, re, sys, argparse

def norm(s): return re.sub(r"\s+", " ", s).strip().lower()

def check(compiled, bundle):
    findings = []
    paras = bundle["section"]["paragraphs"]
    for p in paras:
        pn = norm(p)
        if len(pn) < 80:
            continue
        # first 60 chars as needle
        needle = pn[:60]
        covered = any(needle in norm(c.get("verbatim_quote", "")) for c in compiled.get("clauses", []))
        if not covered:
            findings.append({"type": "uncovered_paragraph", "paragraph": p[:80]})
    return findings

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("compiled"); ap.add_argument("bundle")
    args = ap.parse_args()
    c = json.load(open(args.compiled)); b = json.load(open(args.bundle))
    f = check(c, b)
    print(json.dumps(f, indent=2))
    if f: raise SystemExit(1)
    print("OK: clause coverage complete")

if __name__ == "__main__":
    main()
