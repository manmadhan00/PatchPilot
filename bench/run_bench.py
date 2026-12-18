"""Benchmark PatchPilot on 17 seeded real-world-style bugs:   python -m bench.run_bench

For every bug: copy the clean subject, inject the bug, let the agent repair it using ONLY the visible tests,
then run the held-out hidden tests on the patched code.
  plausible = visible tests pass after the patch
  correct   = hidden tests pass too (the patch generalises, it is not overfitted to the visible tests)"""
import json
import os
import shutil
import statistics
import tempfile
import time

from patchpilot.agent import PatchPilot
from patchpilot.runner import run_tests

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    bugs = json.load(open(os.path.join(HERE, "bugs.json")))
    rows = []
    for b in bugs:
        subj = os.path.join(HERE, "subjects", b["subject"])
        tmp = tempfile.mkdtemp(prefix="ppbench_")
        shutil.copytree(os.path.join(subj, "src"), os.path.join(tmp, "src"))
        shutil.copytree(os.path.join(subj, "tests"), os.path.join(tmp, "tests"))
        path = os.path.join(tmp, b["file"])
        src = open(path).read()
        assert b["find"] in src, b["id"]
        open(path, "w").write(src.replace(b["find"], b["replace"], 1))
        t0 = time.time()
        pp = PatchPilot(tmp, max_candidates=300, time_budget=90)
        final = None
        for ev in pp.run():
            if ev["type"] == "done":
                final = ev
        plausible = bool(final and final["success"])
        correct = False
        if plausible:
            pp.apply()
            for f in os.listdir(os.path.join(subj, "hidden_tests")):
                shutil.copy(os.path.join(subj, "hidden_tests", f), os.path.join(tmp, "tests", f))
            correct = run_tests(tmp).ok
        rows.append({**b, "plausible": plausible, "correct": correct, "tried": pp.tried, "sec": round(time.time() - t0, 2),
                     "patch": ((final or {}).get("patches") or [{}])[-1].get("after", "").strip() if plausible else "",
                     "exposed": bool(final and final.get("patches") is not None and final.get("tried", 0) > 0)})
        pp.cleanup()
        shutil.rmtree(tmp, ignore_errors=True)
        r = rows[-1]
        status = "not exposed" if plausible and not r["exposed"] else "fixed" if correct else "plausible" if plausible else "not fixed"
        print(f"{b['id']}  {b['category']:30} {status:11} "
              f"{r['tried']:4d} candidates {r['sec']:6.2f}s  {r['patch']}")
    n = len(rows)
    exp = [r for r in rows if r["exposed"] or not r["plausible"]]
    ins = [r for r in exp if "out of scope" not in r["category"]]
    print(f"\nBugs not caught by the visible tests (nothing to repair): {n - len(exp)}"
          f"\nIn-scope bugs fixed correctly: {sum(r['correct'] for r in ins)}/{len(ins)}"
          f"\nAll exposed bugs: plausible {sum(r['plausible'] for r in exp)}/{len(exp)}, correct {sum(r['correct'] for r in exp)}/{len(exp)}"
          f"\nMedian candidates per bug: {statistics.median(r['tried'] for r in rows)}"
          f"\nMedian time per bug: {statistics.median(r['sec'] for r in rows)} s")
    json.dump(rows, open(os.path.join(HERE, "results.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
