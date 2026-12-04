#!/usr/bin/env python3
"""Pluggable LLM runner for compile / blind-test prompts. Egress-blocked safe."""
import os
import json
import argparse

class Provider:
    def complete(self, system: str, user: str) -> str:
        raise NotImplementedError

class MockProvider(Provider):
    def __init__(self, fixture_path: str):
        self.fixture = json.load(open(fixture_path))

    def complete(self, system, user, schema=None):
        # return canned output keyed by prompt kind detected in system
        if "repair" in system.lower():
            return json.dumps(self.fixture["compile"])
        kind = "compile" if "offline rule compiler" in system else "blind"
        return json.dumps(self.fixture[kind])

class OpenAIProvider(Provider):
    def __init__(self):
        if os.environ.get("ALLOW_CLOUD_LLM") != "1":
            raise RuntimeError("cloud LLM disabled; set ALLOW_CLOUD_LLM=1 to use OpenAI")
        self.base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
        self.key = os.environ.get("LLM_API_KEY")
        self.model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
        if not self.key:
            raise RuntimeError("LLM_API_KEY not set")

    def complete(self, system, user, schema=None):
        import urllib.request
        body = {"model": self.model, "messages": [{"role": "system", "content": system},
                                                 {"role": "user", "content": user}],
                "temperature": 0}
        if schema is not None:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "rule", "schema": schema, "strict": True}}
        req = urllib.request.Request(self.base + "/chat/completions",
                                    data=json.dumps(body).encode(),
                                    headers={"Authorization": f"Bearer {self.key}",
                                             "Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            data = json.loads(r.read())
        return data["choices"][0]["message"]["content"]


def run(prompt_file: str, bundle_text: str, provider: Provider) -> str:
    system = open(prompt_file).read()
    return provider.complete(system, bundle_text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--provider", choices=["mock", "openai", "local"], default="local")
    ap.add_argument("--fixture", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.provider == "mock":
        if not args.fixture:
            raise SystemExit("--fixture required for mock")
        prov = MockProvider(args.fixture)
    else:
        if args.provider == "local":
            from llm.local_provider import LocalProvider
            prov = LocalProvider()
        else:
            prov = OpenAIProvider()
    system = open(args.prompt).read()
    user = open(args.bundle).read()
    out = prov.complete(system, user)
    if args.out:
        open(args.out, "w").write(out)
        print(f"wrote {args.out}")
    else:
        print(out)


if __name__ == "__main__":
    main()
