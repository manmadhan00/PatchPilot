"""The PatchPilot agent loop:  OBSERVE → LOCALISE → HYPOTHESISE → VERIFY → COMMIT, repeated until green.

1. Observe     run the test suite in a sandbox, collect pass/fail and per-test line coverage
2. Localise    rank lines by Ochiai suspiciousness (spectrum-based fault localisation)
3. Hypothesise ask the LLM for a fix (optional) and generate search-based candidate edits for the top lines
4. Verify      apply each candidate to a sandbox copy and re-run the tests: a patch is accepted only if it makes
               failing tests pass AND breaks no test that was passing (no overfitting to one test)
5. Commit      keep the accepted patch and start the next round, so several independent bugs are fixed one by one
Every step is emitted as an event, so the CLI and the dashboard can show exactly how the agent reasoned."""
from __future__ import annotations

import difflib
import os
import shutil
import tempfile
import time
from typing import Iterator

from . import llm
from .localize import ochiai
from .mutate import file_candidates
from .runner import run_tests

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".git", ".venv", "node_modules", ".pytest_cache")


def _ev(kind: str, **kw) -> dict:
    return {"type": kind, "t": round(time.time(), 3), **kw}


def _func_context(src: str, line: int, radius: int = 12) -> str:
    lines = src.splitlines()
    a, b = max(0, line - radius), min(len(lines), line + radius)
    return "\n".join(f"{i + 1:4d}: {lines[i]}" for i in range(a, b))


