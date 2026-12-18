<div align="center">

# 🛠️ PatchPilot
### An autonomous AI agent that finds, fixes and *proves* fixes for bugs in Python code

![CI](https://github.com/manmadhan00/PatchPilot/actions/workflows/ci.yml/badge.svg) ![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![LLM](https://img.shields.io/badge/LLM-Ollama%20%7C%20OpenAI-black) ![License](https://img.shields.io/badge/license-MIT-blue)

![PatchPilot dashboard](docs/dashboard.jpg)
</div>

## Why
AI coding assistants write patches that *look* right. PatchPilot only keeps a patch that the project's own test suite proves right. It combines three ideas from software-engineering research into one agent:

1. **Spectrum-based fault localisation (Ochiai):** run every test with line coverage and rank the lines executed mostly by failing tests.
2. **Hypothesis generation:** an optional LLM (local Ollama or any OpenAI-compatible API) proposes a fix for the top suspect. A search engine also generates small, syntax-checked edits from automated-program-repair research: relational and arithmetic operators, off-by-one, boolean connectives, condition negation and min/max.
3. **Sandboxed verification:** every hypothesis is applied to a throw-away copy and the whole suite is re-run in a separate process with a time limit. A patch is accepted only if it makes failing tests pass **and breaks none that were passing**.

The loop repeats, so several independent bugs are fixed one after another. The original project is never touched until you choose `--apply`.

```mermaid
flowchart LR
  O[👁 Observe<br/>run tests in sandbox] --> L[🎯 Localise<br/>Ochiai suspiciousness]
  L --> H[💡 Hypothesise<br/>LLM proposal + search-based edits]
  H --> V[🧪 Verify<br/>re-run full suite, reject regressions]
  V -->|accepted| C[✅ Commit patch]
  C -->|tests still failing| O
  V -->|rejected| H
```

## Benchmark
`python -m bench.run_bench` injects 17 realistic bugs into a statistics library. The agent repairs each one using only the visible tests. **Held-out hidden tests** then check whether the patch is truly correct or only fits the visible tests (overfitting, a known problem in program repair).

| Result | Value |
|---|---|
| In-scope bugs fixed **correctly** (pass hidden tests) | **12 / 12** |
| All bugs exposed by the tests: plausible / correct | 13 / 15 · 12 / 15 |
| Overfitted patch caught by hidden tests | 1 (B17) |
| Bugs the visible tests never exposed | 2 (nothing to repair) |
| Median candidates verified per bug | 5 |
| Median time per bug | 0.26 s |

Out-of-scope bugs (wrong variable, wrong literal, missing call) need the LLM strategy. They are reported honestly rather than hidden.

## Quick start
```bash
pip install -r requirements.txt
python -m patchpilot fix examples/shop          # see the diff
python -m patchpilot fix examples/shop --apply  # write the verified fixes
```
On the bundled `examples/shop` store project it finds and fixes 3 independent bugs (a boundary `>` vs `>=`, a pagination off-by-one and an `and`/`or` mix-up) in about 2 seconds after verifying ~60 candidates.

**Dashboard:** double-click `run.bat` (Windows) or run `uvicorn app.main:app --port 8300`. You can watch the heat-map of suspicious lines, every hypothesis, and the final diff live, or upload your own zipped project with a `tests/` folder.

**Use an LLM:** copy `.env.example` to `.env`, set `LLM_PROVIDER=ollama` and run `ollama pull qwen2.5-coder:7b`. The model's proposal is tried first, and the test suite still decides.

## How it is built
| Module | Responsibility |
|---|---|
| `patchpilot/_worker.py` | Runs inside the sandbox subprocess: discovers `test_*` functions, runs each with a line tracer (`sys.settrace`), reports pass/fail, assertion location and coverage. |
| `patchpilot/runner.py` | Starts the worker with a timeout, so infinite loops or crashes in a mutant cannot hang the agent. |
| `patchpilot/localize.py` | Ochiai suspiciousness ranking. |
| `patchpilot/mutate.py` | Token-level edit operators (never inside strings or comments) with AST validation. |
| `patchpilot/llm.py` | Optional LLM proposer with strict JSON output. |
| `patchpilot/agent.py` | Observe → Localise → Hypothesise → Verify → Commit loop, multi-bug repair, unified diff, apply. |
| `app/` | FastAPI + Server-Sent Events dashboard. |
| `bench/` | Bug-injection benchmark with held-out tests. |

## Tests
`python -m pytest -q` covers the mutation operators, Ochiai ranking, sandbox runner, full multi-bug repair, and rejection of patches that cause regressions. GitHub Actions runs the tests and the benchmark on every push.

## Limitations
PatchPilot repairs bugs that are a small edit away and that the tests expose. It does not invent new logic; that is what the LLM strategy is for. Test code runs on your machine, so only use it on projects you trust.

---
Built by **Madhan V** — B.Tech AI & Data Science.
