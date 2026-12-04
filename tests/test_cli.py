"""Rows CLI-01 to CLI-33: scheduler and command line."""

from __future__ import annotations

import errno
import io
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fakes.fake_adapter import FakeAdapter

from bench import scheduler
from bench.cli import main
from bench.errors import SandboxError
from bench.model import (
    Adapter,
    Flag,
    Headline,
    ProbeSpec,
    RunRecord,
    RunSpec,
    SubjectKind,
    SuiteResult,
    Verdict,
)
from bench.report import read_record

FIXTURES = Path(__file__).parent / "fixtures"
TEST_CATALOG = FIXTURES / "catalog"
SID = "20261201T180000Z"
FIXED_START = datetime(2026, 12, 1, 18, 0, tzinfo=UTC)

P_EDIT = ProbeSpec(
    id="edit-ok",
    prompt="p",
    cap_seconds=600,
    fixture_dir=Path("/c/edit-ok/fixture"),
    check_dir=Path("/c/edit-ok/check"),
    check_command="bash check.sh",
)
P_SLOW = ProbeSpec(
    id="slow",
    prompt="p",
    cap_seconds=3,
    fixture_dir=Path("/c/slow/fixture"),
    check_dir=Path("/c/slow/check"),
    check_command="bash check.sh",
)

REC_A = RunRecord(
    suite_id="20261201T180000Z",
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
REC_B = RunRecord(
    suite_id="20261201T180000Z",
    run_id="slow-r1",
    subject_id="slow",
    kind=SubjectKind.PROBE,
    harness="fake",
    verdict=Verdict.FAIL,
    flags=(Flag.TIMEOUT,),
    fault=None,
    started_at="2026-12-01T18:00:44Z",
    ended_at="2026-12-01T18:00:48Z",
    harness_exit_code=None,
    harness_error="délai dépassé",
    check_exit_code=1,
    headline=Headline(wall_seconds=3.04, tokens_total=0, egress_requests=0),
)

REPORT_AB = (
    "# Suite 20261201T180000Z\n"
    "\n"
    "| Run | Subject | Kind | Harness | Verdict | Flags | Fault | Wall s | Tokens | Egress |\n"
    "|---|---|---|---|---|---|---|---|---|---|\n"
    "| edit-ok-r1 | edit-ok | probe | fake | pass | - | - | 42.0 | 1234 | 1 |\n"
    "| slow-r1 | slow | probe | fake | fail | timeout | - | 3.0 | 0 | 0 |\n"
)


def _env(runs_dir: Path) -> dict[str, str]:
    return {
        "BENCH_CATALOG_DIR": str(TEST_CATALOG),
        "BENCH_RUNS_DIR": str(runs_dir),
    }


def _fake_execute(
    calls: list[tuple[str, Path, str]],
) -> Callable[
    [RunSpec, Adapter, Mapping[str, str], Path, Callable[[], datetime]],
    RunRecord,
]:
    def execute(
        spec: RunSpec,
        adapter: Adapter,
        environ: Mapping[str, str],
        assets_dir: Path,
        now: Callable[[], datetime],
    ) -> RunRecord:
        calls.append((spec.run_id, spec.run_dir, adapter.name))
        return REC_A if spec.run_id == "edit-ok-r1" else REC_B

    return execute


def _raising_execute(
    calls: list[tuple[str, Path, str]],
) -> Callable[
    [RunSpec, Adapter, Mapping[str, str], Path, Callable[[], datetime]],
    RunRecord,
]:
    def execute(
        spec: RunSpec,
        adapter: Adapter,
        environ: Mapping[str, str],
        assets_dir: Path,
        now: Callable[[], datetime],
    ) -> RunRecord:
        calls.append((spec.run_id, spec.run_dir, adapter.name))
        raise SandboxError("docker run failed: boom")

    return execute


class _BrokenOut(io.StringIO):
    def write(self, s: str, /) -> int:
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")


class _FullOut(io.StringIO):
    def flush(self) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")


def _sub_env(tmp_path: Path, runs_dir: Path) -> dict[str, str]:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "LC_ALL": "C.UTF-8",
        "BENCH_CATALOG_DIR": str(TEST_CATALOG),
        "BENCH_RUNS_DIR": str(runs_dir),
    }


