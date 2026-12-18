"""Runs inside a sandboxed subprocess: discovers test_* functions, runs each one with a line tracer
and prints a JSON report {tests: [{name, passed, error, lines: [[file, line], ...]}]}."""
import importlib.util
import json
import os
import sys
import traceback


def main(root: str) -> None:
    root = os.path.abspath(root)
    tests_dir = os.path.join(root, "tests")
    for p in (root, os.path.join(root, "src")):
        if os.path.isdir(p):
            sys.path.insert(0, p)
    results = []
    covered: set = set()

    def tracer(frame, event, arg):
        f = frame.f_code.co_filename
        if f.startswith(root) and not f.startswith(tests_dir):
            if event == "line":
                covered.add((os.path.relpath(f, root).replace(os.sep, "/"), frame.f_lineno))
            return tracer
        return None

    for fn in sorted(os.listdir(tests_dir)):
        if not (fn.startswith("test_") and fn.endswith(".py")):
            continue
        spec = importlib.util.spec_from_file_location(fn[:-3], os.path.join(tests_dir, fn))
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except Exception as e:  # a broken import fails every test in the file
            results.append({"name": fn, "passed": False, "error": f"import error: {e!r}", "lines": []})
            continue
        for name in sorted(n for n in dir(mod) if n.startswith("test_") and callable(getattr(mod, n))):
            covered.clear()
            err = None
            sys.settrace(tracer)
            try:
                getattr(mod, name)()
            except AssertionError as e:
                frames = [f for f in traceback.extract_tb(e.__traceback__) if f.filename.startswith(tests_dir)]
                where = f" at line {frames[-1].lineno}: {frames[-1].line}" if frames else ""
                err = "AssertionError" + (f": {e}" if str(e) else "") + where
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
            finally:
                sys.settrace(None)
            results.append({"name": f"{fn[:-3]}::{name}", "passed": err is None, "error": err,
                            "lines": sorted(covered)})
    print("__PATCHPILOT__" + json.dumps({"tests": results}))


if __name__ == "__main__":
    main(sys.argv[1])
