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

    Non-ASCII characters are written as themselves (``ensure_ascii=False``).
    ``None`` is ``null``; an empty tuple is ``[]``; a non-empty array puts one
    element per line. Floats use Python's shortest ``repr`` (``42.0``,
    ``41.96``). Creates ``run_dir`` and its parents when missing and replaces
    an existing ``run.json``.
    """
    raise NotImplementedError


def read_record(path: Path) -> RunRecord:
    """Read a ``run.json`` written by ``write_record``; the round trip is lossless.

    Raises ``ReportError`` whose message holds ``str(path)`` when the file is
    missing or unreadable, is not UTF-8, is not JSON, or is not an object with
    exactly the keys ``write_record`` writes (``headline`` likewise). A field of
    the wrong type or an unknown enum value also raises, and the message names
    the field. ``bool`` is never accepted where an ``int`` is expected; an
    integer ``wall_seconds`` is accepted and returned as ``float``.
    """
    raise NotImplementedError


def render_suite(result: SuiteResult) -> str:
    """Render the Suite report as Markdown: a title line, a blank line, one table row per Run.

    Exact layout, every line ending with a newline::

        # Suite <suite_id>

        | Run | Subject | Kind | Harness | Verdict | Flags | Fault | Wall s | Tokens | Egress |
        |---|---|---|---|---|---|---|---|---|---|
        | <run> | <subj> | <kind> | <harn> | <verd> | <flags> | <fault> | <wall> | <tok> | <egr> |

    One row per record in ``result.records`` order; no rows when it is empty.
    Cells, in header order: ``run_id``, ``subject_id``, ``kind``, ``harness``,
    ``verdict``, flags, fault, wall, ``headline.tokens_total``,
    ``headline.egress_requests``. Enums render as their values. ``<flags>``
    joins the flag values with ``", "``, or is ``-`` when there are none.
    ``<fault>`` is ``-`` when ``None``. ``<wall>`` is ``headline.wall_seconds``
    with one decimal (``f"{x:.1f}"``); integers are plain. A backslash is
    written before every ``|`` inside a cell value.
    """
    raise NotImplementedError


def write_suite_report(result: SuiteResult, suite_dir: Path) -> Path:
    """Write ``render_suite(result)`` to ``<suite_dir>/report.md`` and return the path.

    UTF-8; creates ``suite_dir`` and its parents when missing; replaces an
    existing file. An ``OSError`` creating the directory or writing the file
    raises ``ReportError`` ``<path>: cannot write Suite report: <error>``,
    where ``<path>`` is the report path and ``<error>`` is ``str()`` of the
    ``OSError``.
    """
    raise NotImplementedError
