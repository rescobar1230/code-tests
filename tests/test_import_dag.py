"""Rows SHT-02, SHT-03: `bench` imports match `structure.md` and form a DAG."""

from __future__ import annotations

import ast
import graphlib
import re
from pathlib import Path

from bench.config import repo_root

ROOT = repo_root()
SRC = ROOT / "src"
STRUCTURE = ROOT / "docs" / "blueprint" / "s1" / "structure.md"
HEADING = "## Module boundaries"
NAME = re.compile(r"`(bench(?:\.\w+)*)`")

type Edge = tuple[str, str]


def _module_name(path: Path) -> str:
    parts = path.relative_to(SRC).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _is_bench(name: str) -> bool:
    return name == "bench" or name.startswith("bench.")


def _from_base(module: str, is_package: bool, node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    package = module.split(".") if is_package else module.split(".")[:-1]
    anchor = package[: len(package) - (node.level - 1)]
    return ".".join([*anchor, node.module] if node.module else anchor)


def _code_edges() -> tuple[set[str], set[Edge]]:
    files = {_module_name(p): p for p in sorted((SRC / "bench").rglob("*.py"))}
    edges: set[Edge] = set()
    for module, path in files.items():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = _from_base(module, path.name == "__init__.py", node)
                targets = [
                    f"{base}.{alias.name}" if f"{base}.{alias.name}" in files else base
                    for alias in node.names
                ]
            else:
                continue
            edges.update((module, target) for target in targets if _is_bench(target))
    return set(files), edges


def _table_edges() -> tuple[set[str], set[Edge]]:
    lines = STRUCTURE.read_text(encoding="utf-8").split("\n")
    start = lines.index(HEADING) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    modules: set[str] = set()
    edges: set[Edge] = set()
    for line in lines[start:end]:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 2 or not (match := NAME.fullmatch(cells[0])):
            continue
        module = match.group(1)
        assert module not in modules, f"duplicate row {module}"
        modules.add(module)
        edges.update((module, target) for target in NAME.findall(cells[1]))
    return modules, edges


def _fmt(edges: set[Edge]) -> list[str]:
    return [f"{a} -> {b}" for a, b in sorted(edges)]


def test_sht_02_imports_match_structure_table() -> None:
    code_modules, code = _code_edges()
    table_modules, table = _table_edges()
    assert table_modules == code_modules, (
        f"rows without module: {sorted(table_modules - code_modules)}; "
        f"modules without row: {sorted(code_modules - table_modules)}"
    )
    assert code == table, (
        f"imports not in table: {_fmt(code - table)}; "
        f"table edges not imported: {_fmt(table - code)}"
    )


def test_sht_03_import_graph_is_acyclic() -> None:
    modules, edges = _code_edges()
    graph: dict[str, set[str]] = {module: set() for module in modules}
    for module, target in edges:
        graph[module].add(target)
    try:
        tuple(graphlib.TopologicalSorter(graph).static_order())
    except graphlib.CycleError as error:
        raise AssertionError(f"import cycle: {' -> '.join(error.args[1])}") from error
