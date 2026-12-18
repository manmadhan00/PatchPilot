import os
import shutil

from patchpilot.agent import PatchPilot
from patchpilot.localize import ochiai
from patchpilot.mutate import file_candidates, line_mutants
from patchpilot.runner import TestRun, run_tests

SHOP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples", "shop")


def test_mutants_never_touch_strings_and_stay_valid():
    assert line_mutants('    s = "a < b"  # x < y\n') == []
    news = [m[0].strip() for m in line_mutants("    if total > 100 and member:\n")]
    assert "if total >= 100 and member:" in news and "if total > 100 or member:" in news
    assert all(c["source"] for c in file_candidates("def f(x):\n    return x + 1\n", 2))


def test_ochiai_ranks_the_line_only_failing_tests_run_highest():
    run = TestRun(tests=[{"name": "a", "passed": False, "lines": [["m.py", 3], ["m.py", 1]]},
                         {"name": "b", "passed": True, "lines": [["m.py", 1], ["m.py", 2]]}])
    top = ochiai(run)[0]
    assert (top["file"], top["line"], top["score"]) == ("m.py", 3, 1.0)


def test_sandbox_reports_failures_on_example():
    r = run_tests(SHOP)
    assert len(r.failed) == 4 and len(r.passed) == 10


def test_agent_fixes_all_seeded_bugs_and_never_edits_the_original(tmp_path):
    proj = tmp_path / "shop"
    shutil.copytree(SHOP, proj)
    before = (proj / "src/shop/pricing.py").read_text()
    pp = PatchPilot(str(proj))
    events = list(pp.run())
    done = events[-1]
    assert done["type"] == "done" and done["success"] and len(done["patches"]) == 3
    assert (proj / "src/shop/pricing.py").read_text() == before          # nothing written until apply()
    pp.apply()
    assert run_tests(str(proj)).ok
    pp.cleanup()


def test_patch_that_breaks_a_passing_test_is_rejected(tmp_path):
    proj = tmp_path / "p"
    (proj / "tests").mkdir(parents=True)
    (proj / "m.py").write_text("def f(x):\n    return x - 1\n")
    (proj / "tests" / "test_m.py").write_text(
        "from m import f\n\ndef test_a():\n    assert f(2) == 3\n\ndef test_b():\n    assert f(0) == 1\n")
    pp = PatchPilot(str(proj))
    events = list(pp.run())
    assert events[-1]["success"] and pp.patches[0]["after"].strip() == "return x + 1"
    assert all(not e["broken"] for e in events if e["type"] == "hypothesis" and e["accepted"])
    pp.cleanup()
