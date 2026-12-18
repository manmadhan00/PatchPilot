"""Optional LLM patch proposer (Ollama or any OpenAI-compatible API).

The model sees the most suspicious function, the failing tests and their errors, and must answer with a
replacement for one line. Its proposal is treated exactly like a search candidate: applied to a sandbox copy
and accepted only if the test suite proves it - the LLM can suggest, but only tests can approve."""
from __future__ import annotations

import json
import os
import re

import httpx

_env = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
if os.path.exists(_env):
    for _l in open(_env, encoding="utf-8"):
        if "=" in _l and not _l.lstrip().startswith("#"):
            _k, _v = _l.strip().split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

PROVIDER = os.getenv("LLM_PROVIDER", "none").lower()
SYSTEM = ("You are an expert Python debugger. You get a function, the suspicious line numbers and failing test errors. "
          'Reply ONLY with JSON: {"line": <line number to change>, "fixed": "<the full corrected line, same indentation>", '
          '"reason": "<one sentence>"}')


def available() -> bool:
    return PROVIDER in ("ollama", "openai")


def name() -> str:
    return {"ollama": "ollama:" + os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b"),
            "openai": "openai:" + os.getenv("OPENAI_MODEL", "gpt-4o-mini")}.get(PROVIDER, "search-based repair only")


def propose(context: str) -> dict | None:
    try:
        if PROVIDER == "ollama":
            r = httpx.post(os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat", timeout=120,
                           json={"model": os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b"), "stream": False, "format": "json",
                                 "options": {"temperature": 0},
                                 "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": context}]})
            text = r.json()["message"]["content"]
        elif PROVIDER == "openai":
            r = httpx.post(os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1") + "/chat/completions", timeout=90,
                           headers={"Authorization": "Bearer " + os.getenv("OPENAI_API_KEY", "")},
                           json={"model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"), "temperature": 0,
                                 "response_format": {"type": "json_object"},
                                 "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": context}]})
            text = r.json()["choices"][0]["message"]["content"]
        else:
            return None
        m = re.search(r"\{.*\}", text, re.S)
        d = json.loads(m.group(0)) if m else None
        return d if d and isinstance(d.get("line"), int) and isinstance(d.get("fixed"), str) else None
    except Exception:
        return None
