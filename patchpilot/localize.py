"""Spectrum-based fault localisation (SBFL).

For every executed line we count how many failing / passing tests ran it and score it with the Ochiai formula
    susp = ef / sqrt(F * (ef + ep))
Lines run mostly by failing tests rise to the top - the same idea used in research tools such as GZoltar."""
from __future__ import annotations

import math
from collections import Counter

from .runner import TestRun


def ochiai(run: TestRun) -> list[dict]:
    F = len(run.failed)
    if not F:
        return []
    ef, ep = Counter(), Counter()
    for t in run.tests:
        for f, ln in t["lines"]:
            (ef if not t["passed"] else ep)[(f, ln)] += 1
    out = []
    for key in set(ef) | set(ep):
        e_f, e_p = ef[key], ep[key]
        if not e_f:
            continue
        s = e_f / math.sqrt(F * (e_f + e_p))
        out.append({"file": key[0], "line": key[1], "score": round(s, 4), "failed_hits": e_f, "passed_hits": e_p})
    out.sort(key=lambda d: (-d["score"], d["file"], d["line"]))
    return out