def test_cli_01_new_suite_id_formats_utc() -> None:
    assert scheduler.new_suite_id(FIXED_START) == "20261201T180000Z"


def test_cli_02_new_suite_id_converts_offset_and_drops_microseconds() -> None:
    now = datetime(2026, 12, 1, 20, 0, 5, 123456, tzinfo=timezone(timedelta(hours=2)))
    assert scheduler.new_suite_id(now) == "20261201T180005Z"


def test_cli_03_new_suite_id_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError):
        scheduler.new_suite_id(datetime(2026, 12, 1, 18, 0, 0))


def test_cli_04_plan_suite_builds_runs_in_order(runs_dir: Path) -> None:
    assert scheduler.plan_suite(SID, (P_EDIT, P_SLOW), runs_dir) == (
        RunSpec(SID, "edit-ok-r1", P_EDIT, runs_dir / SID / "edit-ok-r1"),
        RunSpec(SID, "slow-r1", P_SLOW, runs_dir / SID / "slow-r1"),
    )
    assert os.listdir(runs_dir) == []


def test_cli_05_plan_suite_preserves_given_order() -> None:
    result = scheduler.plan_suite(SID, (P_SLOW, P_EDIT), Path("/r"))
    assert tuple(spec.run_id for spec in result) == ("slow-r1", "edit-ok-r1")
    assert tuple(spec.run_dir for spec in result) == (
        Path("/r/20261201T180000Z/slow-r1"),
        Path("/r/20261201T180000Z/edit-ok-r1"),
    )
    assert scheduler.plan_suite(SID, (), Path("/r")) == ()


