"""Counts what three gregoreo checks find in one tree; prints one JSON line.

Runs inside gregoreo's dev container (Linux, the gates' platform), in a tree
unpacked from `git archive`; measure.sh puts it there. The checks run with
one fixed configuration whatever the commit's own pyproject.toml says:

* mypy (the image's pinned 2.5.0) with the options of ADR 0068: strict,
  warn_unreachable and the ten extra error codes, over gregoreo/ alone;
  `--config-file /dev/null` keeps the commit's own [tool.mypy] out;
* ruff `--isolated --select SLF001` over tests/ and bench/ (private-member
  accesses) and `--select S101` over gregoreo/ (asserts).

It also counts the `union-attr` errors that sit in a function nested in
another function, since mypy's narrowing of an `x | None` stops at a
closure in some shapes.
"""

import ast
import json
import pathlib
import re
import subprocess
import sys

VENV = "/opt/venv/bin"
EXTRA_CODES = [
    "ignore-without-code", "redundant-expr", "truthy-bool", "possibly-undefined",
    "redundant-self", "unused-awaitable", "explicit-override", "mutable-override",
    "deprecated", "exhaustive-match",
]
ERROR = re.compile(r"^(?P<path>[^:]+):(?P<line>\d+): error: .*\[(?P<code>[a-z-]+)\]$")


def nested_lines(path):
    """Line numbers that lie in a function defined inside another function."""
    tree = ast.parse(pathlib.Path(path).read_bytes())
    inside = set()

    def walk(node, depth):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if depth >= 1:
                    inside.update(range(child.lineno, child.end_lineno + 1))
                walk(child, depth + 1)
            else:
                walk(child, depth)

    walk(tree, 0)
    return inside


def ruff(rule, dirs):
    dirs = [d for d in dirs if pathlib.Path(d).is_dir()]
    if not dirs:
        return 0
    out = subprocess.run([f"{VENV}/ruff", "check", "--isolated", "--select", rule,
                          "--output-format", "json", *dirs],
                         capture_output=True, text=True).stdout
    return len(json.loads(out))


def main():
    commit = sys.argv[1]
    lines = sum(p.read_bytes().count(b"\n") for p in pathlib.Path("gregoreo").rglob("*.py"))
    cmd = [f"{VENV}/mypy", "--config-file", "/dev/null", "--python-version", "3.14",
           "--strict", "--warn-unreachable", "--explicit-package-bases",
           "--cache-dir", "/tmp/mypy-cache", "--no-pretty", "--show-error-codes"]
    for code in EXTRA_CODES:
        cmd += ["--enable-error-code", code]
    out = subprocess.run([*cmd, "gregoreo"], capture_output=True, text=True).stdout
    errors = [m for m in map(ERROR.match, out.splitlines()) if m]
    codes = {}
    for m in errors:
        codes[m["code"]] = codes.get(m["code"], 0) + 1
    union = [m for m in errors if m["code"] == "union-attr"]
    nested = {}
    in_closure = sum(int(m["line"]) in nested.setdefault(m["path"], nested_lines(m["path"]))
                     for m in union)
    print(json.dumps({
        "commit": commit,
        "lines": lines,
        "mypy": len(errors),
        "mypy_files": len({m["path"] for m in errors}),
        "union_attr": len(union),
        "union_attr_in_closure": in_closure,
        "slf001": ruff("SLF001", ["tests", "bench"]),
        "s101": ruff("S101", ["gregoreo"]),
        "codes": dict(sorted(codes.items())),
        "mypy_version": subprocess.run([f"{VENV}/mypy", "--version"], capture_output=True,
                                       text=True).stdout.strip(),
        "ruff_version": subprocess.run([f"{VENV}/ruff", "--version"], capture_output=True,
                                       text=True).stdout.strip(),
    }))


main()
