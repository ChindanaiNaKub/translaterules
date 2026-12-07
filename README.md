# translaterules

Offline rule compiler: eCFR XML -> typed JSON rule -> IROPS engine pack.

Pattern: run a small local model safely in a regulated domain. The LLM compiles
regulation text into structured rules; deterministic checks, mutation tests, and a
hash-locked sign-off bundle guard correctness. Nothing executes without sign-off.

## Reproduce (locked environment)

Tested on Python 3.14. One command reproduces every offline gate from
pinned dependencies (no container; nothing to maintain beyond pip):

```bash
python3 -m pip install -r requirements.txt
bash scripts/reproduce.sh
```

The script runs the pytest suite (44 tests, with a coverage report), the 117.13 logic gate, the
mutation gate (5/5 caught), the blind loop on mock fixtures (15/15
boundary tests), and a solver smoke over the replay pairings, then
verifies the data outputs are left with no diff. It backs up and
restores the solver and blind-loop outputs so the command leaves
data/ untouched. No model server or network access is needed; the
local-model benchmark stays opt-in (see below). CI runs the same script
on every push and pull request.

## Scope expansion

- Add sections: 117.15, 117.19, 117.21, 117.27, 117.29.
- Add domains: rest beyond 117, duty limits, cumulative limits.
- Add deeper evals: real model runs, more mutations, cross-section checks.

## What it catches

- 5 mutation types: table shift, stripped cross-reference, paraphrased quote,
  swapped segment columns, dropped clause.
- Manifest hash lock blocks solver execution on unapproved rule changes.
- Decision traces cite exact 14 CFR sections for every interacting rule.

## Benchmark

Local Qwen2.5-3B-Instruct (Q4_K_M, `scripts/run_local_model.sh`) passes the
section blind loop for § 117.23 and § 117.25: compile on real model output,
schema plus verbatim/crossref/coverage/precedence gates, bounded repair
(max 3, fragment patch for mechanical keys then full-object repair),
then deterministic temporal boundary oracles (exact-limit pass, over-limit
fail). Grammar-constrained decoding is used for the first compile only:
it suppresses the optional `temporal_checks` key, so repair runs in plain
JSON mode with harness-side validation. See `data/benchmark_results.json`
for the recorded rerun (first-pass, post-repair, boundary, attempts) and
`tests/test_llm_validation.py` for the mock replay of the captured packs
in `data/fixtures/llm_outputs_117_2{3,5}.json`.

## Local model

- Download: `hf download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir ~/.local/share/translaterules/models`
- Serve: `scripts/run_local_model.sh`
- Default runner now uses local model. Cloud use needs `ALLOW_CLOUD_LLM=1`.

## Run

- Fetch bundle: `python3 src/resolver/ecfr_resolver.py --section 117.13 --date 2026-12-02 --out data/bundle_117_13.json`
- Render text: `python3 src/resolver/bundle_renderer.py data/bundle_117_13.json --out data/bundle_117_13.txt`
- Build compiled: `python3 scripts/build_compiled.py`
- Compile to engine: `python3 src/compiler/compile_to_engine.py data/compiled_117_13.json --out data/engine_117_13.json`
- Logic checks: `python3 src/checks/logic_checks.py data/engine_117_13.json`
- Blind loop: `python3 src/tests/run_blind_loop.py`
- Mutation: `python3 src/tests/mutation_test.py`
- Tests: `python3 -m pytest`
