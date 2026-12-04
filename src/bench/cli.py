"""The ``bench`` command line; the composition root.

Usage::

    bench run (--probes | --probe ID [--probe ID ...]) [--harness NAME]

``--harness`` defaults to ``omp``. On success ``run`` writes the Suite report,
prints it to stdout followed by a line ``report: <path>``, and exits 0 whatever
the Runs' verdicts. A ``BenchError`` prints ``bench: <message>`` to stderr and
exits 1. Usage errors exit 2 (``argparse``).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from bench import scheduler
from bench.adapters import default_adapters
from bench.catalog import list_probes, load_probe
from bench.config import catalog_root, check_secrets, repo_root, runs_root
from bench.errors import BenchError, CatalogError, ConfigError
from bench.model import Adapter, ProbeSpec, RunRecord, SuiteResult
from bench.report import render_suite, write_suite_report


def _utc_now() -> datetime:
    """Return the current time in UTC."""
    return datetime.now(UTC)


def _build_parser() -> argparse.ArgumentParser:
    """Return the ``bench`` argument parser."""
    parser = argparse.ArgumentParser(prog="bench")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run", help="run one Suite")
    selector = run.add_mutually_exclusive_group(required=True)
    selector.add_argument("--probes", action="store_true", help="run every Probe in the catalog")
    selector.add_argument("--probe", action="append", metavar="ID", help="run one Probe id")
    run.add_argument("--harness", default="omp", metavar="NAME", help="Harness Adapter name")
    return parser


def _load_probes(args: argparse.Namespace, catalog_dir: Path) -> tuple[ProbeSpec, ...]:
    """Return the selected Probes in command-line order, each id once."""
    if args.probes:
        probes = list_probes(catalog_dir)
        if not probes:
            raise CatalogError(f"no probes in {catalog_dir / 'probes'}")
        return probes
    probe_ids: list[str] = list(args.probe)
    seen: set[str] = set()
    selected: list[ProbeSpec] = []
    for probe_id in probe_ids:
        if probe_id in seen:
            continue
        seen.add(probe_id)
        selected.append(load_probe(catalog_dir, probe_id))
    return tuple(selected)


def _run_command(
    args: argparse.Namespace,
    adapters: Mapping[str, Adapter],
    clock: Callable[[], datetime],
    environ: Mapping[str, str],
    err: TextIO,
) -> tuple[SuiteResult, Path]:
    """Execute steps 1 to 5 of ``main`` and return the Suite and its report path."""
    harness = args.harness
    adapter = adapters.get(harness)
    if adapter is None:
        available = ", ".join(sorted(adapters))
        raise ConfigError(f"unknown harness {harness} (available: {available})")
    catalog_dir = catalog_root(environ)
    probes = _load_probes(args, catalog_dir)
    check_secrets(adapter.required_secrets, environ)
    suite_id = scheduler.new_suite_id(clock())
    specs = scheduler.plan_suite(suite_id, probes, runs_root(environ))
    records: list[RunRecord] = []
    for spec in specs:
        err.write(f"bench: {spec.run_id} started\n")
        record = scheduler.run_suite(
            suite_id, (spec,), adapter, environ, repo_root(), clock
        ).records[0]
        records.append(record)
        err.write(f"bench: {spec.run_id} {record.verdict}\n")
    result = SuiteResult(suite_id, tuple(records))
    report_path = write_suite_report(result, runs_root(environ) / suite_id)
    return result, report_path


def _strerror(exc: OSError) -> str:
    """Return the operating-system message for ``exc``."""
    return exc.strerror or str(exc)


def _stdout_error(exc: OSError) -> BenchError:
    """Return the ``BenchError`` for a failed stdout write or flush."""
    return BenchError(f"cannot write to stdout: {_strerror(exc)}")


def _write_error_line(err: TextIO, exc: BenchError) -> None:
    """Write one ``bench: <message>`` line to ``err``."""
    err.write(f"bench: {exc}\n")


class _StdoutRecorder:
    """Record the first ``OSError`` a write to ``out`` raises.

    ``argparse`` catches and drops an ``OSError`` raised while it prints help,
    so ``main`` records it here and reports it after parsing.
    """

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self.error: OSError | None = None

    def write(self, text: str) -> int:
        """Write ``text``, remembering the first ``OSError``."""
        if self.error is not None:
            return 0
        try:
            return self._stream.write(text)
        except OSError as exc:
            self.error = exc
            return 0

    def flush(self) -> None:
        """Flush the stream, remembering the first ``OSError``."""
        if self.error is not None:
            return
        try:
            self._stream.flush()
        except OSError as exc:
            self.error = exc


def _finish(out: _StdoutRecorder, err: TextIO, code: int) -> int:
    """Flush ``out``; report its first write failure as one stderr line."""
    out.flush()
    if out.error is not None:
        _write_error_line(err, _stdout_error(out.error))
        return 1
    return code


def main(
    argv: Sequence[str],
    environ: Mapping[str, str],
    out: TextIO,
    err: TextIO,
    adapters: Mapping[str, Adapter] | None = None,
    now: Callable[[], datetime] | None = None,
) -> int:
    """Run the CLI and return the exit code.

    ``adapters`` defaults to ``default_adapters(Path.home(), repo_root())``;
    ``now`` defaults to the current UTC time.

    The parser's ``prog`` is ``bench``; its help goes to ``out`` and its usage
    errors to ``err``. ``main`` never raises ``SystemExit``: it returns the
    parser's exit status (0 after ``--help``, 2 on a usage error). ``--probe``
    may repeat; ids keep command-line order and a repeated id runs once.
    ``bench run`` then does, in this order, so the first failing step decides
    the message and nothing is created on disk before step 5:

    1. Pick ``adapters[--harness]``; an unknown name raises ``ConfigError``
       ``unknown harness <name> (available: <names sorted, joined by ", ">)``.
    2. Load the Probes from ``catalog_root(environ)``: ``--probes`` uses
       ``list_probes`` and raises ``CatalogError``
       ``no probes in <catalog_dir>/probes`` when it is empty; ``--probe``
       uses ``load_probe`` per id.
    3. ``check_secrets(adapter.required_secrets, environ)``.
    4. ``suite_id = new_suite_id(now())``, the first call of ``now``; then
       ``plan_suite(suite_id, probes, runs_root(environ))``.
    5. For each RunSpec in order: write ``bench: <run_id> started`` to ``err``,
       call ``run_suite(suite_id, (spec,), adapter, environ, repo_root(), now)``,
       write ``bench: <run_id> <verdict>`` to ``err``. Then
       ``write_suite_report(SuiteResult(suite_id, <all records>),
       runs_root(environ) / suite_id)``.
    6. Write ``render_suite(result)``, then ``report: <path>`` and a newline,
       to ``out``, where ``<path>`` is ``str()`` of the written report path.

    ``out`` is flushed before returning. An ``OSError`` writing or flushing
    ``out`` becomes ``BenchError`` ``cannot write to stdout: <strerror>`` and
    exits 1, overriding any other exit code. This holds whatever ``out``'s
    buffering, including help and usage text the parser writes to ``out``
    (``argparse`` drops an ``OSError`` raised while it prints, so ``main``
    records the first one itself). A write failure on ``err`` is out of scope
    for Slice 1: no exit code or output is fixed for it.
    """
    clock = _utc_now if now is None else now
    parser = _build_parser()
    recorder = _StdoutRecorder(out)
    try:
        with contextlib.redirect_stdout(recorder), contextlib.redirect_stderr(err):
            args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        return _finish(recorder, err, code)
    try:
        active_adapters = (
            default_adapters(Path.home(), repo_root()) if adapters is None else adapters
        )
        result, report_path = _run_command(args, active_adapters, clock, environ, err)
        recorder.write(render_suite(result) + f"report: {report_path}\n")
    except BenchError as exc:
        _write_error_line(err, exc)
        return _finish(recorder, err, 1)
    return _finish(recorder, err, 0)


def _configure_stream(stream: TextIO) -> None:
    """Reconfigure a text stream to UTF-8 with ``surrogateescape`` when possible."""
    if isinstance(stream, io.TextIOWrapper):
        stream.reconfigure(encoding="utf-8", errors="surrogateescape")


def _silence_stdout() -> None:
    """Point stdout's descriptor at the null device so shutdown flushes nothing."""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
    except OSError:
        return
    try:
        with contextlib.suppress(OSError, ValueError):
            os.dup2(devnull, sys.stdout.fileno())
    finally:
        os.close(devnull)


def entry() -> None:
    """Console-script entry.

    Calls ``sys.exit(main(sys.argv[1:], os.environ, sys.stdout, sys.stderr))``.

    First reconfigures ``sys.stdout`` and ``sys.stderr`` to
    ``encoding="utf-8", errors="surrogateescape"``, so output is UTF-8 under any
    locale and undecodable argv bytes are written back unchanged. When ``main``
    returns 1 after a stdout write failure, ``os.devnull`` is ``dup2``-ed over
    stdout's descriptor so the interpreter's shutdown flush prints nothing.
    """
    _configure_stream(sys.stdout)
    _configure_stream(sys.stderr)
    code = main(sys.argv[1:], os.environ, sys.stdout, sys.stderr)
    if code == 1:
        try:
            sys.stdout.flush()
        except OSError:
            _silence_stdout()
    sys.exit(code)
