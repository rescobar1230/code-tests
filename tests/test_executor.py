"""Rows EXE-01 to EXE-18: one Run end to end."""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fakes.fake_adapter import FakeAdapter

from bench.catalog import load_probe
from bench.config import repo_root
from bench.errors import MissingSecretError, SandboxError
from bench.executor import execute_run
from bench.model import Adapter, ProbeSpec, RunRecord, RunSpec
from bench.report import read_record

FIXTURES = Path(__file__).parent / "fixtures"
TEST_CATALOG = FIXTURES / "catalog"
ENV = {key: value for key, value in os.environ.items() if key != "BENCH_WITNESS"}
FIXED_START = datetime(2026, 12, 1, 18, 0, tzinfo=UTC)
SUITE = "20261201T180000Z"


def _edit_ok() -> ProbeSpec:
    return load_probe(TEST_CATALOG, "edit-ok")


def _slow() -> ProbeSpec:
    return load_probe(TEST_CATALOG, "slow")


def _spec(probe: ProbeSpec, run_id: str, tmp_path: Path) -> RunSpec:
    return RunSpec(
        suite_id=SUITE,
        run_id=run_id,
        probe=probe,
        run_dir=tmp_path / run_id,
    )


def _run(
    spec: RunSpec,
    adapter: Adapter,
    tmp_path: Path,
    now: Callable[[], datetime],
    environ: dict[str, str] = ENV,
) -> RunRecord:
    return execute_run(
        spec,
        adapter,
        environ,
        repo_root(),
        now,
    )


