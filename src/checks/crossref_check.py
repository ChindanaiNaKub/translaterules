#!/usr/bin/env python3
"""Ensure every § cross-reference in the bundle appears in compiled cross_references."""
import json, re, sys, argparse


def check(compiled: dict, bundle: dict) -> list[dict]:
    # find § refs in bundle section text
    text = bundle["section"]["heading"] + " " + " ".join(bundle["section"]["paragraphs"])
    refs = set(re.findall(r"§\s*\d+\.\d+", text))
    refs.discard("§ " + bundle["target"])
    refs.discard("§" + bundle["target"])
    compiled_refs = set()
    for c in compiled.get("cross_references", []):
        compiled_refs |= set(re.findall(r"§\s*\d+\.\d+", c.get("ref", "") + " " + c.get("citation", "")))
    findings = []
    for r in refs:
        if r not in compiled_refs and r.replace(" ", "") not in {x.replace(" ", "") for x in compiled_refs}:
            findings.append({"type": "missing_crossref", "ref": r})
    return findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("compiled")
    ap.add_argument("bundle")
    args = ap.parse_args()
    compiled = json.load(open(args.compiled))
    bundle = json.load(open(args.bundle))
    findings = check(compiled, bundle)
    print(json.dumps(findings, indent=2))
    if findings:
        raise SystemExit(1)
    print("OK: cross-references complete")


if __name__ == "__main__":
    main()
