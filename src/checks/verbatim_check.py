#!/usr/bin/env python3
"""Verify every verbatim_quote is a substring (whitespace-normalized) of its cited source."""
import json, re, sys, argparse


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def build_source_map(bundle: dict) -> dict:
    m = {}
    sec = bundle["section"]
    # section text includes heading + paragraphs
    text = sec["heading"] + "\n" + "\n".join(sec["paragraphs"])
    m[sec["citation"] if "citation" in sec else bundle["target"]] = text
    # map "14 CFR § 117.13" and variants
    key = "14 CFR § " + bundle["target"]
    m[key] = text
    # clause-level: whole section text for any 117.13(...) citation
    for suffix in ["(a)", "(b)", "(b)(1)", "(b)(2)"]:
        m["14 CFR § " + bundle["target"] + suffix] = text
    # tables
    for t in bundle.get("inlined_tables", []):
        for tbl in t.get("tables", []):
            tbl_text = t["heading"] + "\n" + " ".join(
                c for row in tbl["rows"] for c in [row["key"]] + list(row["values"].values())
            )
            # include header text
            tbl_text = t["heading"] + " " + " ".join(tbl["headers"]) + " " + tbl_text
            m[t["heading"]] = tbl_text
            m["Table B to Part 117"] = tbl_text
            m["Table B to Part 117, Title 14"] = tbl_text
    # cross refs
    for c in bundle.get("inlined_cross_references", []):
        r = c["resolved"]
        rtext = r["heading"] + "\n" + "\n".join(r["paragraphs"])
        m["14 CFR § " + c["citation"]] = rtext
        m[c["citation"]] = rtext
    return m


def check(compiled: dict, bundle: dict) -> list[dict]:
    src = build_source_map(bundle)
    findings = []
    # tables
    for t in compiled.get("tables", []):
        cit = t["citation"]
        quote = t["verbatim_quote"]
        # find source
        source = None
        for k, v in src.items():
            if cit.split(";")[0].strip() in k or k in cit:
                source = v
                break
        if source is None:
            # try any containing table text
            for k, v in src.items():
                if "Table" in cit and "Table" in k:
                    source = v
                    break
        if source is None or norm(quote) not in norm(source):
            findings.append({"type": "verbatim_mismatch", "location": t["id"], "citation": cit,
                            "quote": quote[:80]})
    # clauses
    for c in compiled.get("clauses", []):
        cit = c["citation"]
        quote = c["verbatim_quote"]
        source = None
        # match by citation key (strip paragraph for base section)
        for k, v in src.items():
            if cit.startswith("14 CFR §") and k.startswith("14 CFR §"):
                # same section number
                secnum = cit.split()[2] if len(cit.split()) > 2 else ""
                if secnum and secnum in k:
                    source = v
                    break
        if source is None:
            for k, v in src.items():
                if bundle["target"] in k:
                    source = v
                    break
        if source is None or norm(quote) not in norm(source):
            findings.append({"type": "verbatim_mismatch", "location": c["id"], "citation": cit,
                            "quote": quote[:80]})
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
    print("OK: all verbatim_quotes verified")


if __name__ == "__main__":
    main()
