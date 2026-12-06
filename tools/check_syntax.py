"""Static syntax check for every Python file in the project.

Runs with Blender's bundled Python (or any Python 3.8+):

    python tools/check_syntax.py
"""

import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"__pycache__", ".git", "assets", "decor_library"}


def iter_python_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if name.endswith(".py"):
                yield os.path.join(dirpath, name)


def main():
    failures = 0
    for path in iter_python_files():
        rel = os.path.relpath(path, ROOT)
        try:
            with open(path, encoding="utf-8") as handle:
                source = handle.read()
            ast.parse(source, filename=path)
        except SyntaxError as exc:
            failures += 1
            print("SYNTAX ERROR %s:%s: %s" % (rel, exc.lineno, exc.msg))
        except UnicodeDecodeError as exc:
            failures += 1
            print("ENCODING ERROR %s: %s" % (rel, exc))
        else:
            print("OK %s (%d lines)" % (rel, len(source.splitlines())))
    print("")
    print("RESULT: %s" % ("all files parse" if failures == 0 else "%d file(s) failed" % failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
