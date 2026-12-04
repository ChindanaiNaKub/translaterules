# Environment isolation

- Public eCFR prototyping: use data/ and prompts/ with network access to eCFR only.
- Internal docs (manuals, engine schemas, union rules): redact first via env/redact.py, then run in a network-isolated namespace via env/run_isolated.sh so no egress occurs.
- Never mix internal content into data/ public fixtures.
- Use a local model endpoint (LLM_BASE_URL pointing at localhost) inside the isolated namespace.
