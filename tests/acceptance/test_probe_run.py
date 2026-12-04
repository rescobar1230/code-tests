"""Acceptance rows A01 to A19: one Probe Run end to end."""

from __future__ import annotations

import io
import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

import pytest
from fakes.fake_adapter import FakeAdapter

from bench.cli import main
from bench.model import Adapter, HarnessContext, HarnessInvocation, HarnessOutcome

FIXTURES = Path(__file__).parent.parent / "fixtures"
TEST_CATALOG = FIXTURES / "catalog"
BENCH = Path(__file__).parents[2] / ".venv" / "bin" / "bench"


def _env(runs_dir: Path) -> dict[str, str]:
    environ = dict(os.environ)
    environ.pop("BENCH_WITNESS", None)
    environ.update(
        {
            "BENCH_CATALOG_DIR": str(TEST_CATALOG),
            "BENCH_RUNS_DIR": str(runs_dir),
            "BENCH_DOCKER_TESTS": "1",
        }
    )
    return environ


def _sub_env(tmp_path: Path, runs_dir: Path) -> dict[str, str]:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    environ = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "LC_ALL": "C.UTF-8",
        "BENCH_CATALOG_DIR": str(TEST_CATALOG),
        "BENCH_RUNS_DIR": str(runs_dir),
        "BENCH_DOCKER_TESTS": "1",
    }
    return environ


def _run(
    args: list[str],
    runs_dir: Path,
    adapter: Adapter,
) -> tuple[int, io.StringIO, io.StringIO]:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        args,
        _env(runs_dir),
        out,
        err,
        {"fake": adapter},
    )
    return code, out, err


def _suite_dir(runs_dir: Path) -> Path:
    suites = [path for path in runs_dir.iterdir() if path.is_dir()]
    assert len(suites) == 1
    return suites[0]


def _run_dir(runs_dir: Path) -> Path:
    runs = [path for path in _suite_dir(runs_dir).iterdir() if path.is_dir()]
    assert len(runs) == 1
    return runs[0]


def _record(run_dir: Path) -> dict[str, object]:
    data = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return {str(key): value for key, value in data.items()}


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
    return result.stdout.strip()


def _assert_no_bench_resources() -> None:
    assert _docker("ps", "-a", "--filter", "label=bench.run", "--format", "{{.Names}}") == ""
    assert _docker("network", "ls", "--filter", "label=bench.run", "--format", "{{.Name}}") == ""


class _BrokenOut(io.StringIO):
    def write(self, s: str, /) -> int:
        raise BrokenPipeError(32, "Broken pipe")


class _ListingAdapter:
    """Delegate to FakeAdapter and record the Run's seeded worktree at invocation."""

    def __init__(self, delegate: FakeAdapter, runs_dir: Path) -> None:
        self._delegate = delegate
        self._runs_dir = runs_dir
        self.listings: list[list[str]] = []

    @property
    def name(self) -> str:
        """Return the delegated Harness name."""
        return self._delegate.name

    @property
    def required_secrets(self) -> tuple[str, ...]:
        """Return the delegated secret names."""
        return self._delegate.required_secrets

    def invocation(self, prompt: str, context: HarnessContext) -> HarnessInvocation:
        """Record the worktree listing, then delegate the invocation."""
        run_dir = _run_dir(self._runs_dir)
        self.listings.append(sorted(os.listdir(run_dir / "worktree")))
        return self._delegate.invocation(prompt, context)

    def outcome(self, exit_code: int, stdout: str) -> HarnessOutcome:
        """Return the delegated outcome."""
        return self._delegate.outcome(exit_code, stdout)


@pytest.mark.docker
def test_a01_suite_runs_all_probes(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, out, err = _run(["run", "--probes", "--harness", "fake"], runs_dir, FakeAdapter("edit"))
    assert code == 0
    suite = _suite_dir(runs_dir)
    assert (suite / "edit-ok-r1" / "run.json").is_file()
    assert (suite / "slow-r1" / "run.json").is_file()
    assert (suite / "report.md").is_file()
    assert out.getvalue()
    assert err.getvalue()


@pytest.mark.docker
def test_a02_single_probe_creates_one_run(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        runs_dir,
        FakeAdapter("edit"),
    )
    assert code == 0
    run_dir = _run_dir(runs_dir)
    assert run_dir.name == "edit-ok-r1"
    record = _record(run_dir)
    assert record["kind"] == "probe"
    assert record["subject_id"] == "edit-ok"
    assert record["harness"] == "fake"


@pytest.mark.docker
def test_a03_probe_fixture_is_unchanged(
    runs_dir: Path,
    harness_image: None,
) -> None:
    fixture = TEST_CATALOG / "probes" / "edit-ok" / "fixture"
    before = {path.name: path.read_bytes() for path in fixture.iterdir()}
    code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        runs_dir,
        FakeAdapter("edit"),
    )
    assert code == 0
    after = {path.name: path.read_bytes() for path in fixture.iterdir()}
    assert after == before
    assert (_run_dir(runs_dir) / "worktree" / "answer.txt").is_file()


