"""Rows MAP-01 to MAP-03: no ``OSError`` crosses a public ``bench`` function."""

from __future__ import annotations

import builtins
import errno
import io
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import TracebackType

import pytest
from fakes.fake_adapter import FakeAdapter

from bench import catalog, executor, report, telemetry
from bench.cli import entry, main
from bench.errors import (
    BenchError,
    CatalogError,
    ReportError,
    SandboxError,
    TelemetryError,
)
from bench.model import (
    Adapter,
    ExecResult,
    HarnessContext,
    HarnessInvocation,
    Headline,
    ProbeSpec,
    RunRecord,
    RunSpec,
    SubjectKind,
    SuiteResult,
    Verdict,
)
from bench.sandbox import (
    HOME,
    NO_PROXY,
    OTLP_ENDPOINT,
    PROXY_URL,
    WORKDIR,
    RunPaths,
    Sandbox,
    ensure_harness_image,
)

FIXTURES = Path(__file__).parent / "fixtures"
TEST_CATALOG = FIXTURES / "catalog"
SID = "20261201T180000Z"

REC = RunRecord(
    suite_id=SID,
    run_id="edit-ok-r1",
    subject_id="edit-ok",
    kind=SubjectKind.PROBE,
    harness="fake",
    verdict=Verdict.PASS,
    flags=(),
    fault=None,
    started_at="2026-12-01T18:00:01Z",
    ended_at="2026-12-01T18:00:43Z",
    harness_exit_code=0,
    harness_error=None,
    check_exit_code=0,
    headline=Headline(wall_seconds=41.96, tokens_total=1234, egress_requests=1),
)

# Each fault names the patched callable; ``_inject`` makes it raise
# ``PermissionError(EACCES)`` for one path name.
FAULTS: Mapping[str, tuple[object, str]] = {
    "open": (io, "open"),
    "stat": (Path, "stat"),
    "iterdir": (Path, "iterdir"),
    "mkdir": (Path, "mkdir"),
    "write_text": (Path, "write_text"),
    "copytree": (shutil, "copytree"),
    "docker": (subprocess, "run"),
}


def _inject(monkeypatch: pytest.MonkeyPatch, fault: str, name: str) -> None:
    """Make ``fault`` raise ``PermissionError(EACCES)`` for one path name.

    The ``docker`` fault replaces ``subprocess.run``: the Docker verb ``name``
    raises, every other ``docker`` call succeeds with empty output, so no
    container ever starts.
    """
    owner, attr = FAULTS[fault]
    real = getattr(owner, attr)

    def failing(target: object, *args: object, **kwargs: object) -> object:
        if fault == "docker":
            assert isinstance(target, list)
            if target[1] == name:
                raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), "docker")
            return subprocess.CompletedProcess(target, 0, stdout="", stderr="")
        if isinstance(target, (str, Path)) and Path(target).name == name:
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), str(target))
        return real(target, *args, **kwargs)

    monkeypatch.setattr(owner, attr, failing)
    if fault == "open":
        monkeypatch.setattr(builtins, "open", failing)


def _context() -> HarnessContext:
    return HarnessContext(
        workdir=WORKDIR,
        home=HOME,
        proxy_url=PROXY_URL,
        otlp_endpoint=OTLP_ENDPOINT,
        ca_cert_path="/etc/bench/ca.pem",
        no_proxy=NO_PROXY,
    )


class _OfflineSandbox:
    """Stand-in for ``Sandbox`` in ``bench.executor``: no Docker, empty results."""

    def __init__(self, *args: object) -> None:
        self._paths = next(arg for arg in args if isinstance(arg, RunPaths))

    def __enter__(self) -> _OfflineSandbox:
        for directory in (self._paths.worktree, self._paths.telemetry_dir):
            os.makedirs(directory)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    def context(self) -> HarnessContext:
        return _context()

    def seed_worktree(self, fixture_dir: Path) -> None:
        return None

    def run_harness(
        self, invocation: HarnessInvocation, cap_seconds: int, environ: Mapping[str, str]
    ) -> ExecResult:
        return ExecResult(exit_code=0, stdout="", stderr="", timed_out=False, seconds=0.0)

    def run_check(self, probe: ProbeSpec) -> ExecResult:
        return ExecResult(exit_code=0, stdout="", stderr="", timed_out=False, seconds=0.0)


