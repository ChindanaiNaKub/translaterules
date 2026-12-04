# translaterules

Offline rule compiler: eCFR XML -> typed JSON rule -> IROPS engine pack.

Pattern: run a small local model safely in a regulated domain. The LLM compiles
regulation text into structured rules; deterministic checks, mutation tests, and a
hash-locked sign-off bundle guard correctness. Nothing executes without sign-off.

## Reproduce

```bash
python3 -m pytest          # suite: 27 tests (cross_section 13, evaluator 2, logic 1, schema 2, sections 2, solver 7)
python3 src/solver/irops_solver.py   # runs from any directory; writes data/irops_results.json
```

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

Local model (TinyLlama 1.1B Q4) cold-start compilation of § 117.23 and § 117.25
failed at the grammar-decoding boundary (HTTP 400), exposing that strict JSON
grammars stall on these sections. See `data/benchmark_results.json`.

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