@pytest.mark.docker
def test_a04_runs_do_not_share_worktree(
    tmp_path: Path,
    harness_image: None,
) -> None:
    first_runs = tmp_path / "runs1"
    second_runs = tmp_path / "runs2"
    first_runs.mkdir()
    second_runs.mkdir()
    first_code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        first_runs,
        FakeAdapter("edit"),
    )
    witness = _ListingAdapter(FakeAdapter("edit"), second_runs)
    second_code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        second_runs,
        witness,
    )
    assert first_code == 0
    assert second_code == 0
    first_run = _run_dir(first_runs)
    second_run = _run_dir(second_runs)
    assert witness.listings == [["README.md"]]
    assert _record(first_run)["verdict"] == "pass"
    assert _record(second_run)["verdict"] == "pass"
    for run_dir in (first_run, second_run):
        answer = run_dir / "worktree" / "answer.txt"
        started = str(_record(run_dir)["started_at"])
        started_ts = datetime.fromisoformat(started.replace("Z", "+00:00")).timestamp()
        assert answer.stat().st_mtime > started_ts


@pytest.mark.docker
def test_a05_passing_run_records_check(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        runs_dir,
        FakeAdapter("edit"),
    )
    assert code == 0
    run_dir = _run_dir(runs_dir)
    record = _record(run_dir)
    assert record["verdict"] == "pass"
    assert record["check_exit_code"] == 0
    assert record["flags"] == []
    assert (run_dir / "check.log").is_file()


@pytest.mark.docker
def test_a06_failed_harness_still_exits_zero(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        runs_dir,
        FakeAdapter("fail"),
    )
    assert code == 0
    record = _record(_run_dir(runs_dir))
    assert record["verdict"] == "fail"
    assert record["harness_exit_code"] == 3
    assert record["check_exit_code"] != 0


@pytest.mark.docker
def test_a07_cap_records_timeout(
    runs_dir: Path,
    harness_image: None,
) -> None:
    started = time.monotonic()
    code, _out, _err = _run(
        ["run", "--probe", "slow", "--harness", "fake"],
        runs_dir,
        FakeAdapter("sleep"),
    )
    assert time.monotonic() - started < 60
    assert code == 0
    record = _record(_run_dir(runs_dir))
    assert record["verdict"] == "fail"
    assert record["flags"] == ["timeout"]
    assert record["check_exit_code"] is not None


@pytest.mark.docker
def test_a08_egress_has_one_record_per_request(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        runs_dir,
        FakeAdapter("edit"),
    )
    assert code == 0
    egress = _run_dir(runs_dir) / "telemetry" / "egress.jsonl"
    lines = egress.read_text(encoding="utf-8").splitlines()
    assert lines
    for line in lines:
        record = json.loads(line)
        assert isinstance(record, dict)
        assert set(record) == {"ts", "method", "url", "status"}


@pytest.mark.docker
def test_a09_telemetry_headline_is_recorded(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, _out, _err = _run(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        runs_dir,
        FakeAdapter("edit"),
    )
    assert code == 0
    run_dir = _run_dir(runs_dir)
    assert (run_dir / "telemetry" / "telemetry.jsonl").is_file()
    assert sorted(os.listdir(run_dir / "telemetry")) == ["egress.jsonl", "telemetry.jsonl"]
    record = _record(run_dir)
    headline = record["headline"]
    assert isinstance(headline, dict)
    assert headline["tokens_total"] == 1234
    assert headline["egress_requests"] >= 1


@pytest.mark.docker
def test_a10_witness_secret_reaches_container_but_not_disk(
    runs_dir: Path,
    harness_image: None,
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        {**_env(runs_dir), "BENCH_WITNESS": "s3cr3t-witness"},
        out,
        err,
        {"fake": FakeAdapter("edit", witness_secret="BENCH_WITNESS")},  # noqa: S106
    )
    assert code == 0
    suite = _suite_dir(runs_dir)
    run_dir = _run_dir(runs_dir)
    assert (run_dir / "worktree" / "secret-seen").read_text(encoding="utf-8").strip() == "yes"
    for path in suite.rglob("*"):
        if path.is_file():
            assert b"s3cr3t-witness" not in path.read_bytes()


@pytest.mark.docker
def test_a11_missing_secret_stops_before_any_run(
    runs_dir: Path,
    harness_image: None,
) -> None:
    out = io.StringIO()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit", witness_secret="BENCH_WITNESS")},  # noqa: S106
    )
    assert code == 1
    lines = err.getvalue().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("bench: missing secret BENCH_WITNESS")
    assert not list(runs_dir.rglob("run.json"))
    _assert_no_bench_resources()


