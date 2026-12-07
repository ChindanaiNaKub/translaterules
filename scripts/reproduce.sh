#!/usr/bin/env bash
# Reproduce translaterules verification from a locked environment.
# Usage: bash scripts/reproduce.sh   (run from anywhere; script finds the repo root)
# Prereq: python3 -m pip install -r requirements.txt
# What it runs, all offline with canned fixtures (no model server, no network):
#   1. full pytest suite
#   2. logic gate on the approved 117.13 engine pack
#   3. mutation gate (5/5 corruptions must be caught)
#   4. blind-loop gate on MockProvider fixtures (15/15 boundary tests)
#   5. solver smoke over replay pairings (expects valid pairings/legal counts)
# Side-effect note: the solver CLI rewrites data/irops_results.json and the
# blind loop rewrites data/signoff_117_13.json plus data/manifest.json
# (currently byte-identical on this tree). The script backs those files up
# and restores them so the command leaves data/ with no diff.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> pytest"
python3 -m pytest -q --cov=src --cov-report=term-missing

echo "==> logic gate (117.13 engine pack)"
python3 src/checks/logic_checks.py data/engine_117_13.json

echo "==> mutation gate"
python3 src/tests/mutation_test.py

echo "==> blind-loop gate (mock fixtures)"
cp data/signoff_117_13.json /tmp/translaterules_signoff_bak.json
cp data/manifest.json /tmp/translaterules_manifest_bak.json
cp data/irops_results.json /tmp/translaterules_irops_bak.json
restore_outputs() {
  cp /tmp/translaterules_signoff_bak.json data/signoff_117_13.json
  cp /tmp/translaterules_manifest_bak.json data/manifest.json
  cp /tmp/translaterules_irops_bak.json data/irops_results.json
}
trap restore_outputs EXIT
python3 src/tests/run_blind_loop.py

echo "==> solver smoke"
python3 src/solver/irops_solver.py > /tmp/translaterules_solver_out.json
restore_outputs
trap - EXIT
python3 - <<'EOF'
import json
out = json.load(open("/tmp/translaterules_solver_out.json"))
assert isinstance(out.get("pairings"), int) and isinstance(out.get("legal"), int), out
assert out["pairings"] > 0, out
print(f"solver ok: {out['pairings']} pairings, {out['legal']} legal")
EOF

echo "==> data outputs unchanged (solver/blind loop leave no diff)"
git status --short data/
test -z "$(git status --short data/)" || { echo "reproduce dirtied data/ outputs" >&2; exit 1; }

echo "REPRODUCE PASSED"