def _sandbox(run_dir: Path) -> Sandbox:
    return Sandbox(SID, "map-r1", RunPaths.under(run_dir), Path(__file__).parent)


def _list_probes(tmp_path: Path) -> object:
    return catalog.list_probes(TEST_CATALOG)


def _load_probe(tmp_path: Path) -> object:
    return catalog.load_probe(TEST_CATALOG, "edit-ok")


def _seed_worktree(tmp_path: Path) -> object:
    sandbox = _sandbox(tmp_path / "run")
    (tmp_path / "run" / "worktree").mkdir(parents=True)
    sandbox.seed_worktree(TEST_CATALOG / "probes" / "edit-ok" / "fixture")
    return None


def _sandbox_enter(tmp_path: Path) -> object:
    return _sandbox(tmp_path / "run").__enter__()


def _ensure_harness_image(tmp_path: Path) -> object:
    ensure_harness_image(tmp_path)
    return None


def _run_harness(tmp_path: Path) -> object:
    invocation = FakeAdapter("edit").invocation("p", _context())
    return _sandbox(tmp_path / "run").run_harness(invocation, 1, {})


def _headline(tmp_path: Path) -> object:
    return telemetry.headline(tmp_path / "telemetry.jsonl", 1.0)


def _read_record(tmp_path: Path) -> object:
    return report.read_record(tmp_path / report.RUN_RECORD_FILE)


def _write_record(tmp_path: Path) -> object:
    return report.write_record(REC, tmp_path / "r")


def _write_suite_report(tmp_path: Path) -> object:
    return report.write_suite_report(SuiteResult(SID, (REC,)), tmp_path / SID)


def _execute_run(tmp_path: Path) -> object:
    spec = RunSpec(SID, "edit-ok-r1", catalog.load_probe(TEST_CATALOG, "edit-ok"), tmp_path / "r")
    return executor.execute_run(spec, FakeAdapter("edit"), {}, tmp_path, _fixed_now)


def _fixed_now() -> datetime:
    return datetime.fromisoformat("2026-12-01T18:00:00+00:00")


@dataclass(frozen=True)
class _Case:
    call: Callable[[Path], object]
    fault: str
    name: str
    expected: type[BenchError]


