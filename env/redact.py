#!/usr/bin/env python3
"""Regex redaction for proprietary content before it reaches any model."""
import re, sys, argparse

PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
    (re.compile(r"\b(?:sk|pk|api|token|secret)[-_][A-Za-z0-9]{16,}\b", re.I), "[SECRET]"),
    (re.compile(r"\b[A-Z]{2,}\d{4,}\b"), "[ID]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
]

def redact(text: str) -> str:
    for pat, repl in PATTERNS:
        text = pat.sub(repl, text)
    return text

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    text = open(args.input).read()
    red = redact(text)
    if args.out:
        open(args.out, "w").write(red)
        print(f"wrote {args.out}")
    else:
        print(red)

if __name__ == "__main__":
    main()