def _rec(tmp_path: Path, run_id: str) -> dict[str, object]:
    data = json.loads((tmp_path / run_id / "run.json").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return {str(key): value for key, value in data.items()}


def _ps(run_id: str) -> str:
    result = subprocess.run(
        [
            "docker",
            "ps",
            "-a",
            "--filter",
            f"label=bench.run={SUITE}/{run_id}",
            "--format",
            "{{.Names}}",
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _nets(run_id: str) -> str:
    result = subprocess.run(
        [
            "docker",
            "network",
            "ls",
            "--filter",
            f"label=bench.run={SUITE}/{run_id}",
            "--format",
            "{{.Name}}",
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _docker(*args: str) -> str:
    result = subprocess.run(
        ["docker", *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.docker
def test_exe_01_run_passes_and_writes_ordered_record(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    _run(_spec(_edit_ok(), "exe-01", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    record = _rec(tmp_path, "exe-01")
    headline = record["headline"]
    assert isinstance(headline, dict)
    egress = headline["egress_requests"]
    assert isinstance(egress, int)
    assert egress >= 1
    assert record == {
        "suite_id": "20261201T180000Z",
        "run_id": "exe-01",
        "subject_id": "edit-ok",
        "kind": "probe",
        "harness": "fake",
        "verdict": "pass",
        "flags": [],
        "fault": None,
        "started_at": "2026-12-01T18:00:00Z",
        "ended_at": "2026-12-01T18:00:01Z",
        "harness_exit_code": 0,
        "harness_error": None,
        "check_exit_code": 0,
        "headline": {
            "wall_seconds": 1.0,
            "tokens_total": 1234,
            "egress_requests": egress,
        },
    }
    assert list(record) == [
        "suite_id",
        "run_id",
        "subject_id",
        "kind",
        "harness",
        "verdict",
        "flags",
        "fault",
        "started_at",
        "ended_at",
        "harness_exit_code",
        "harness_error",
        "check_exit_code",
        "headline",
    ]


@pytest.mark.docker
def test_exe_02_returned_record_round_trips(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    result = _run(_spec(_edit_ok(), "exe-02", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    assert result == read_record(tmp_path / "exe-02" / "run.json")


@pytest.mark.docker
def test_exe_03_run_directory_layout(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    _run(_spec(_edit_ok(), "exe-03", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    assert sorted(os.listdir(tmp_path / "exe-03")) == [
        "ca",
        "check.log",
        "harness.stderr",
        "harness.stdout",
        "home",
        "run.json",
        "telemetry",
        "worktree",
    ]
    assert sorted(os.listdir(tmp_path / "exe-03" / "telemetry")) == [
        "egress.jsonl",
        "telemetry.jsonl",
    ]
    assert (tmp_path / "exe-03" / "ca" / "mitmproxy-ca-cert.pem").is_file()
    assert (tmp_path / "exe-03" / "check.log").read_text(encoding="utf-8") == ""


@pytest.mark.docker
def test_exe_04_worktree_is_a_fresh_copy(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    edit_ok = load_probe(TEST_CATALOG, "edit-ok")
    _run(_spec(edit_ok, "exe-04", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    worktree = tmp_path / "exe-04" / "worktree"
    assert sorted(os.listdir(worktree)) == ["README.md", "answer.txt"]
    assert (worktree / "answer.txt").read_text(encoding="utf-8") == "edit-ok prompt\n"
    assert (worktree / "README.md").read_text(encoding="utf-8") == "edit-ok fixture\n"
    assert os.path.samefile(worktree / "README.md", edit_ok.fixture_dir / "README.md") is False
    assert sorted(os.listdir(edit_ok.fixture_dir)) == ["README.md"]
    assert (edit_ok.fixture_dir / "README.md").read_bytes() == b"edit-ok fixture\n"


@pytest.mark.docker
def test_exe_05_run_leaves_no_container_or_network(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    _run(_spec(_edit_ok(), "exe-05", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    assert _ps("exe-05") == ""
    assert _nets("exe-05") == ""
    assert _docker("network", "ls", "--filter", f"name=bench-{SUITE}-exe-05", "-q") == ""


@pytest.mark.docker
def test_exe_06_telemetry_records_egress_and_tokens(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    _run(_spec(_edit_ok(), "exe-06", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    lines = (
        (tmp_path / "exe-06" / "telemetry" / "egress.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert lines
    records = [json.loads(line) for line in lines]
    assert any(
        set(record) == {"ts", "method", "url", "status"}
        and record["method"] == "POST"
        and record["url"] == "http://collector:4318/v1/traces"
        and record["status"] == 200
        for record in records
    )
    headline = _rec(tmp_path, "exe-06")["headline"]
    assert isinstance(headline, dict)
    assert headline["egress_requests"] >= 1
    assert headline["tokens_total"] == 1234


@pytest.mark.docker
def test_exe_07_wrong_edit_fails_check(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    spec = _spec(dataclasses.replace(_edit_ok(), prompt="other prompt"), "exe-07", tmp_path)
    _run(spec, FakeAdapter("edit"), tmp_path, now=clock)
    record = _rec(tmp_path, "exe-07")
    assert record["verdict"] == "fail"
    assert record["flags"] == []
    assert record["harness_exit_code"] == 0
    assert record["harness_error"] is None
    assert record["check_exit_code"] == 1
    assert (tmp_path / "exe-07" / "check.log").read_text(encoding="utf-8") == (
        "answer.txt mismatch\n"
    )
    assert (tmp_path / "exe-07" / "worktree" / "answer.txt").read_text(
        encoding="utf-8"
    ) == "other prompt\n"


@pytest.mark.docker
def test_exe_08_failed_harness_still_returns_record(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    _run(_spec(_edit_ok(), "exe-08", tmp_path), FakeAdapter("fail"), tmp_path, now=clock)
    record = _rec(tmp_path, "exe-08")
    assert record["verdict"] == "fail"
    assert record["flags"] == []
    assert record["harness_exit_code"] == 3
    assert record["harness_error"] == "exit 3"
    assert record["check_exit_code"] == 1
    assert (tmp_path / "exe-08" / "check.log").read_text(encoding="utf-8") == (
        "answer.txt missing\n"
    )
    stdout = (tmp_path / "exe-08" / "harness.stdout").read_text(encoding="utf-8")
    assert stdout.splitlines()[-1] == "fake failure"
    assert _ps("exe-08") == ""


@pytest.mark.docker
def test_exe_09_check_decides_verdict(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    pass_check = tmp_path / "pass"
    pass_check.mkdir()
    (pass_check / "check.sh").write_text("exit 0\n", encoding="utf-8")
    probe = dataclasses.replace(_edit_ok(), check_dir=pass_check)
    _run(_spec(probe, "exe-09", tmp_path), FakeAdapter("fail"), tmp_path, now=clock)
    record = _rec(tmp_path, "exe-09")
    assert record["verdict"] == "pass"
    assert record["harness_exit_code"] == 3
    assert record["harness_error"] == "exit 3"
    assert record["check_exit_code"] == 0
    assert record["flags"] == []


@pytest.mark.docker
def test_exe_10_cap_times_out_run(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    started = time.monotonic()
    _run(_spec(_slow(), "exe-10", tmp_path), FakeAdapter("sleep"), tmp_path, now=clock)
    assert time.monotonic() - started < 60
    record = _rec(tmp_path, "exe-10")
    assert record["verdict"] == "fail"
    assert record["flags"] == ["timeout"]
    assert record["harness_exit_code"] is None
    assert record["harness_error"] == "timeout after 3 s"
    assert record["check_exit_code"] == 1
    assert (tmp_path / "exe-10" / "check.log").read_text(encoding="utf-8") == (
        "answer.txt missing\n"
    )
    assert _ps("exe-10") == ""
    assert _nets("exe-10") == ""


@pytest.mark.docker
def test_exe_11_cap_fails_even_when_check_passes(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    pass_check = tmp_path / "pass"
    pass_check.mkdir()
    (pass_check / "check.sh").write_text("exit 0\n", encoding="utf-8")
    probe = dataclasses.replace(_slow(), check_dir=pass_check)
    _run(_spec(probe, "exe-11", tmp_path), FakeAdapter("sleep"), tmp_path, now=clock)
    record = _rec(tmp_path, "exe-11")
    assert record["verdict"] == "fail"
    assert record["flags"] == ["timeout"]
    assert record["check_exit_code"] == 0


@pytest.mark.docker
def test_exe_12_missing_secret_creates_nothing(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        _run(
            _spec(_edit_ok(), "exe-12", tmp_path),
            FakeAdapter("edit", witness_secret="BENCH_WITNESS"),  # noqa: S106
            tmp_path,
            environ=ENV,
            now=clock,
        )
    err = excinfo.value
    assert str(err) == "missing secret BENCH_WITNESS: export it from your secret store"
    assert err.name == "BENCH_WITNESS"
    assert (tmp_path / "exe-12").exists() is False
    assert _ps("exe-12") == ""
    assert _nets("exe-12") == ""
    assert clock() == FIXED_START


@pytest.mark.docker
def test_exe_13_empty_secret_creates_nothing(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        _run(
            _spec(_edit_ok(), "exe-13", tmp_path),
            FakeAdapter("edit", witness_secret="BENCH_WITNESS"),  # noqa: S106
            tmp_path,
            environ={**ENV, "BENCH_WITNESS": ""},
            now=clock,
        )
    assert excinfo.value.name == "BENCH_WITNESS"
    assert (tmp_path / "exe-13").exists() is False
    assert _ps("exe-13") == ""


@pytest.mark.docker
def test_exe_14_secret_never_reaches_disk(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    secret = "s3cr3t-witness"  # noqa: S105
    _run(
        _spec(_edit_ok(), "exe-14", tmp_path),
        FakeAdapter("edit", witness_secret="BENCH_WITNESS"),  # noqa: S106
        tmp_path,
        environ={**ENV, "BENCH_WITNESS": secret},
        now=clock,
    )
    run_dir = tmp_path / "exe-14"
    assert (run_dir / "worktree" / "secret-seen").read_text(encoding="utf-8").strip() == "yes"
    for relative in (
        "run.json",
        "harness.stdout",
        "harness.stderr",
        "check.log",
        "telemetry/egress.jsonl",
        "telemetry/telemetry.jsonl",
    ):
        path = run_dir / relative
        assert path.exists()
        assert secret.encode() not in path.read_bytes()
    for path in run_dir.rglob("*"):
        if path.is_file():
            assert secret.encode() not in path.read_bytes()


@pytest.mark.docker
def test_exe_15_secret_never_reaches_process_arguments(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    lines: list[str] = []

    def run() -> None:
        _run(
            _spec(_edit_ok(), "exe-15", tmp_path),
            FakeAdapter("edit", witness_secret="BENCH_WITNESS"),  # noqa: S106
            tmp_path,
            environ={**ENV, "BENCH_WITNESS": "s3cr3t-witness"},
            now=clock,
        )

    thread = threading.Thread(target=run)
    thread.start()
    while thread.is_alive():
        polled = subprocess.run(
            ["ps", "-eo", "args"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        assert polled.returncode == 0, polled.stderr
        lines.append(polled.stdout)
        time.sleep(0.2)
    thread.join()
    assert not any("s3cr3t-witness" in line for line in lines)
    assert _ps("exe-15") == ""


@pytest.mark.docker
def test_exe_16_clock_called_exactly_twice(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    calls: list[datetime] = []

    def now() -> datetime:
        value = clock()
        calls.append(value)
        return value

    _run(_spec(_edit_ok(), "exe-16", tmp_path), FakeAdapter("edit"), tmp_path, now=now)
    assert len(calls) == 2
    record = _rec(tmp_path, "exe-16")
    assert record["started_at"] == "2026-12-01T18:00:00Z"
    assert record["ended_at"] == "2026-12-01T18:00:01Z"
    headline = record["headline"]
    assert isinstance(headline, dict)
    assert headline["wall_seconds"] == 1.0


@pytest.mark.docker
def test_exe_17_sandbox_error_propagates_and_writes_no_record(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    assets = tmp_path / "no-assets"
    assets.mkdir()
    with pytest.raises(SandboxError):
        execute_run(
            _spec(_edit_ok(), "exe-17", tmp_path),
            FakeAdapter("edit"),
            ENV,
            assets,
            clock,
        )
    assert (tmp_path / "exe-17" / "run.json").exists() is False
    assert _ps("exe-17") == ""
    assert _nets("exe-17") == ""


@pytest.mark.docker
def test_exe_18_runs_do_not_influence_each_other(
    tmp_path: Path,
    clock: Callable[[], datetime],
    harness_image: None,
) -> None:
    edit_ok = load_probe(TEST_CATALOG, "edit-ok")
    first = _run(_spec(edit_ok, "exe-18", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    second = _run(_spec(edit_ok, "exe-18b", tmp_path), FakeAdapter("edit"), tmp_path, now=clock)
    assert first.verdict == "pass"
    assert second.verdict == "pass"
    assert sorted(os.listdir(tmp_path / "exe-18b" / "worktree")) == [
        "README.md",
        "answer.txt",
    ]
    assert sorted(os.listdir(edit_ok.fixture_dir)) == ["README.md"]
