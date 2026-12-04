#!/usr/bin/env python3
"""Deterministic eCFR XML resolver: fetch one section, flatten tables, inline cross-refs."""
import argparse
import json
import re
import sys
import urllib.request
from datetime import date

ECFR_BASE = "https://www.ecfr.gov/api/versioner/v1/full/{date}/title-{title}.xml"


def fetch(title: int, part: int, on_date: str | None = None) -> str:
    if on_date is None:
        on_date = date.today().isoformat()
    url = ECFR_BASE.format(date=on_date, title=title) + f"?part={part}"
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip, deflate"})
    with urllib.request.urlopen(req) as r:
        raw = r.read()
        ce = r.headers.get("Content-Encoding", "")
    if "gzip" in ce or raw[:2] == b"\\x1f\\x8b":
        import gzip
        raw = gzip.decompress(raw)
    return raw.decode("utf-8")


def _text(node) -> str:
    return "".join(node.itertext()).strip()


def _flatten_table(tbl) -> dict:
    # returns {headers: [...], rows: [{key, values:{header:val}}]}
    thead = tbl.find("THEAD")
    header_rows = thead.findall("TR") if thead is not None else []
    # reconstruct leaf column headers accounting for rowspan/colspan
    # build grid
    grid = []  # list of list of (text, rowspan, colspan)
    for tr in header_rows:
        row = []
        for th in tr.findall("TH"):
            rs = int(th.get("rowspan", "1"))
            cs = int(th.get("colspan", "1"))
            row.append((_text(th), rs, cs))
        grid.append(row)
    # determine number of columns
    ncols = 0
    for row in grid:
        w = sum(c[2] for c in row)
        if w > ncols:
            ncols = w
    # fill a 2D array of header text per (row,col), carrying rowspan down
    # First, expand each row to ncols with None placeholders
    expanded = [[None] * ncols for _ in grid]
    # carryover from previous rows
    carry = [[None] * ncols for _ in grid]  # text carried by rowspan
    for ri, row in enumerate(grid):
        ci = 0
        for text, rs, cs in row:
            while ci < ncols and (expanded[ri][ci] is not None or carry[ri][ci] is not None):
                ci += 1
            for c in range(ci, ci + cs):
                expanded[ri][c] = text
                for r in range(ri + 1, ri + rs):
                    if r < len(expanded):
                        carry[r][c] = text
            ci += cs
    # apply carry where expanded is None
    for ri in range(len(expanded)):
        for c in range(ncols):
            if expanded[ri][c] is None and carry[ri][c] is not None:
                expanded[ri][c] = carry[ri][c]
    # leaf headers = last row
    if expanded:
        headers = [expanded[-1][c] if expanded[-1][c] is not None else "" for c in range(ncols)]
    else:
        headers = []
    # fallback
    if not any(headers):
        headers = []
    tbody = tbl.find("TBODY")
    rows = []
    if tbody is not None:
        for tr in tbody.findall("TR"):
            cells = [_text(td) for td in tr.findall("TD")]
            if not cells:
                continue
            key = cells[0]
            vals = {}
            for i, h in enumerate(headers[1:], start=1):
                if i < len(cells) and h:
                    vals[h] = cells[i]
            rows.append({"key": key, "values": vals})
    return {"headers": headers, "rows": rows}


def parse_sections(xml: str, target: str | None = None, inline: bool = True) -> dict:
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)
    # collect all DIV8 sections
    sections = {}
    tables = {}
    for div in root.iter():
        if div.tag in ("DIV8", "DIV9"):
            n = div.get("N")
            if not n:
                continue
            head = div.find("HEAD")
            title = _text(head) if head is not None else ""
            paras = [_text(p) for p in div.findall("P")]
            # tables
            tbls = []
            for t in div.iter("TABLE"):
                tbls.append(_flatten_table(t))
            # store
            if div.tag == "DIV8":
                sections[n] = {"citation": n, "heading": title, "paragraphs": paras, "tables": tbls}
            else:
                tables[n] = {"name": n, "heading": title, "tables": tbls}
    # part-level tables (DIV9 not inside section) already in tables
    # flatten: any DIV9 tables at part level
    part_tables = []
    for div in root.iter("DIV9"):
        n = div.get("N")
        head = div.find("HEAD")
        title = _text(head) if head is not None else ""
        tbls = [_flatten_table(t) for t in div.iter("TABLE")]
        part_tables.append({"id": n, "heading": title, "tables": tbls})

    # resolve target
    if target:
        # target like "117.13"
        sec = sections.get(target)
        if sec is None:
            raise KeyError(f"section {target} not found")
        bundle = {"section": sec, "target": target}
    else:
        bundle = {"sections": sections}

    # inline cross-references: find "§ 117.xx" or "Table X" in text
    def collect_refs(text: str):
        refs = set(re.findall(r"§\s*\d+\.\d+", text))
        tblrefs = set(re.findall(r"Tables? [A-Z]", text))
        for m in re.finditer(r"or ([A-Z]) (?:of this part|of this chapter)", text):
            tblrefs.add("Table " + m.group(1))
        return refs, tblrefs

    if inline and target:
        sec = bundle["section"]
        alltext = sec["heading"] + " " + " ".join(sec["paragraphs"])
        refs, tblrefs = collect_refs(alltext)
        resolved = []
        for r in sorted(refs):
            num = r.replace("§", "").strip()
            if num in sections and num != target:
                resolved.append({"ref": r, "citation": num, "resolved": sections[num]})
        # tables referenced
        resolved_tables = []
        for t in tblrefs:
            letter = t[-1]
            key = "Table " + letter
            for pt in part_tables:
                if key in (pt["heading"] or "") or key in (pt["id"] or ""):
                    if pt not in resolved_tables:
                        resolved_tables.append(pt)
        bundle["inlined_cross_references"] = resolved
        bundle["inlined_tables"] = resolved_tables
        bundle["all_part_tables"] = part_tables

    bundle["fetched"] = {"title": 14, "part": 117}
    return bundle


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", type=int, default=14)
    ap.add_argument("--part", type=int, default=117)
    ap.add_argument("--section", default="117.13")
    ap.add_argument("--date", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    xml = fetch(args.title, args.part, args.date)
    bundle = parse_sections(xml, target=args.section, inline=True)
    out = json.dumps(bundle, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w") as f:
            f.write(out)
        print(f"wrote {args.out}")
    else:
        print(out)


if __name__ == "__main__":
    main()
