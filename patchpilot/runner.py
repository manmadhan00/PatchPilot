"""Sandboxed test execution: every run happens in a fresh Python subprocess with a time limit,
so a mutant that loops forever or crashes the interpreter cannot take the agent down."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field

WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_worker.py")


@dataclass
class TestRun:
    __test__ = False          # not a pytest test class
    tests: list[dict] = field(default_factory=list)
    timed_out: bool = False
    crashed: str = ""

    @property
    def passed(self) -> set[str]:
        return {t["name"] for t in self.tests if t["passed"]}

    @property
    def failed(self) -> set[str]:
        return {t["name"] for t in self.tests if not t["passed"]}

    @property
    def ok(self) -> bool:
        return bool(self.tests) and not self.failed and not self.timed_out and not self.crashed


def run_tests(root: str, timeout: float = 20.0) -> TestRun:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
    try:
        p = subprocess.run([sys.executable, WORKER, root], capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return TestRun(timed_out=True)
    for line in p.stdout.splitlines():
        if line.startswith("__PATCHPILOT__"):
            return TestRun(tests=json.loads(line[len("__PATCHPILOT__"):])["tests"])
    return TestRun(crashed=(p.stderr or p.stdout)[-500:])
