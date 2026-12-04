import json, sys
sys.path.insert(0, "src")
import importlib.util

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

vc = load("src/checks/verbatim_check.py", "vc")
cc = load("src/checks/crossref_check.py", "cc")
cov = load("src/checks/clause_coverage_check.py", "cov")

def test_117_23_checks():
    c = json.load(open("data/compiled_117_23.json"))
    b = json.load(open("data/bundle_117_23.json"))
    assert vc.check(c, b) == []
    assert cov.check(c, b) == []

def test_117_25_checks():
    c = json.load(open("data/compiled_117_25.json"))
    b = json.load(open("data/bundle_117_25.json"))
    assert vc.check(c, b) == []
    assert cov.check(c, b) == []