class PatchPilot:
    def __init__(self, project: str, top_lines: int = 10, max_candidates: int = 400, max_rounds: int = 6,
                 time_budget: float = 240.0):
        self.project = os.path.abspath(project)
        self.top_lines, self.max_candidates, self.max_rounds, self.time_budget = top_lines, max_candidates, max_rounds, time_budget
        self.work = tempfile.mkdtemp(prefix="patchpilot_")
        shutil.copytree(self.project, self.work, dirs_exist_ok=True, ignore=IGNORE)
        self.patches: list[dict] = []
        self.tried = 0

    # ---------------------------------------------------------------- helpers
    def _read(self, rel: str) -> str:
        with open(os.path.join(self.work, rel), encoding="utf-8") as f:
            return f.read()

    def _write(self, rel: str, text: str) -> None:
        with open(os.path.join(self.work, rel), "w", encoding="utf-8") as f:
            f.write(text)

    def _verify(self, rel: str, new_src: str, base) -> tuple[bool, dict]:
        """Apply a candidate in the sandbox, run tests, restore. Returns (acceptable, info)."""
        old = self._read(rel)
        self._write(rel, new_src)
        try:
            run = run_tests(self.work, timeout=15)
        finally:
            self._write(rel, old)
        self.tried += 1
        if run.timed_out or run.crashed or not run.tests:
            return False, {"fixed": [], "broken": ["timeout/crash"], "run": run}
        fixed = sorted(base.failed & run.passed)
        broken = sorted(base.passed & run.failed)
        return bool(fixed) and not broken, {"fixed": fixed, "broken": broken, "run": run}

    # ---------------------------------------------------------------- main loop
    def run(self) -> Iterator[dict]:
        t0 = time.time()
        base = run_tests(self.work)
        yield _ev("observe", passed=len(base.passed), failed=len(base.failed),
                  failures=[{"name": t["name"], "error": t["error"]} for t in base.tests if not t["passed"]],
                  model=llm.name())
        if base.crashed or base.timed_out:
            yield _ev("error", text="The test suite could not run: " + (base.crashed or "timed out"))
            return
        if base.ok:
            yield _ev("done", success=True, text="All tests already pass — nothing to fix.", patches=[], tried=0,
                      seconds=round(time.time() - t0, 2))
            return
        for rnd in range(1, self.max_rounds + 1):
            ranking = ochiai(base)[: self.top_lines]
            yield _ev("localise", round=rnd, ranking=[{**r, "code": self._read(r["file"]).splitlines()[r["line"] - 1].strip()}
                                                       for r in ranking])
            accepted = None
            # Strategy 1: LLM hypothesis (if a model is configured)
            if llm.available() and ranking:
                top = ranking[0]
                src = self._read(top["file"])
                ctx = (f"File {top['file']}:\n{_func_context(src, top['line'])}\n\nMost suspicious lines: "
                       f"{[r['line'] for r in ranking[:4] if r['file'] == top['file']]}\n\nFailing tests:\n" +
                       "\n".join(f"- {t['name']}: {t['error']}" for t in base.tests if not t["passed"]))
                prop = llm.propose(ctx)
                if prop:
                    lines = src.splitlines(keepends=True)
                    ln = prop["line"]
                    if 1 <= ln <= len(lines):
                        new = "".join(lines[: ln - 1] + [prop["fixed"].rstrip("\n") + "\n"] + lines[ln:])
                        ok, info = self._verify(top["file"], new, base)
                        yield _ev("hypothesis", source="llm", file=top["file"], line=ln, before=lines[ln - 1].rstrip("\n"),
                                  after=prop["fixed"], reason=prop.get("reason", ""), accepted=ok,
                                  fixed=info["fixed"], broken=info["broken"])
                        if ok:
                            accepted = {"file": top["file"], "line": ln, "before": lines[ln - 1].rstrip("\n"),
                                        "after": prop["fixed"].rstrip("\n"), "desc": prop.get("reason", "LLM fix"),
                                        "family": "llm", "source": new, **info}
            # Strategy 2: search-based repair over the suspicious lines
            if not accepted:
                best_partial = None
                for r in ranking:
                    if self.tried >= self.max_candidates or time.time() - t0 > self.time_budget:
                        break
                    src = self._read(r["file"])
                    for c in file_candidates(src, r["line"]):
                        if self.tried >= self.max_candidates or time.time() - t0 > self.time_budget:
                            break
                        ok, info = self._verify(r["file"], c["source"], base)
                        yield _ev("hypothesis", source="search", file=r["file"], line=c["line"], before=c["before"],
                                  after=c["after"], reason=c["desc"], accepted=ok, fixed=info["fixed"], broken=info["broken"],
                                  score=r["score"])
                        if ok and len(info["fixed"]) == len(base.failed):
                            accepted = {**c, "file": r["file"], **info}
                            break
                        if ok and (not best_partial or len(info["fixed"]) > len(best_partial["fixed"])):
                            best_partial = {**c, "file": r["file"], **info}
                    if accepted:
                        break
                accepted = accepted or best_partial
            if not accepted:
                yield _ev("done", success=False, text=f"No verified patch found within budget ({self.tried} candidates tried).",
                          patches=self._public_patches(), tried=self.tried, seconds=round(time.time() - t0, 2))
                return
            self._write(accepted["file"], accepted["source"])
            base = accepted["run"]
            patch = {k: accepted[k] for k in ("file", "line", "before", "after", "desc", "family", "fixed")}
            self.patches.append(patch)
            yield _ev("commit", round=rnd, patch=patch, remaining=len(base.failed))
            if base.ok:
                break
        yield _ev("done", success=base.ok, text="All tests pass ✔" if base.ok else "Some tests still fail.",
                  patches=self._public_patches(), diff=self.diff(), tried=self.tried, seconds=round(time.time() - t0, 2))

    def _public_patches(self) -> list[dict]:
        return list(self.patches)

    def diff(self) -> str:
        out = []
        for rel in sorted({p["file"] for p in self.patches}):
            with open(os.path.join(self.project, rel), encoding="utf-8") as f:
                a = f.read().splitlines(keepends=True)
            b = self._read(rel).splitlines(keepends=True)
            out.extend(difflib.unified_diff(a, b, f"a/{rel}", f"b/{rel}"))
        return "".join(out)

    def apply(self) -> list[str]:
        """Write the verified fixes back to the real project."""
        files = sorted({p["file"] for p in self.patches})
        for rel in files:
            shutil.copy(os.path.join(self.work, rel), os.path.join(self.project, rel))
        return files

    def cleanup(self) -> None:
        shutil.rmtree(self.work, ignore_errors=True)
