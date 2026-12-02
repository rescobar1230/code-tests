"""Compare blueprint interfaces with their implementations via ``ast``."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTERFACES = ROOT / "docs" / "blueprint" / "s1" / "interfaces"


def _target(interface: Path) -> Path:
    """Return the implementation path mirroring one interface file."""
    relative = interface.relative_to(INTERFACES)
    if relative.parts[0] == "bench":
        return ROOT / "src" / relative
    return ROOT / relative


def _visible(name: str) -> bool:
    """Return whether a name belongs to the public surface."""
    return not name.startswith("_") or (name.startswith("__") and name.endswith("__"))


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Render a function's arguments and return annotation."""
    returns = "" if node.returns is None else ast.unparse(node.returns)
    return f"({ast.unparse(node.args)}) -> {returns}"


def _api(tree: ast.Module) -> dict[str, str]:
    """Return the public surface of a module as comparable strings."""
    api: dict[str, str] = {}
    module_doc = ast.get_docstring(tree)
    if module_doc is not None:
        api["module docstring"] = module_doc
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not _visible(node.name):
                continue
            api[f"function {node.name}"] = _signature(node)
            doc = ast.get_docstring(node)
            if doc is not None:
                api[f"docstring {node.name}"] = doc
        elif isinstance(node, ast.ClassDef):
            if not _visible(node.name):
                continue
            api[f"class {node.name}"] = ""
            doc = ast.get_docstring(node)
            if doc is not None:
                api[f"docstring {node.name}"] = doc
            for child in node.body:
                if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                    if _visible(child.target.id):
                        api[f"field {node.name}.{child.target.id}"] = ast.unparse(child.annotation)
                elif isinstance(child, ast.Assign):
                    for target in child.targets:
                        if isinstance(target, ast.Name) and _visible(target.id):
                            api[f"field {node.name}.{target.id}"] = ast.unparse(child.value)
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not _visible(child.name):
                        continue
                    key = f"method {node.name}.{child.name}"
                    api[key] = _signature(child)
                    method_doc = ast.get_docstring(child)
                    if method_doc is not None:
                        api[f"docstring {node.name}.{child.name}"] = method_doc
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if _visible(node.target.id):
                api[f"constant {node.target.id}"] = ast.unparse(node.annotation)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and _visible(target.id):
                    api[f"constant {target.id}"] = ""
    return api


def _compare(interface: Path, target: Path) -> list[str]:
    """Return the drift lines between one interface and its implementation."""
    expected = _api(ast.parse(interface.read_text(encoding="utf-8")))
    actual = _api(ast.parse(target.read_text(encoding="utf-8")))
    drift = [
        f"{target}: missing {key} declared in {interface}"
        for key in sorted(expected.keys() - actual.keys())
    ]
    drift.extend(
        f"{target}: unexpected {key} not declared in {interface}"
        for key in sorted(actual.keys() - expected.keys())
    )
    drift.extend(
        f"{target}: {key} differs from {interface}"
        for key in sorted(expected.keys() & actual.keys())
        if expected[key] != actual[key]
    )
    return drift


def main() -> int:
    """Check every interface file and return the process exit code."""
    drift: list[str] = []
    for interface in sorted(INTERFACES.rglob("*.py")):
        target = _target(interface)
        if not target.is_file():
            drift.append(f"{target}: missing file mirroring {interface}")
            continue
        drift.extend(_compare(interface, target))
    for line in drift:
        print(line)
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