def test_cli_06_run_suite_executes_through_module_attribute(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    specs = scheduler.plan_suite(SID, (P_EDIT, P_SLOW), runs_dir)
    result = scheduler.run_suite(
        SID, specs, FakeAdapter("edit"), {"A": "1"}, Path("/assets"), clock
    )
    assert result == SuiteResult(SID, (REC_A, REC_B))
    assert calls == [
        ("edit-ok-r1", runs_dir / SID / "edit-ok-r1", "fake"),
        ("slow-r1", runs_dir / SID / "slow-r1", "fake"),
    ]


def test_cli_07_run_suite_propagates_bench_error(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _raising_execute(calls))
    specs = scheduler.plan_suite(SID, (P_EDIT, P_SLOW), runs_dir)
    with pytest.raises(SandboxError) as excinfo:
        scheduler.run_suite(SID, specs, FakeAdapter("edit"), {"A": "1"}, Path("/assets"), clock)
    assert str(excinfo.value) == "docker run failed: boom"
    assert len(calls) == 1


def test_cli_08_run_suite_accepts_empty_specs(
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    result = scheduler.run_suite(SID, (), FakeAdapter("edit"), {}, Path("/assets"), clock)
    assert result == SuiteResult(SID, ())
    assert calls == []


def test_cli_09_main_requires_run_arguments(
    runs_dir: Path,
    clock: Callable[[], datetime],
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    assert main(["run"], _env(runs_dir), out, err, {"fake": FakeAdapter("edit")}, clock) == 2
    assert out.getvalue() == ""
    assert "usage: bench run" in err.getvalue()
    out = io.StringIO()
    err = io.StringIO()
    assert main([], _env(runs_dir), out, err, {"fake": FakeAdapter("edit")}, clock) == 2
    assert out.getvalue() == ""
    assert "usage: bench" in err.getvalue()
    assert os.listdir(runs_dir) == []


def test_cli_10_main_rejects_probes_and_probe_together(
    runs_dir: Path,
    clock: Callable[[], datetime],
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probes", "--probe", "edit-ok", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 2
    assert "usage: bench run" in err.getvalue()
    assert os.listdir(runs_dir) == []


def test_cli_11_main_writes_help_to_out(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    out = io.StringIO()
    err = io.StringIO()
    code = main(["run", "--help"], _env(runs_dir), out, err, {"fake": FakeAdapter("edit")}, clock)
    assert code == 0
    assert out.getvalue().startswith("usage: bench run")
    assert "--probes" in out.getvalue()
    assert "--probe" in out.getvalue()
    assert "--harness" in out.getvalue()
    assert calls == []


def test_cli_12_main_rejects_unknown_harness(
    runs_dir: Path,
    clock: Callable[[], datetime],
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "nope"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue() == "bench: unknown harness nope (available: fake)\n"
    assert out.getvalue() == ""
    assert os.listdir(runs_dir) == []


def test_cli_13_main_defaults_to_omp_harness(
    runs_dir: Path,
    clock: Callable[[], datetime],
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit"), "zeta": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue() == "bench: unknown harness omp (available: fake, zeta)\n"


def test_cli_14_main_reports_missing_probe(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "no-such-probe", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue() == (
        f"bench: probe no-such-probe: not found under {TEST_CATALOG}/probes\n"
    )
    assert out.getvalue() == ""
    assert calls == []
    assert os.listdir(runs_dir) == []


def test_cli_15_main_checks_harness_before_probe(
    runs_dir: Path,
    clock: Callable[[], datetime],
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "no-such-probe", "--harness", "nope"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue() == "bench: unknown harness nope (available: fake)\n"


def test_cli_16_main_checks_secrets_after_catalog(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    witness = {"fake": FakeAdapter("edit", witness_secret="BENCH_WITNESS")}  # noqa: S106
    for environ in (_env(runs_dir), {**_env(runs_dir), "BENCH_WITNESS": ""}):
        out = io.StringIO()
        err = io.StringIO()
        code = main(
            ["run", "--probe", "edit-ok", "--harness", "fake"],
            environ,
            out,
            err,
            witness,
            clock,
        )
        assert code == 1
        assert err.getvalue() == (
            "bench: missing secret BENCH_WITNESS: export it from your secret store\n"
        )
        assert out.getvalue() == ""
        assert calls == []
        assert os.listdir(runs_dir) == []


def test_cli_17_main_checks_probe_before_secrets(
    runs_dir: Path,
    clock: Callable[[], datetime],
) -> None:
    witness = {"fake": FakeAdapter("edit", witness_secret="BENCH_WITNESS")}  # noqa: S106
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "no-such-probe", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        witness,
        clock,
    )
    assert code == 1
    assert "no-such-probe" in err.getvalue()
    assert "BENCH_WITNESS" not in err.getvalue()


def test_cli_18_main_reports_empty_catalog(
    tmp_path: Path,
    runs_dir: Path,
    clock: Callable[[], datetime],
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probes", "--harness", "fake"],
        {**_env(runs_dir), "BENCH_CATALOG_DIR": str(empty)},
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue() == f"bench: no probes in {empty}/probes\n"
    assert os.listdir(runs_dir) == []


def test_cli_19_main_runs_suite_and_writes_report(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probes", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 0
    assert calls == [
        ("edit-ok-r1", runs_dir / SID / "edit-ok-r1", "fake"),
        ("slow-r1", runs_dir / SID / "slow-r1", "fake"),
    ]
    assert err.getvalue() == (
        "bench: edit-ok-r1 started\n"
        "bench: edit-ok-r1 pass\n"
        "bench: slow-r1 started\n"
        "bench: slow-r1 fail\n"
    )
    report = runs_dir / SID / "report.md"
    assert out.getvalue() == REPORT_AB + f"report: {report}\n"
    assert report.read_bytes() == REPORT_AB.encode()


def test_cli_20_main_preserves_probe_order_and_deduplicates(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        [
            "run",
            "--probe",
            "slow",
            "--probe",
            "edit-ok",
            "--probe",
            "slow",
            "--harness",
            "fake",
        ],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 0
    assert [call[0] for call in calls] == ["slow-r1", "edit-ok-r1"]
    assert err.getvalue() == (
        "bench: slow-r1 started\n"
        "bench: slow-r1 fail\n"
        "bench: edit-ok-r1 started\n"
        "bench: edit-ok-r1 pass\n"
    )
    assert out.getvalue().endswith(f"report: {runs_dir / SID / 'report.md'}\n")


def test_cli_21_main_stops_on_executor_error(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _raising_execute(calls))
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probes", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue() == ("bench: edit-ok-r1 started\nbench: docker run failed: boom\n")
    assert out.getvalue() == ""
    assert (runs_dir / SID / "report.md").exists() is False
    assert len(calls) == 1


def test_cli_22_main_reports_broken_pipe(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    out = _BrokenOut()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue().splitlines()[-1] == "bench: cannot write to stdout: Broken pipe"
    assert "Traceback" not in err.getvalue()
    assert (runs_dir / SID / "report.md").exists() is True


def test_cli_23_main_reports_full_disk(
    runs_dir: Path,
    clock: Callable[[], datetime],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, Path, str]] = []
    monkeypatch.setattr("bench.executor.execute_run", _fake_execute(calls))
    out = _FullOut()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 1
    assert err.getvalue().splitlines()[-1] == (
        "bench: cannot write to stdout: No space left on device"
    )
    assert "Traceback" not in err.getvalue()


def test_cli_24_module_entry_reports_usage_error(tmp_path: Path, runs_dir: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "bench", "run"],
        env=_sub_env(tmp_path, runs_dir),
        check=False,
        capture_output=True,
        timeout=60,
    )
    assert result.returncode == 2
    assert b"usage: bench run" in result.stderr
    assert result.stdout == b""


def test_cli_25_entry_handles_closed_stdout_pipe(tmp_path: Path, runs_dir: Path) -> None:
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    try:
        result = subprocess.run(
            [sys.executable, "-m", "bench", "--help"],
            stdout=write_fd,
            stderr=subprocess.PIPE,
            env=_sub_env(tmp_path, runs_dir),
            check=False,
            timeout=60,
        )
    finally:
        os.close(write_fd)
    assert result.returncode == 1
    assert result.stderr == b"bench: cannot write to stdout: Broken pipe\n"


def test_cli_26_entry_handles_full_disk(tmp_path: Path, runs_dir: Path) -> None:
    with open("/dev/full", "wb") as full:
        result = subprocess.run(
            [sys.executable, "-m", "bench", "--help"],
            stdout=full,
            stderr=subprocess.PIPE,
            env=_sub_env(tmp_path, runs_dir),
            check=False,
            timeout=60,
        )
    assert result.returncode == 1
    assert result.stderr == b"bench: cannot write to stdout: No space left on device\n"


def test_cli_27_entry_writes_utf8_under_any_locale(
    tmp_path: Path,
    runs_dir: Path,
) -> None:
    environ = {
        **_sub_env(tmp_path, runs_dir),
        "LC_ALL": "C",
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
    }
    first = subprocess.run(
        [
            sys.executable.encode(),
            b"-m",
            b"bench",
            b"run",
            b"--probe",
            b"edit-ok",
            b"--harness",
            b"n\xc3\xb6pe",
        ],
        env=environ,
        check=False,
        capture_output=True,
        timeout=60,
    )
    assert first.returncode == 1
    assert first.stderr == "bench: unknown harness nöpe (available: omp)\n".encode()
    second = subprocess.run(
        [
            sys.executable.encode(),
            b"-m",
            b"bench",
            b"run",
            b"--probe",
            b"edit-ok",
            b"--harness",
            b"n\xf6pe",
        ],
        env=environ,
        check=False,
        capture_output=True,
        timeout=60,
    )
    assert second.returncode == 1
    assert second.stderr == b"bench: unknown harness n\xf6pe (available: omp)\n"


@pytest.mark.docker
def test_cli_28_main_runs_real_executor(
    runs_dir: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
        clock,
    )
    assert code == 0
    assert err.getvalue() == "bench: edit-ok-r1 started\nbench: edit-ok-r1 pass\n"
    report = runs_dir / SID / "report.md"
    assert out.getvalue() == report.read_text(encoding="utf-8") + f"report: {report}\n"
    record = read_record(runs_dir / SID / "edit-ok-r1" / "run.json")
    assert record.verdict == Verdict.PASS
    assert record.harness == "fake"
    assert record.subject_id == "edit-ok"
    assert sorted(os.listdir(runs_dir / SID)) == ["edit-ok-r1", "report.md"]


@pytest.mark.docker
def test_cli_29_main_keeps_exit_zero_for_failed_verdict(
    runs_dir: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("fail")},
        clock,
    )
    assert code == 0
    assert err.getvalue() == "bench: edit-ok-r1 started\nbench: edit-ok-r1 fail\n"
    assert any(
        line.startswith("| edit-ok-r1 | edit-ok | probe | fake | fail |")
        for line in out.getvalue().splitlines()
    )
    assert out.getvalue().endswith(f"report: {runs_dir / SID / 'report.md'}\n")


def test_cli_30_main_handles_closed_pipe_unbuffered(tmp_path: Path, runs_dir: Path) -> None:
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    try:
        result = subprocess.run(
            [sys.executable, "-u", "-m", "bench", "--help"],
            stdout=write_fd,
            stderr=subprocess.PIPE,
            env=_sub_env(tmp_path, runs_dir),
            check=False,
            timeout=60,
        )
    finally:
        os.close(write_fd)
    assert result.returncode == 1
    assert result.stderr == b"bench: cannot write to stdout: Broken pipe\n"


def test_cli_31_main_handles_full_disk_unbuffered(tmp_path: Path, runs_dir: Path) -> None:
    with open("/dev/full", "wb") as full:
        result = subprocess.run(
            [sys.executable, "-u", "-m", "bench", "--help"],
            stdout=full,
            stderr=subprocess.PIPE,
            env=_sub_env(tmp_path, runs_dir),
            check=False,
            timeout=60,
        )
    assert result.returncode == 1
    assert result.stderr == b"bench: cannot write to stdout: No space left on device\n"


def test_cli_32_entry_reports_unreadable_catalog_in_one_line(
    tmp_path: Path, runs_dir: Path
) -> None:
    if os.geteuid() == 0:
        pytest.skip("root can list a 0o000 directory")
    shutil.copytree(TEST_CATALOG, tmp_path / "cat")
    probes = tmp_path / "cat" / "probes"
    probes.chmod(0o000)
    try:
        result = subprocess.run(
            [sys.executable, "-m", "bench", "run", "--probes"],
            env=_sub_env(tmp_path, runs_dir) | {"BENCH_CATALOG_DIR": str(tmp_path / "cat")},
            check=False,
            capture_output=True,
            timeout=60,
        )
    finally:
        probes.chmod(0o755)
    assert result.returncode == 1
    assert result.stderr == f"bench: {probes}: cannot read: Permission denied\n".encode()


@pytest.mark.docker
def test_cli_33_main_refuses_existing_run_dir(runs_dir: Path, harness_image: None) -> None:
    def now() -> datetime:
        return FIXED_START

    args = ["run", "--probe", "edit-ok", "--harness", "fake"]
    out1, err1 = io.StringIO(), io.StringIO()
    assert main(args, _env(runs_dir), out1, err1, {"fake": FakeAdapter("edit")}, now) == 0
    run_dir = runs_dir / SID / "edit-ok-r1"
    record = (run_dir / "run.json").read_bytes()
    report = (runs_dir / SID / "report.md").read_bytes()
    out2, err2 = io.StringIO(), io.StringIO()
    assert main(args, _env(runs_dir), out2, err2, {"fake": FakeAdapter("fail")}, now) == 1
    assert err2.getvalue() == (
        f"bench: edit-ok-r1 started\nbench: create {run_dir}: [Errno 17] File exists: '{run_dir}'\n"
    )
    assert out2.getvalue() == ""
    assert (run_dir / "run.json").read_bytes() == record
    assert (runs_dir / SID / "report.md").read_bytes() == report
