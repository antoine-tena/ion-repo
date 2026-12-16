"""The tracked source files over the line limit, and the Python functions over theirs.

Usage: python3 -I sizes.py [--file-lines 300] [--function-lines 30] [folder…]

Generated, vendored, minified and migration files are left out. A function's docstring does not
count, and a test gets 10 more lines. JavaScript, TypeScript and Vue functions are not read here:
ESLint's `max-lines-per-function` lists them.
"""

import argparse
import ast
import subprocess
import sys
from pathlib import Path

SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".astro", ".svelte"}
SUFFIXES |= {".css", ".rs", ".java"}
SKIPPED_FOLDERS = {"migrations", "node_modules", "vendor", "dist", "build"}
TEST_EXTRA_LINES = 10


def tracked(folders: list[str]) -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", *folders], capture_output=True, text=True, check=True
    )
    names = [name for name in listed.stdout.split("\0") if name]
    if not names:
        sys.exit(f"sizes.py: no tracked file under {' '.join(folders)} (a folder of the scope?)")
    generated = marked_generated(names)
    return [
        Path(name)
        for name in names
        if Path(name).suffix in SUFFIXES
        and name not in generated
        and not SKIPPED_FOLDERS.intersection(Path(name).parts)
        and ".min." not in name
        and not name.endswith(".d.ts")
        and Path(name).is_file()
    ]


def marked_generated(names: list[str]) -> set[str]:
    """The files `.gitattributes` marks `linguist-generated`."""
    checked = subprocess.run(
        ["git", "check-attr", "-z", "--stdin", "linguist-generated"],
        input="\0".join(names),
        capture_output=True,
        text=True,
        check=True,
    )
    fields = checked.stdout.split("\0")
    triples = zip(fields[0::3], fields[2::3], strict=False)
    return {name for name, value in triples if value in ("set", "true")}


def long_functions(path: Path, text: str, limit: int) -> list[tuple[int, str]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    ceiling = limit + (TEST_EXTRA_LINES if path.name.startswith("test_") else 0)
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        length = node.end_lineno - node.lineno + 1
        if ast.get_docstring(node) is not None:
            docstring = node.body[0]
            length -= docstring.end_lineno - docstring.lineno + 1
        if length > ceiling:
            found.append((length, f"{path}:{node.lineno} {node.name}"))
    return found


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file-lines", type=int, default=300)
    parser.add_argument("--function-lines", type=int, default=30)
    parser.add_argument("folders", nargs="*", default=["."])
    arguments = parser.parse_args()
    files, functions = [], []
    for path in tracked(arguments.folders):
        text = path.read_text(encoding="utf-8", errors="replace")
        length = len(text.splitlines())
        if length > arguments.file_lines:
            files.append((length, str(path)))
        if path.suffix == ".py":
            functions += long_functions(path, text, arguments.function_lines)
    for title, found in (("files", files), ("Python functions", functions)):
        print(f"{len(found)} {title} over the limit")
        for length, where in sorted(found, reverse=True):
            print(f"{length:6d}  {where}")


if __name__ == "__main__":
    main()
