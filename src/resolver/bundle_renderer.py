#!/usr/bin/env python3
"""Render a resolver bundle into a flat, self-contained text bundle for the agent."""
import json


def render(bundle: dict) -> str:
    sec = bundle["section"]
    lines = []
    lines.append(f"SECTION: {sec['heading']}")
    lines.append(f"CITATION: 14 CFR § {bundle['target']}")
    lines.append("")
    for p in sec["paragraphs"]:
        lines.append(p)
    lines.append("")
    # inlined tables
    for t in bundle.get("inlined_tables", []):
        for tbl in t.get("tables", []):
            headers = tbl["headers"]
            lines.append(f"TABLE: {t['heading']}")
            lines.append("HEADERS: " + " | ".join(headers))
            for row in tbl["rows"]:
                vals = " | ".join(f"{h}={row['values'].get(h,'')}" for h in headers[1:])
                lines.append(f"ROW: {row['key']} -> {vals}")
            lines.append("")
    # cross refs
    for c in bundle.get("inlined_cross_references", []):
        r = c["resolved"]
        lines.append(f"CROSS-REF {c['citation']}: {r['heading']}")
        for p in r["paragraphs"]:
            lines.append(f"  {p}")
        lines.append("")
    # other part tables? include all for context? only referenced.
    return "\n".join(lines)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("bundle")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    bundle = json.load(open(args.bundle))
    text = render(bundle)
    if args.out:
        open(args.out, "w").write(text)
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
