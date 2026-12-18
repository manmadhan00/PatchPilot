"""Search-based program repair: generate small, syntax-valid edits of one source line.

Operators come from the mutation-testing / automated-program-repair literature: relational and arithmetic
operator replacement, off-by-one constants, boolean connective swaps, condition negation, min/max swap.
Edits are made on real tokens (never inside strings or comments) so the rest of the file stays byte-for-byte."""
from __future__ import annotations

import ast
import io
import tokenize

REL = {"<": ["<=", ">", "!="], "<=": ["<", ">="], ">": [">=", "<"], ">=": [">", "<="], "==": ["!="], "!=": ["=="]}
ARI = {"+": ["-"], "-": ["+"], "*": ["/", "//"], "/": ["*", "//"], "//": ["/"], "+=": ["-="], "-=": ["+="], "*=": ["/="]}
NAMES = {"and": ["or"], "or": ["and"], "True": ["False"], "False": ["True"], "min": ["max"], "max": ["min"]}
PRIOR = {"relational": 0, "off-by-one": 1, "negate": 2, "arithmetic": 3, "boolean": 4, "swap": 5}


def _tokens(line: str):
    try:
        return [t for t in tokenize.generate_tokens(io.StringIO(line.rstrip("\n") + "\n").readline)
                if t.type not in (tokenize.NEWLINE, tokenize.NL, tokenize.ENDMARKER)]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return []


def line_mutants(line: str) -> list[tuple[str, str, str]]:
    """Return (new_line, operator_family, description) for every single-token edit of `line`."""
    out, seen = [], set()
    body = line.rstrip("\n")
    nl = line[len(body):]

    def add(new, fam, desc):
        if new != body and new not in seen:
            seen.add(new)
            out.append((new + nl, fam, desc))

    for t in _tokens(body):
        s, e = t.start[1], t.end[1]
        if t.start[0] != 1 or t.end[0] != 1:
            continue
        if t.type == tokenize.OP and t.string in REL:
            for r in REL[t.string]:
                add(body[:s] + r + body[e:], "relational", f"`{t.string}` → `{r}`")
        elif t.type == tokenize.OP and t.string in ARI:
            for r in ARI[t.string]:
                add(body[:s] + r + body[e:], "arithmetic", f"`{t.string}` → `{r}`")
        elif t.type == tokenize.NAME and t.string in NAMES:
            for r in NAMES[t.string]:
                add(body[:s] + r + body[e:], "boolean" if t.string in ("and", "or", "True", "False") else "swap",
                    f"`{t.string}` → `{r}`")
        elif t.type == tokenize.NUMBER and t.string.isdigit():
            n = int(t.string)
            pre = body[:s].rstrip()
            if pre.endswith(("+", "-")) and not pre.endswith(("++", "--")):
                cut = len(pre) - 1
                add(body[:cut].rstrip() + body[e:], "off-by-one", f"remove `{pre[-1]} {n}`")
            for r in ([n + 1, n - 1] if n > 0 else [n + 1]):
                add(body[:s] + str(r) + body[e:], "off-by-one", f"`{n}` → `{r}`")
    # off-by-one around len(...) - a classic loop/index bug
    import re
    if '"' not in body and "'" not in body:
        for m in re.finditer(r"len\([^()]*\)", body):
            for op in (" - 1", " + 1"):
                add(body[:m.end()] + op + body[m.end():], "off-by-one", f"`{m.group(0)}` → `{m.group(0)}{op}`")
    stripped = body.lstrip()
    for kw in ("if ", "elif ", "while "):
        if stripped.startswith(kw) and stripped.endswith(":"):
            ind = body[: len(body) - len(stripped)]
            cond = stripped[len(kw):-1].strip()
            if cond.startswith("not ") and "(" not in cond[:5]:
                add(f"{ind}{kw}{cond[4:]}:", "negate", "remove `not`")
            else:
                add(f"{ind}{kw}not ({cond}):", "negate", "negate condition")
    return out


def file_candidates(source: str, lineno: int) -> list[dict]:
    lines = source.splitlines(keepends=True)
    if not 1 <= lineno <= len(lines):
        return []
    cands = []
    for new, fam, desc in line_mutants(lines[lineno - 1]):
        new_src = "".join(lines[: lineno - 1] + [new] + lines[lineno:])
        try:
            ast.parse(new_src)
        except SyntaxError:
            continue
        cands.append({"line": lineno, "before": lines[lineno - 1].rstrip("\n"), "after": new.rstrip("\n"),
                      "family": fam, "desc": desc, "source": new_src})
    cands.sort(key=lambda c: PRIOR[c["family"]])
    return cands
