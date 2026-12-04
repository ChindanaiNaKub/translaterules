#!/usr/bin/env python3
"""Local open-weight provider (OpenAI-compatible localhost endpoint)."""
import json, os, urllib.request

class TruncationError(ValueError):
    """Raised when the model response was cut off by the token limit."""

class EmptyCompletionError(ValueError):
    """Raised when the model returned an empty completion."""

def _format_path(path):
    out = ""
    for part in path:
        if isinstance(part, int):
            out += "[{}]".format(part)
        else:
            out = (out + "." + str(part)) if out else str(part)
    return out

class LocalProvider:
    def __init__(self, base=None, model=None):
        self.base = (base or os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:8080/v1")).rstrip("/")
        self.model = model or os.environ.get("LOCAL_LLM_MODEL", "qwen2.5-3b-instruct")

    def _verify_citation_required(self, schema):
        defs = schema.get("$defs", {}) or schema.get("definitions", {})
        for name in ("table", "clause"):
            d = defs.get(name)
            if isinstance(d, dict):
                if "citation" not in (d.get("required") or []):
                    raise ValueError("schema {} missing citation in required".format(name))

    def complete(self, system, user, schema=None):
        if schema is not None:
            self._verify_citation_required(schema)
        body = {"model": self.model, "messages": [{"role": "system", "content": system},
                                                 {"role": "user", "content": user}],
                "temperature": 0,
                "max_tokens": int(os.environ.get("LOCAL_LLM_MAX_TOKENS", "4096"))}
        if schema is not None:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "rule", "schema": schema, "strict": True}}
        req = urllib.request.Request(self.base + "/chat/completions",
                                    data=json.dumps(body).encode(),
                                    headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.loads(r.read())
        choice = data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise TruncationError("response truncated: finish_reason=length; bump -c (ctx-size) and max_tokens")
        content = choice["message"]["content"]
        if not content or not str(content).strip():
            raise EmptyCompletionError("local model returned an empty completion (finish_reason={})".format(choice.get("finish_reason")))
        return content
