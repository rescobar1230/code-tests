"""Row INT-01: the interface drift check reports drift and passes on a clean copy."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from bench.config import repo_root

ROOT = repo_root()


def _copy(repo: Path) -> None:
    for relative in ("scripts/check_interfaces.py", "tests/conftest.py"):
        (repo / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, repo / relative)
    for relative in ("docs/blueprint/s1/interfaces", "src/bench", "tests/fakes"):
        shutil.copytree(ROOT / relative, repo / relative)


def _run(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(repo / "scripts" / "check_interfaces.py")],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def test_int_01_check_interfaces_reports_drift(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _copy(repo)
    impl = repo / "src" / "bench" / "config.py"
    iface = repo / "docs" / "blueprint" / "s1" / "interfaces" / "bench" / "config.py"
    clean = _run(repo)
    assert clean.returncode == 0
    assert clean.stdout == ""
    with impl.open("a", encoding="utf-8") as handle:
        handle.write('\n\ndef drift() -> None:\n    """D."""\n')
    drifted = _run(repo)
    assert drifted.returncode == 1
    assert drifted.stdout == (
        f"{impl}: unexpected docstring drift not declared in {iface}\n"
        f"{impl}: unexpected function drift not declared in {iface}\n"
    )