# One case per existing ``OSError`` mapping in a public entry point, so
# removing any one mapping turns its case red.
CASES: Mapping[str, _Case] = {
    "list_probes stat probes": _Case(_list_probes, "stat", "probes", CatalogError),
    "list_probes iterdir probes": _Case(_list_probes, "iterdir", "probes", CatalogError),
    "list_probes stat entry": _Case(_list_probes, "stat", "edit-ok", CatalogError),
    "load_probe stat probe dir": _Case(_load_probe, "stat", "edit-ok", CatalogError),
    "load_probe stat probe.toml": _Case(_load_probe, "stat", "probe.toml", CatalogError),
    "load_probe open probe.toml": _Case(_load_probe, "open", "probe.toml", CatalogError),
    "load_probe stat fixture": _Case(_load_probe, "stat", "fixture", CatalogError),
    "load_probe stat check": _Case(_load_probe, "stat", "check", CatalogError),
    "seed_worktree copytree": _Case(_seed_worktree, "copytree", "fixture", SandboxError),
    "seed_worktree open": _Case(_seed_worktree, "open", "README.md", SandboxError),
    "Sandbox enter mkdir": _Case(_sandbox_enter, "mkdir", "worktree", SandboxError),
    "Sandbox enter write_text": _Case(_sandbox_enter, "write_text", "egress.jsonl", SandboxError),
    "Sandbox enter docker network": _Case(_sandbox_enter, "docker", "network", SandboxError),
    "ensure_harness_image docker": _Case(_ensure_harness_image, "docker", "image", SandboxError),
    "run_harness docker wait": _Case(_run_harness, "docker", "wait", SandboxError),
    "headline open": _Case(_headline, "open", "telemetry.jsonl", TelemetryError),
    "read_record open": _Case(_read_record, "open", "run.json", ReportError),
    "write_record mkdir": _Case(_write_record, "mkdir", "r", ReportError),
    "write_record write_text": _Case(_write_record, "write_text", "run.json", ReportError),
    "write_suite_report mkdir": _Case(_write_suite_report, "mkdir", SID, ReportError),
    "write_suite_report write_text": _Case(
        _write_suite_report, "write_text", "report.md", ReportError
    ),
    "execute_run captured output": _Case(_execute_run, "write_text", "harness.stdout", ReportError),
    "execute_run telemetry": _Case(_execute_run, "open", "telemetry.jsonl", TelemetryError),
}


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_map_01_entry_points_map_os_error(
    case: _Case, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(executor, "Sandbox", _OfflineSandbox)
    _inject(monkeypatch, case.fault, case.name)
    with pytest.raises(case.expected) as excinfo:
        case.call(tmp_path)
    assert case.name in str(excinfo.value)


class _BrokenOut(io.StringIO):
    def write(self, s: str, /) -> int:
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")


class _FullOut(io.StringIO):
    def flush(self) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")


def _record_execute(
    spec: RunSpec,
    adapter: Adapter,
    environ: Mapping[str, str],
    assets_dir: Path,
    now: Callable[[], datetime],
) -> RunRecord:
    return REC


@dataclass(frozen=True)
class _CliCase:
    selector: tuple[str, ...]
    fault: str | None
    name: str
    out: Callable[[], io.StringIO]


CLI_CASES: Mapping[str, _CliCase] = {
    "stat probes": _CliCase(("--probes",), "stat", "probes", io.StringIO),
    "iterdir probes": _CliCase(("--probes",), "iterdir", "probes", io.StringIO),
    "open probe.toml": _CliCase(("--probe", "edit-ok"), "open", "probe.toml", io.StringIO),
    "mkdir suite dir": _CliCase(("--probe", "edit-ok"), "mkdir", SID, io.StringIO),
    "write report.md": _CliCase(("--probe", "edit-ok"), "write_text", "report.md", io.StringIO),
    "stdout write": _CliCase(("--probe", "edit-ok"), None, "", _BrokenOut),
    "stdout flush": _CliCase(("--probe", "edit-ok"), None, "", _FullOut),
}


@pytest.mark.parametrize("case", CLI_CASES.values(), ids=CLI_CASES.keys())
def test_map_02_cli_main_reports_one_error_line(
    case: _CliCase,
    tmp_path: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("bench.executor.execute_run", _record_execute)
    environ = {"BENCH_CATALOG_DIR": str(TEST_CATALOG), "BENCH_RUNS_DIR": str(tmp_path)}
    out = case.out()
    err = io.StringIO()
    if case.fault is not None:
        _inject(monkeypatch, case.fault, case.name)
    code = main(
        ["run", *case.selector, "--harness", "fake"],
        environ,
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    progress = {"bench: edit-ok-r1 started", "bench: edit-ok-r1 pass"}
    errors = [line for line in err.getvalue().splitlines() if line not in progress]
    assert code == 1
    assert len(errors) == 1
    assert errors[0].startswith("bench: ")
    assert err.getvalue().endswith(errors[0] + "\n")
    assert "Traceback" not in err.getvalue()


@pytest.mark.parametrize("devnull_fails", [False, True], ids=["dup2 devnull", "open devnull"])
def test_map_03_entry_survives_shutdown_flush(
    devnull_fails: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    err = io.StringIO()
    monkeypatch.setattr(sys, "argv", ["bench", "--help"])
    monkeypatch.setattr(sys, "stdout", _FullOut())
    monkeypatch.setattr(sys, "stderr", err)
    if devnull_fails:
        real_open = os.open

        def failing_open(path: str, flags: int, mode: int = 0o777) -> int:
            if path == os.devnull:
                raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), path)
            return real_open(path, flags, mode)

        monkeypatch.setattr(os, "open", failing_open)
    with pytest.raises(SystemExit) as excinfo:
        entry()
    assert excinfo.value.code == 1
    assert err.getvalue() == "bench: cannot write to stdout: No space left on device\n"
