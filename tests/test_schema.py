import json, jsonschema, sys

def test_compiled_schema():
    jsonschema.validate(json.load(open("data/compiled_117_13.json")), json.load(open("schema/rule.schema.json")))

def test_engine_schema():
    jsonschema.validate(json.load(open("data/engine_117_13.json")), json.load(open("schema/engine.schema.json")))
