import json, sys
sys.path.insert(0, "src")
from checks.logic_checks import check_limits

def test_no_issues():
    pack = json.load(open("data/engine_117_13.json"))
    assert check_limits(pack) == []
