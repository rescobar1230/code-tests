"""Run records on disk and the Suite report."""

from __future__ import annotations

from pathlib import Path

from bench.model import RunRecord, SuiteResult

RUN_RECORD_FILE = "run.json"
SUITE_REPORT_FILE = "report.md"


def write_record(record: RunRecord, run_dir: Path) -> Path:
    """Write ``record`` as ``<run_dir>/run.json`` and return the path.

    JSON object with the dataclass field names in declaration order; enums as
    their values; tuples as arrays; ``headline`` as a nested object; two-space
    indent; trailing newline; UTF-8.
    """
    raise NotImplementedError


def read_record(path: Path) -> RunRecord:
    """Read a ``run.json`` written by ``write_record``; the round trip is lossless."""
    raise NotImplementedError


def render_suite(result: SuiteResult) -> str:
    """Render the Suite report as Markdown: a title line, a blank line, one table row per Run."""
    raise NotImplementedError


def write_suite_report(result: SuiteResult, suite_dir: Path) -> Path:
    """Write ``render_suite(result)`` to ``<suite_dir>/report.md`` and return the path."""
    raise NotImplementedError
