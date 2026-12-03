"""Row SHT-01: files that Sheets fix verbatim match the repository."""

from __future__ import annotations

from bench.config import repo_root

ROOT = repo_root()
S = ROOT / "docs" / "blueprint" / "s1" / "tests"
FILES = (
    ("sandbox.md", "docker/proxy/addon.py"),
    ("sandbox.md", "docker/collector/config.yaml"),
    ("sandbox.md", "docker/harness/Dockerfile"),
    ("omp.md", "docker/harness/omp-config.yml"),
    ("catalog.md", "catalog/probes/smoke-edit/probe.toml"),
    ("catalog.md", "catalog/probes/smoke-edit/fixture/greeting.txt"),
    ("catalog.md", "catalog/probes/smoke-edit/check/check.sh"),
)
FENCE = "`" * 3


def _block(sheet: str, path: str) -> bytes:
    lines = (S / sheet).read_text(encoding="utf-8").split("\n")
    heading = "## omp-config.yml" if sheet == "omp.md" else f"### `{path}`"
    start = lines.index(heading)
    opening = next(i for i in range(start + 1, len(lines)) if lines[i].startswith(FENCE))
    closing = lines.index(FENCE, opening + 1)
    return ("\n".join(lines[opening + 1 : closing]) + "\n").encode("utf-8")


def test_sht_01_sheet_blocks_match_files() -> None:
    for sheet, path in FILES:
        assert _block(sheet, path) == (ROOT / path).read_bytes(), path
