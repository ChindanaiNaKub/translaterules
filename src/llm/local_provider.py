#!/usr/bin/env python3
"""Local open-weight provider (OpenAI-compatible localhost endpoint)."""
import json, os, urllib.request

class LocalProvider:
    def __init__(self, base=None, model=None):
        self.base = (base or os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")).rstrip("/")
        self.model = model or os.environ.get("LOCAL_LLM_MODEL", "llama3.1")

    def complete(self, system, user, schema=None):
        body = {"model": self.model, "messages": [{"role": "system", "content": system},
                                                 {"role": "user", "content": user}],
                "temperature": 0}
        if schema is not None:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "rule", "schema": schema, "strict": True}}
        req = urllib.request.Request(self.base + "/chat/completions",
                                    data=json.dumps(body).encode(),
                                    headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.loads(r.read())
        return data["choices"][0]["message"]["content"]
