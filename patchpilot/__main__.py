"""Command line:  python -m patchpilot fix <project_dir> [--apply]"""
import argparse
import sys

from .agent import PatchPilot

C = {"g": "\033[32m", "r": "\033[31m", "y": "\033[33m", "b": "\033[36m", "d": "\033[2m", "x": "\033[0m"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="patchpilot", description="Autonomous bug-fixing agent for Python projects")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fix", help="find and fix failing tests")
    f.add_argument("project")
    f.add_argument("--apply", action="store_true", help="write verified fixes back to the project")
    f.add_argument("--budget", type=int, default=400, help="max candidate patches to test")
    a = ap.parse_args(argv)
    pp = PatchPilot(a.project, max_candidates=a.budget)
    done = None
    try:
        for e in pp.run():
            t = e["type"]
            if t == "observe":
                print(f"{C['b']}● observe{C['x']}  {e['passed']} passed, {e['failed']} failed")
                for fl in e["failures"]:
                    print(f"   {C['r']}✗ {fl['name']}{C['x']}  {C['d']}{fl['error']}{C['x']}")
            elif t == "localise":
                print(f"{C['b']}● localise{C['x']} round {e['round']} – most suspicious lines (Ochiai):")
                for r in e["ranking"][:5]:
                    print(f"   {r['score']:.2f}  {r['file']}:{r['line']}  {C['d']}{r['code']}{C['x']}")
            elif t == "hypothesis" and e["accepted"]:
                print(f"   {C['g']}✓ candidate{C['x']} {e['file']}:{e['line']}  {e['reason']}  fixes {len(e['fixed'])} test(s)")
            elif t == "commit":
                p = e["patch"]
                print(f"{C['g']}● commit{C['x']}   {p['file']}:{p['line']}\n   {C['r']}- {p['before'].strip()}{C['x']}\n"
                      f"   {C['g']}+ {p['after'].strip()}{C['x']}   ({e['remaining']} failing left)")
            elif t in ("done", "error"):
                done = e
                print(f"{C['g'] if e.get('success') else C['y']}● {e.get('text')}{C['x']}  "
                      f"{e.get('tried', 0)} candidates verified in {e.get('seconds', 0)} s")
        if done and done.get("success") and pp.patches:
            if a.apply:
                print("Applied to:", ", ".join(pp.apply()))
            else:
                print(f"\n{pp.diff()}\nRun again with --apply to write these fixes.")
    finally:
        pp.cleanup()
    return 0 if done and done.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