@pytest.mark.docker
def test_a12_suite_leaves_no_containers_or_networks(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, _out, _err = _run(["run", "--probes", "--harness", "fake"], runs_dir, FakeAdapter("edit"))
    assert code == 0
    _assert_no_bench_resources()


@pytest.mark.docker
def test_a13_stdout_matches_report(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, out, _err = _run(["run", "--probes", "--harness", "fake"], runs_dir, FakeAdapter("edit"))
    assert code == 0
    report = _suite_dir(runs_dir) / "report.md"
    assert out.getvalue() == report.read_text(encoding="utf-8") + f"report: {report}\n"
    text = report.read_text(encoding="utf-8")
    rows = [
        line
        for line in text.splitlines()
        if line.startswith("| ") and not line.startswith("| Run |") and not line.startswith("|---")
    ]
    assert len(rows) == 2
    assert text.count("| edit-ok-r1 |") == 1
    assert text.count("| slow-r1 |") == 1
    assert "| edit-ok-r1 | edit-ok | probe | fake | pass |" in text


@pytest.mark.docker
def test_a14_report_shows_timeout_flag(
    runs_dir: Path,
    harness_image: None,
) -> None:
    code, _out, _err = _run(
        ["run", "--probe", "slow", "--harness", "fake"],
        runs_dir,
        FakeAdapter("sleep"),
    )
    assert code == 0
    report = (_suite_dir(runs_dir) / "report.md").read_text(encoding="utf-8")
    assert "| slow-r1 | slow | probe | fake | fail | timeout |" in report


def test_a15_subprocess_requires_selector(tmp_path: Path, runs_dir: Path) -> None:
    result = subprocess.run(
        [str(BENCH), "run"],
        env=_sub_env(tmp_path, runs_dir),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 2
    assert "usage:" in result.stderr


def test_a16_subprocess_reports_missing_probe(tmp_path: Path, runs_dir: Path) -> None:
    result = subprocess.run(
        [str(BENCH), "run", "--probe", "no-such-probe"],
        env=_sub_env(tmp_path, runs_dir),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 1
    stderr = result.stderr
    assert len(stderr.splitlines()) == 1
    assert stderr.startswith("bench: ")
    assert "no-such-probe" in stderr


def test_a17_subprocess_reports_unknown_harness(tmp_path: Path, runs_dir: Path) -> None:
    result = subprocess.run(
        [str(BENCH), "run", "--probe", "edit-ok", "--harness", "nope"],
        env=_sub_env(tmp_path, runs_dir),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 1
    stderr = result.stderr
    assert len(stderr.splitlines()) == 1
    assert stderr.startswith("bench: ")
    assert "nope" in stderr


@pytest.mark.docker
def test_a18_subprocess_reports_missing_token(
    tmp_path: Path,
    runs_dir: Path,
    harness_image: None,
) -> None:
    environ = _sub_env(tmp_path, runs_dir)
    environ.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
    result = subprocess.run(
        [str(BENCH), "run", "--probe", "edit-ok"],
        env=environ,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 1
    assert result.stderr == (
        "bench: missing secret CLAUDE_CODE_OAUTH_TOKEN: export it from your secret store\n"
    )
    assert _docker("ps", "-a", "--filter", "label=bench.run", "--format", "{{.Names}}") == ""


@pytest.mark.docker
def test_a19_broken_stdout_ends_err_with_broken_pipe_line(
    runs_dir: Path,
    harness_image: None,
) -> None:
    out = _BrokenOut()
    err = io.StringIO()
    code = main(
        ["run", "--probe", "edit-ok", "--harness", "fake"],
        _env(runs_dir),
        out,
        err,
        {"fake": FakeAdapter("edit")},
    )
    assert code == 1
    lines = err.getvalue().splitlines()
    assert lines[-1] == "bench: cannot write to stdout: Broken pipe"
    assert all(line.startswith("bench: ") for line in lines)
    assert "Traceback" not in err.getvalue()
