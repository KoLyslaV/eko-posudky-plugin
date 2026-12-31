#!/usr/bin/env python3
"""Release check: report names that a plugin script uses but never defines (the NameError that 0.8.2 shipped in ndop.py).

Usage: check_names.py [scripts_dir]   (default: this directory, including collect/). Exit code 1 if any name is undefined.
Over-approximates what is defined (any binding anywhere in the file counts), so it has no false alarms, only misses scoping mistakes.
"""
import ast
import builtins
import sys
from pathlib import Path


def undefined(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    known = set(dir(builtins)) | {"__file__", "__name__", "__doc__"}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            known.add(n.name)
        elif isinstance(n, ast.arg):
            known.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            known.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            known.update((a.asname or a.name).split(".")[0] for a in n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            known.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            known.update(n.names)
    return sorted({(n.id, n.lineno) for n in ast.walk(tree)
                   if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in known}, key=lambda x: x[1])


def main(root):
    bad = 0
    for p in sorted(Path(root).rglob("*.py")):
        for name, line in undefined(p):
            print(f"{p}:{line}: undefined name {name}")
            bad += 1
    print(f"check_names: {bad} undefined name(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent))
