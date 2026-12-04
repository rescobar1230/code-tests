"""Run records on disk and the Suite report."""

from __future__ import annotations

import dataclasses
import enum
import json
from pathlib import Path

from bench.errors import ReportError
from bench.model import Flag, Headline, RunRecord, SubjectKind, SuiteResult, Verdict

RUN_RECORD_FILE = "run.json"
SUITE_REPORT_FILE = "report.md"

_RUN_RECORD_KEYS = frozenset(field.name for field in dataclasses.fields(RunRecord))
_HEADLINE_KEYS = frozenset(field.name for field in dataclasses.fields(Headline))


def _as_str(value: object, field: str, path: Path) -> str:
    """Return ``value`` as a string, or raise naming ``field`` and ``path``."""
    if not isinstance(value, str):
        raise ReportError(f"{path}: field {field} must be a string")
    return value


def _as_int(value: object, field: str, path: Path) -> int:
    """Return ``value`` as an integer, rejecting ``bool``."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ReportError(f"{path}: field {field} must be an integer")
    return value


def _as_float(value: object, field: str, path: Path) -> float:
    """Return ``value`` as a float, accepting integers and rejecting ``bool``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ReportError(f"{path}: field {field} must be a number")
    return float(value)


def _as_optional_str(value: object, field: str, path: Path) -> str | None:
    """Return ``value`` as a string or ``None``."""
    if value is None:
        return None
    return _as_str(value, field, path)


def _as_optional_int(value: object, field: str, path: Path) -> int | None:
    """Return ``value`` as an integer or ``None``, rejecting ``bool``."""
    if value is None:
        return None
    return _as_int(value, field, path)


def _as_enum[StrEnumT: enum.StrEnum](
    value: object,
    field: str,
    path: Path,
    enum_type: type[StrEnumT],
) -> StrEnumT:
    """Return ``value`` as ``enum_type``, or raise naming ``field`` and ``path``."""
    text = _as_str(value, field, path)
    try:
        return enum_type(text)
    except ValueError as exc:
        raise ReportError(f"{path}: field {field} has unknown value {text!r}") from exc


def _as_flags(value: object, path: Path) -> tuple[Flag, ...]:
    """Return ``value`` as a tuple of ``Flag`` members."""
    if not isinstance(value, list):
        raise ReportError(f"{path}: field flags must be an array")
    return tuple(_as_enum(item, "flags", path, Flag) for item in value)


def _as_headline(value: object, path: Path) -> Headline:
    """Return ``value`` as a ``Headline``, or raise naming ``path`` or the field."""
    if not isinstance(value, dict):
        raise ReportError(f"{path}: field headline must be an object")
    if set(value) != _HEADLINE_KEYS:
        keys = sorted(_HEADLINE_KEYS)
        raise ReportError(f"{path}: field headline must have exactly the keys {keys}")
    return Headline(
        wall_seconds=_as_float(value["wall_seconds"], "wall_seconds", path),
        tokens_total=_as_int(value["tokens_total"], "tokens_total", path),
        egress_requests=_as_int(value["egress_requests"], "egress_requests", path),
    )


def _escape_cell(value: str) -> str:
    """Return ``value`` with every ``|`` escaped for a Markdown table cell."""
    return value.replace("|", "\\|")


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
    path = run_dir / RUN_RECORD_FILE
    text = json.dumps(dataclasses.asdict(record), indent=2, ensure_ascii=False)
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    except OSError as exc:
        raise ReportError(f"{path}: cannot write run record: {exc}") from exc
    return path


def read_record(path: Path) -> RunRecord:
    """Read a ``run.json`` written by ``write_record``; the round trip is lossless.

    Raises ``ReportError`` whose message holds ``str(path)`` when the file is
    missing or unreadable, is not UTF-8, is not JSON, or is not an object with
    exactly the keys ``write_record`` writes (``headline`` likewise). A field of
    the wrong type or an unknown enum value also raises, and the message names
    the field. ``bool`` is never accepted where an ``int`` is expected; an
    integer ``wall_seconds`` is accepted and returned as ``float``.
    """
    try:
        text = path.read_bytes().decode("utf-8")
    except OSError as exc:
        raise ReportError(f"{path}: cannot read run record: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise ReportError(f"{path}: run record is not UTF-8") from exc
    decoded: object
    try:
        decoded = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ReportError(f"{path}: run record is not JSON") from exc
    if not isinstance(decoded, dict):
        raise ReportError(f"{path}: run record must be a JSON object")
    if set(decoded) != _RUN_RECORD_KEYS:
        keys = sorted(_RUN_RECORD_KEYS)
        raise ReportError(f"{path}: run record must have exactly the keys {keys}")
    return RunRecord(
        suite_id=_as_str(decoded["suite_id"], "suite_id", path),
        run_id=_as_str(decoded["run_id"], "run_id", path),
        subject_id=_as_str(decoded["subject_id"], "subject_id", path),
        kind=_as_enum(decoded["kind"], "kind", path, SubjectKind),
        harness=_as_str(decoded["harness"], "harness", path),
        verdict=_as_enum(decoded["verdict"], "verdict", path, Verdict),
        flags=_as_flags(decoded["flags"], path),
        fault=_as_optional_str(decoded["fault"], "fault", path),
        started_at=_as_str(decoded["started_at"], "started_at", path),
        ended_at=_as_str(decoded["ended_at"], "ended_at", path),
        harness_exit_code=_as_optional_int(decoded["harness_exit_code"], "harness_exit_code", path),
        harness_error=_as_optional_str(decoded["harness_error"], "harness_error", path),
        check_exit_code=_as_optional_int(decoded["check_exit_code"], "check_exit_code", path),
        headline=_as_headline(decoded["headline"], path),
    )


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
    lines = [
        f"# Suite {result.suite_id}",
        "",
        "| Run | Subject | Kind | Harness | Verdict | Flags | Fault | Wall s | Tokens | Egress |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for record in result.records:
        flags = ", ".join(flag.value for flag in record.flags) or "-"
        fault = "-" if record.fault is None else record.fault
        cells = (
            record.run_id,
            record.subject_id,
            record.kind.value,
            record.harness,
            record.verdict.value,
            flags,
            fault,
            f"{record.headline.wall_seconds:.1f}",
            str(record.headline.tokens_total),
            str(record.headline.egress_requests),
        )
        lines.append("| " + " | ".join(_escape_cell(cell) for cell in cells) + " |")
    return "\n".join(lines) + "\n"


def write_suite_report(result: SuiteResult, suite_dir: Path) -> Path:
    """Write ``render_suite(result)`` to ``<suite_dir>/report.md`` and return the path.

    UTF-8; creates ``suite_dir`` and its parents when missing; replaces an
    existing file. An ``OSError`` creating the directory or writing the file
    raises ``ReportError`` ``<path>: cannot write Suite report: <error>``,
    where ``<path>`` is the report path and ``<error>`` is ``str()`` of the
    ``OSError``.
    """
    path = suite_dir / SUITE_REPORT_FILE
    text = render_suite(result)
    try:
        suite_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError as exc:
        raise ReportError(f"{path}: cannot write Suite report: {exc}") from exc
    return path
