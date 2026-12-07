#!/usr/bin/env python3
"""Incremental eCFR diff watcher: hash bundles, recompile changed sections."""
import json, hashlib, subprocess, sys, os

SECTIONS = ["117.3", "117.13", "117.19", "117.23", "117.25"]
HASH_FILE = "data/bundle_hashes.json"
MANIFEST_FILE = "data/manifest.json"

def hash_bundle(path):
    data = json.load(open(path))
    blob = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()

def _signoff_path(s):
    num = s.replace(".", "_")
    return "data/signoff_{}.json".format(num)

def _compiled_path(s):
    num = s.replace(".", "_")
    if s == "117.13":
        return "data/engine_117_13.json"
    return "data/compiled_{}.json".format(num)

def main():
    stored = {}
    if os.path.exists(HASH_FILE):
        stored = json.load(open(HASH_FILE))
    manifest = {"sections": {}}
    if os.path.exists(MANIFEST_FILE):
        try:
            manifest = json.load(open(MANIFEST_FILE))
        except (OSError, ValueError):
            manifest = {"sections": {}}
    manifest.setdefault("sections", {})
    changed = []
    for s in SECTIONS:
        out = "data/bundle_{}.json".format(s.replace(".", "_"))
        subprocess.run([sys.executable, "src/resolver/ecfr_resolver.py", "--section", s, "--date", "2026-12-02", "--out", out], check=True)
        newh = hash_bundle(out)
        oldh = stored.get(s)
        if oldh != newh:
            changed.append(s)
            print("CHANGED: {}".format(s))
            if s in manifest["sections"]:
                manifest["sections"][s]["approved"] = False
        else:
            print("unchanged: {}".format(s))
        stored[s] = newh
        sp = _signoff_path(s)
        cp = _compiled_path(s)
        entry = manifest["sections"].get(s, {})
        entry.setdefault("approved", os.path.exists(sp))
        if os.path.exists(cp):
            try:
                d = json.load(open(cp))
                entry["compiled_hash"] = hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            except (OSError, ValueError):
                entry["compiled_hash"] = hashlib.sha256(open(cp, "rb").read()).hexdigest()
        entry["source_xml_hash"] = newh
        if os.path.exists(sp):
            try:
                d = json.load(open(sp))
                entry["signoff_hash"] = hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            except (OSError, ValueError):
                entry["signoff_hash"] = hashlib.sha256(open(sp, "rb").read()).hexdigest()
        entry["approved"] = entry.get("approved", False) and os.path.exists(sp) and os.path.exists(cp)
        manifest["sections"][s] = entry
    json.dump(stored, open(HASH_FILE, "w"), indent=2)
    json.dump(manifest, open(MANIFEST_FILE, "w"), indent=2)
    print("changed sections:", changed)
    for s in changed:
        print("  -> recompile needed for {}".format(s))

if __name__ == "__main__":
    main()
