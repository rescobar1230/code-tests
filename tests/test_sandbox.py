"""Rows SBX-01 to SBX-37: the Docker sandbox lifecycle."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import threading
import time
from collections.abc import Mapping
from pathlib import Path

import pytest
from fakes.fake_adapter import FakeAdapter

import bench.sandbox
from bench.config import repo_root
from bench.errors import SandboxError
from bench.model import ExecResult, HarnessInvocation, Headline, Mount, ProbeSpec
from bench.sandbox import RunPaths, Sandbox, ensure_harness_image
from bench.telemetry import headline

FIXTURES = Path(__file__).parent / "fixtures"
EDIT_OK = FIXTURES / "catalog" / "probes" / "edit-ok"
EDIT_OK_SPEC = ProbeSpec(
    id="edit-ok",
    prompt="edit-ok prompt",
    cap_seconds=600,
    fixture_dir=EDIT_OK / "fixture",
    check_dir=EDIT_OK / "check",
    check_command="bash check.sh",
)
ENV = dict(os.environ)
SUITE = "20261204T014208Z"


def _docker_raw(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    result = _docker_raw(*args)
    assert result.returncode == 0, result.stderr
    return result


def _host_process_args() -> str:
    result = subprocess.run(
        ["ps", "-eo", "args"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def _sbx(run_id: str, tmp_path: Path) -> Sandbox:
    return Sandbox(SUITE, run_id, RunPaths.under(tmp_path / run_id), repo_root())


def _inv(script: str) -> HarnessInvocation:
    return HarnessInvocation(argv=("bash", "-c", script), env={}, secret_names=(), mounts=())


def _ps(run_id: str) -> str:
    return _docker(
        "ps",
        "-a",
        "--filter",
        f"label=bench.run={SUITE}/{run_id}",
        "--format",
        "{{.Names}}",
    ).stdout.strip()


def _nets(run_id: str) -> str:
    return _docker(
        "network",
        "ls",
        "--filter",
        f"label=bench.run={SUITE}/{run_id}",
        "--format",
        "{{.Name}}",
    ).stdout.strip()


def test_sbx_01_run_paths_under() -> None:
    assert RunPaths.under(Path("/r")) == RunPaths(
        run_dir=Path("/r"),
        worktree=Path("/r/worktree"),
        home=Path("/r/home"),
        ca_dir=Path("/r/ca"),
        telemetry_dir=Path("/r/telemetry"),
        telemetry_file=Path("/r/telemetry/telemetry.jsonl"),
        egress_file=Path("/r/telemetry/egress.jsonl"),
    )


def test_sbx_02_run_paths_creates_nothing(tmp_path: Path) -> None:
    RunPaths.under(tmp_path / "run")
    assert (tmp_path / "run").exists() is False


@pytest.mark.docker
def test_sbx_03_context_matches_constants(tmp_path: Path) -> None:
    context = _sbx("sbx-03", tmp_path).context()
    assert context.workdir == "/work"
    assert context.home == "/home/bench"
    assert context.proxy_url == "http://proxy:8080"
    assert context.otlp_endpoint == "http://collector:4318"
    assert context.ca_cert_path == "/etc/bench/ca.pem"
    assert context.no_proxy == ("127.0.0.1", "localhost", "collector")
    assert _ps("sbx-03") == ""


def test_sbx_04_seed_worktree_preserves_modes_and_symlinks(tmp_path: Path) -> None:
    source = tmp_path / "src"
    (source / "bin").mkdir(parents=True)
    (source / "a.txt").write_text("alpha\n", encoding="utf-8")
    (source / "bin" / "run.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (source / "bin" / "run.sh").chmod(0o755)
    (source / "link").symlink_to("a.txt")
    (source / "dangling").symlink_to("missing.txt")
    paths = RunPaths.under(tmp_path / "sbx-04")
    paths.worktree.mkdir(parents=True)
    _sbx("sbx-04", tmp_path).seed_worktree(source)
    worktree = paths.worktree
    assert (worktree / "a.txt").read_text(encoding="utf-8") == "alpha\n"
    assert stat.S_IMODE((worktree / "a.txt").stat().st_mode) == 0o644
    assert stat.S_IMODE((worktree / "bin" / "run.sh").stat().st_mode) == 0o755
    assert (worktree / "link").is_symlink()
    assert os.readlink(worktree / "link") == "a.txt"
    assert (worktree / "dangling").is_symlink()
    assert os.readlink(worktree / "dangling") == "missing.txt"
    assert sorted(path.name for path in source.iterdir()) == ["a.txt", "bin", "dangling", "link"]
    assert (source / "a.txt").read_bytes() == b"alpha\n"


def test_sbx_05_seed_worktree_copies_fixture_without_modifying_it(tmp_path: Path) -> None:
    paths = RunPaths.under(tmp_path / "sbx-05")
    paths.worktree.mkdir(parents=True)
    _sbx("sbx-05", tmp_path).seed_worktree(EDIT_OK / "fixture")
    assert sorted(path.name for path in paths.worktree.iterdir()) == ["README.md"]
    assert (paths.worktree / "README.md").read_text(encoding="utf-8") == "edit-ok fixture\n"
    assert sorted(path.name for path in (EDIT_OK / "fixture").iterdir()) == ["README.md"]
    assert (EDIT_OK / "fixture" / "README.md").read_bytes() == b"edit-ok fixture\n"


@pytest.mark.docker
def test_sbx_06_enter_creates_layout_and_containers(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-06")
    sandbox = _sbx("sbx-06", tmp_path)
    with sandbox as entered:
        assert entered is sandbox
        assert paths.worktree.is_dir()
        assert paths.home.is_dir()
        assert paths.ca_dir.is_dir()
        assert paths.telemetry_dir.is_dir()
        assert paths.egress_file.exists()
        ca = paths.ca_dir / "mitmproxy-ca-cert.pem"
        assert ca.exists()
        assert ca.read_text(encoding="utf-8").splitlines()[0] == "-----BEGIN CERTIFICATE-----"
        assert ca.stat().st_uid == os.getuid()
        assert sorted(_ps("sbx-06").split()) == [
            f"bench-{SUITE}-sbx-06-collector",
            f"bench-{SUITE}-sbx-06-proxy",
        ]
        assert _nets("sbx-06") == f"bench-{SUITE}-sbx-06"


@pytest.mark.docker
def test_sbx_07_network_is_internal_and_proxy_has_bridge(
    tmp_path: Path,
    harness_image: None,
) -> None:
    with _sbx("sbx-07", tmp_path):
        internal = _docker(
            "network",
            "inspect",
            f"bench-{SUITE}-sbx-07",
            "--format",
            "{{.Internal}}",
        ).stdout.strip()
        proxy = _docker(
            "inspect",
            f"bench-{SUITE}-sbx-07-proxy",
            "--format",
            "{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}",
        ).stdout.split()
        collector = _docker(
            "inspect",
            f"bench-{SUITE}-sbx-07-collector",
            "--format",
            "{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}",
        ).stdout.split()
        assert internal == "true"
        assert sorted(proxy) == [f"bench-{SUITE}-sbx-07", "bridge"]
        assert sorted(collector) == [f"bench-{SUITE}-sbx-07"]


@pytest.mark.docker
def test_sbx_08_harness_has_no_direct_internet(
    tmp_path: Path,
    harness_image: None,
) -> None:
    with _sbx("sbx-08", tmp_path) as sandbox:
        ip = sandbox.run_harness(_inv("curl -sS -m 5 -o /dev/null http://1.1.1.1/"), 30, ENV)
        host = sandbox.run_harness(_inv("curl -sS -m 5 -o /dev/null https://example.com/"), 30, ENV)
        assert ip.exit_code == 7
        assert "Failed to connect" in ip.stderr
        assert ip.timed_out is False
        assert host.exit_code == 6
        assert "Could not resolve host" in host.stderr


@pytest.mark.docker
@pytest.mark.internet
def test_sbx_09_proxy_reaches_internet_and_logs_egress(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-09")
    with _sbx("sbx-09", tmp_path) as sandbox:
        result = sandbox.run_harness(
            _inv(
                "curl -sS -m 20 --cacert /etc/bench/ca.pem -x http://proxy:8080 "
                "-o /dev/null -w '%{http_code}' https://example.com/"
            ),
            60,
            ENV,
        )
        assert result.exit_code == 0
        assert result.stdout == "200"
    lines = paths.egress_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert set(record) == {"ts", "method", "url", "status"}
    assert record["method"] == "GET"
    assert record["url"] == "https://example.com/"
    assert record["status"] == 200


@pytest.mark.docker
def test_sbx_10_proxy_logs_collector_request(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-10")
    with _sbx("sbx-10", tmp_path) as sandbox:
        result = sandbox.run_harness(
            _inv(
                "curl -sS -m 10 -x http://proxy:8080 -o /dev/null -w '%{http_code}' "
                "http://collector:4318/v1/traces"
            ),
            30,
            ENV,
        )
        assert result.exit_code == 0
        assert result.stdout == "405"
    records = [
        json.loads(line) for line in paths.egress_file.read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 1
    assert records[0]["method"] == "GET"
    assert records[0]["url"] == "http://collector:4318/v1/traces"
    assert records[0]["status"] == 405


@pytest.mark.docker
def test_sbx_11_harness_runs_as_host_user_with_read_only_ca(
    tmp_path: Path,
    harness_image: None,
) -> None:
    with _sbx("sbx-11", tmp_path) as sandbox:
        result = sandbox.run_harness(
            _inv(
                'id -u; id -g; pwd; echo "$HOME"; head -1 /etc/bench/ca.pem; '
                "echo x >> /etc/bench/ca.pem"
            ),
            30,
            ENV,
        )
        assert result.stdout == (
            f"{os.getuid()}\n{os.getgid()}\n/work\n/home/bench\n-----BEGIN CERTIFICATE-----\n"
        )
        assert result.exit_code == 1
        assert "Read-only file system" in result.stderr


@pytest.mark.docker
def test_sbx_12_harness_writes_worktree_and_home(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-12")
    with _sbx("sbx-12", tmp_path) as sandbox:
        result = sandbox.run_harness(
            _inv("echo w > /work/new.txt && echo h > /home/bench/h.txt"), 30, ENV
        )
        assert result.exit_code == 0
        assert (paths.worktree / "new.txt").read_text(encoding="utf-8") == "w\n"
        assert (paths.worktree / "new.txt").stat().st_uid == os.getuid()
        assert (paths.home / "h.txt").read_text(encoding="utf-8") == "h\n"


@pytest.mark.docker
def test_sbx_13_harness_receives_secret_by_name(
    tmp_path: Path,
    harness_image: None,
) -> None:
    invocation = HarnessInvocation(
        argv=("bash", "-c", 'printf \'%s|%s\' "$PLAIN" "$BENCH_SBX_SECRET"'),
        env={"PLAIN": "v1"},
        secret_names=("BENCH_SBX_SECRET",),
        mounts=(),
    )
    with _sbx("sbx-13", tmp_path) as sandbox:
        result = sandbox.run_harness(invocation, 30, {**ENV, "BENCH_SBX_SECRET": "s3cr3t-witness"})
        assert result.exit_code == 0
        assert result.stdout == "v1|s3cr3t-witness"


@pytest.mark.docker
def test_sbx_14_secret_never_appears_in_process_arguments(
    tmp_path: Path,
    harness_image: None,
) -> None:
    invocation = HarnessInvocation(
        argv=("bash", "-c", "sleep 5"),
        env={},
        secret_names=("BENCH_SBX_SECRET",),
        mounts=(),
    )
    results: list[ExecResult] = []
    lines: list[str] = []
    seen = False

    def run() -> None:
        with _sbx("sbx-14", tmp_path) as sandbox:
            results.append(
                sandbox.run_harness(invocation, 30, {**ENV, "BENCH_SBX_SECRET": "s3cr3t-witness"})
            )

    thread = threading.Thread(target=run)
    thread.start()
    while thread.is_alive():
        lines.append(_host_process_args())
        names = _docker(
            "ps",
            "--filter",
            f"name=bench-{SUITE}-sbx-14-harness",
            "--format",
            "{{.Names}}",
        ).stdout.split()
        if f"bench-{SUITE}-sbx-14-harness" in names:
            seen = True
            break
        time.sleep(0.2)
    thread.join()
    assert seen
    assert not any("s3cr3t-witness" in line for line in lines)
    assert results[0].exit_code == 0


@pytest.mark.docker
def test_sbx_15_absent_secret_is_unset_in_container(
    tmp_path: Path,
    harness_image: None,
) -> None:
    invocation = HarnessInvocation(
        argv=("bash", "-c", 'echo "${BENCH_SBX_ABSENT-unset}"'),
        env={},
        secret_names=("BENCH_SBX_ABSENT",),
        mounts=(),
    )
    environ = {key: value for key, value in ENV.items() if key != "BENCH_SBX_ABSENT"}
    with _sbx("sbx-15", tmp_path) as sandbox:
        result = sandbox.run_harness(invocation, 30, environ)
        assert result.exit_code == 0
        assert result.stdout == "unset\n"


@pytest.mark.docker
def test_sbx_16_harness_mounts_read_only_and_creates_parent_dirs(
    tmp_path: Path,
    harness_image: None,
) -> None:
    config = tmp_path / "cfg.yml"
    config.write_text("cfg: 1\n", encoding="utf-8")
    paths = RunPaths.under(tmp_path / "sbx-16")
    invocation = HarnessInvocation(
        argv=(
            "bash",
            "-c",
            "cat /home/bench/.omp/agent/config.yml; echo y >> /home/bench/.omp/agent/config.yml",
        ),
        env={},
        secret_names=(),
        mounts=(Mount(source=config, target="/home/bench/.omp/agent/config.yml"),),
    )
    with _sbx("sbx-16", tmp_path) as sandbox:
        result = sandbox.run_harness(invocation, 30, ENV)
        assert result.stdout == "cfg: 1\n"
        assert result.exit_code == 1
        assert "Read-only file system" in result.stderr
        assert (paths.home / ".omp" / "agent").is_dir()
        assert config.read_text(encoding="utf-8") == "cfg: 1\n"


@pytest.mark.docker
def test_sbx_17_harness_cap_kills_container(
    tmp_path: Path,
    harness_image: None,
) -> None:
    with _sbx("sbx-17", tmp_path) as sandbox:
        started = time.monotonic()
        result = sandbox.run_harness(_inv("echo started; sleep 3600"), 2, ENV)
        elapsed = time.monotonic() - started
        assert result.timed_out is True
        assert result.exit_code == 137
        assert result.stdout == "started\n"
        assert 2 <= result.seconds < 30
        assert elapsed < 30
    assert _docker("ps", "-a", "--filter", f"name=bench-{SUITE}-sbx-17-harness", "-q").stdout == ""


@pytest.mark.docker
def test_sbx_18_harness_captures_output_and_exit_code(
    tmp_path: Path,
    harness_image: None,
) -> None:
    with _sbx("sbx-18", tmp_path) as sandbox:
        result = sandbox.run_harness(_inv("echo out; echo err >&2; exit 3"), 30, ENV)
        assert result.exit_code == 3
        assert result.stdout == "out\n"
        assert result.stderr == "err\n"
        assert result.timed_out is False
        assert result.seconds >= 0


@pytest.mark.docker
def test_sbx_19_check_passes_on_correct_answer(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-19")
    with _sbx("sbx-19", tmp_path) as sandbox:
        sandbox.seed_worktree(EDIT_OK / "fixture")
        (paths.worktree / "answer.txt").write_text("edit-ok prompt\n", encoding="utf-8")
        result = sandbox.run_check(EDIT_OK_SPEC)
        assert result.exit_code == 0
        assert result.stdout == ""
        assert result.timed_out is False
    assert _docker("ps", "-a", "--filter", f"name=bench-{SUITE}-sbx-19-check", "-q").stdout == ""


@pytest.mark.docker
def test_sbx_20_check_fails_on_missing_answer(
    tmp_path: Path,
    harness_image: None,
) -> None:
    with _sbx("sbx-20", tmp_path) as sandbox:
        sandbox.seed_worktree(EDIT_OK / "fixture")
        result = sandbox.run_check(EDIT_OK_SPEC)
        assert result.exit_code == 1
        assert result.stdout == "answer.txt missing\n"


@pytest.mark.docker
def test_sbx_21_check_worktree_is_read_only(tmp_path: Path, harness_image: None) -> None:
    check = tmp_path / "chk"
    check.mkdir()
    (check / "check.sh").write_text("echo x > /work/probe.txt\n", encoding="utf-8")
    probe = ProbeSpec(
        id="ro",
        prompt="p",
        cap_seconds=600,
        fixture_dir=EDIT_OK / "fixture",
        check_dir=check,
        check_command="bash check.sh",
    )
    paths = RunPaths.under(tmp_path / "sbx-21")
    with _sbx("sbx-21", tmp_path) as sandbox:
        result = sandbox.run_check(probe)
        assert result.exit_code == 1
        assert "Read-only file system" in result.stderr
        assert (paths.worktree / "probe.txt").exists() is False


@pytest.mark.docker
def test_sbx_22_check_runs_without_network(tmp_path: Path, harness_image: None) -> None:
    check = tmp_path / "chk"
    check.mkdir()
    (check / "check.sh").write_text(
        'pwd; echo "$HOME"; id -u; curl -sS -m 5 -x http://proxy:8080 http://collector:4318/\n',
        encoding="utf-8",
    )
    probe = ProbeSpec(
        id="net",
        prompt="p",
        cap_seconds=600,
        fixture_dir=EDIT_OK / "fixture",
        check_dir=check,
        check_command="bash check.sh",
    )
    with _sbx("sbx-22", tmp_path) as sandbox:
        result = sandbox.run_check(probe)
        assert result.stdout == f"/check\n/home/bench\n{os.getuid()}\n"
        assert result.exit_code == 5
        assert "Could not resolve proxy" in result.stderr


@pytest.mark.docker
def test_sbx_23_check_cap_is_read_at_call_time(
    tmp_path: Path,
    harness_image: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bench.sandbox, "CHECK_CAP_SECONDS", 2)
    check = tmp_path / "chk"
    check.mkdir()
    (check / "check.sh").write_text("sleep 60\n", encoding="utf-8")
    probe = ProbeSpec(
        id="slow-check",
        prompt="p",
        cap_seconds=600,
        fixture_dir=EDIT_OK / "fixture",
        check_dir=check,
        check_command="bash check.sh",
    )
    with _sbx("sbx-23", tmp_path) as sandbox:
        result = sandbox.run_check(probe)
        assert result.timed_out is True
        assert result.exit_code == 137
        assert result.seconds < 30


@pytest.mark.docker
def test_sbx_24_exit_removes_resources_but_keeps_run_dir(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-24")
    with _sbx("sbx-24", tmp_path) as sandbox:
        assert sandbox.run_harness(_inv("true"), 30, ENV).exit_code == 0
    assert _ps("sbx-24") == ""
    assert _nets("sbx-24") == ""
    assert _docker("network", "ls", "--filter", f"name=bench-{SUITE}-sbx-24", "-q").stdout == ""
    assert paths.run_dir.exists()
    assert paths.worktree.exists()
    assert paths.telemetry_file.exists()
    assert (paths.ca_dir / "mitmproxy-ca-cert.pem").exists()


@pytest.mark.docker
def test_sbx_25_exit_propagates_exception_and_cleans_up(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-25")
    with pytest.raises(RuntimeError, match="boom"), _sbx("sbx-25", tmp_path):
        raise RuntimeError("boom")
    assert _ps("sbx-25") == ""
    assert _nets("sbx-25") == ""
    assert paths.run_dir.exists()


@pytest.mark.docker
def test_sbx_26_exit_flushes_telemetry(tmp_path: Path, harness_image: None) -> None:
    paths = RunPaths.under(tmp_path / "sbx-26")
    with _sbx("sbx-26", tmp_path) as sandbox:
        adapter = FakeAdapter("edit")
        sandbox.run_harness(adapter.invocation("sbx prompt", sandbox.context()), 60, ENV)
    assert (paths.worktree / "answer.txt").read_text(encoding="utf-8") == "sbx prompt\n"
    records = [
        json.loads(line) for line in paths.egress_file.read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 1
    assert records[0]["method"] == "POST"
    assert records[0]["url"] == "http://collector:4318/v1/traces"
    assert records[0]["status"] == 200
    assert headline(paths.telemetry_file, 0.0) == Headline(
        wall_seconds=0.0, tokens_total=1234, egress_requests=1
    )


@pytest.mark.docker
def test_sbx_27_enter_reports_missing_bind_source_and_cleans_up(
    tmp_path: Path,
    harness_image: None,
) -> None:
    assets = tmp_path / "no-assets"
    assets.mkdir()
    paths = RunPaths.under(tmp_path / "sbx-27")
    with pytest.raises(SandboxError) as excinfo, Sandbox(SUITE, "sbx-27", paths, assets):
        pass
    message = str(excinfo.value)
    assert "run" in message
    assert "bind source path does not exist" in message
    assert "docker run --help" not in message
    assert _ps("sbx-27") == ""
    assert _nets("sbx-27") == ""


@pytest.mark.docker
def test_sbx_28_ensure_harness_image_builds_once_and_is_a_no_op(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bench.sandbox, "HARNESS_IMAGE", "bench-harness:sbx-28")
    try:
        _docker_raw("rmi", "-f", "bench-harness:sbx-28")
        first: object = ensure_harness_image(repo_root())  # type: ignore[func-returns-value]
        assert first is None
        assert _docker_raw("image", "inspect", "bench-harness:sbx-28").returncode == 0
        result = _docker(
            "run",
            "--rm",
            "bench-harness:sbx-28",
            "bash",
            "-c",
            'id; echo "$HOME"; command -v git curl jq python3 bash',
        )
        assert result.stdout == (
            "uid=1000(bench) gid=1000(bench) groups=1000(bench)\n"
            "/home/bench\n"
            "/usr/bin/git\n/usr/bin/curl\n/usr/bin/jq\n/usr/bin/python3\n/usr/bin/bash\n"
        )
        empty = tmp_path / "empty"
        empty.mkdir()
        second: object = ensure_harness_image(empty)  # type: ignore[func-returns-value]
        assert second is None
    finally:
        _docker_raw("rmi", "-f", "bench-harness:sbx-28")


@pytest.mark.docker
def test_sbx_29_ensure_harness_image_reports_build_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bench.sandbox, "HARNESS_IMAGE", "bench-harness:sbx-29")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SandboxError) as excinfo:
        ensure_harness_image(empty)
    assert "build" in str(excinfo.value)
    assert "not found" in str(excinfo.value)
    bad = tmp_path / "bad"
    (bad / "docker" / "harness").mkdir(parents=True)
    (bad / "docker" / "harness" / "Dockerfile").write_text(
        "FROM debian:trixie-20261123-slim"
        "@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0\n"
        "RUN exit 7\n",
        encoding="utf-8",
    )
    with pytest.raises(SandboxError) as excinfo:
        ensure_harness_image(bad)
    assert "build" in str(excinfo.value)
    assert _docker_raw("image", "inspect", "bench-harness:sbx-29").returncode == 1


def test_sbx_30_seed_worktree_maps_copy_failure(tmp_path: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root can read a 0o000 file")
    source = tmp_path / "src"
    source.mkdir()
    (source / "a.txt").write_text("alpha\n", encoding="utf-8")
    locked = source / "locked.txt"
    locked.write_text("x\n", encoding="utf-8")
    locked.chmod(0o000)
    RunPaths.under(tmp_path / "sbx-30").worktree.mkdir(parents=True)
    try:
        with pytest.raises(SandboxError) as excinfo:
            _sbx("sbx-30", tmp_path).seed_worktree(source)
    finally:
        locked.chmod(0o644)
    assert str(excinfo.value).startswith(f"copy {source}: ")
    assert "Permission denied" in str(excinfo.value)


def test_sbx_31_enter_creates_run_dir_first(tmp_path: Path) -> None:
    (tmp_path / "file").write_text("x\n", encoding="utf-8")
    paths = RunPaths.under(tmp_path / "file" / "sbx-31")
    with pytest.raises(SandboxError) as excinfo, Sandbox(SUITE, "sbx-31", paths, repo_root()):
        pass
    assert str(excinfo.value) == (
        f"create {paths.run_dir}: [Errno 20] Not a directory: '{paths.run_dir}'"
    )


@pytest.mark.docker
def test_sbx_32_enter_refuses_existing_run_dir(tmp_path: Path) -> None:
    paths = RunPaths.under(tmp_path / "sbx-32")
    paths.run_dir.mkdir()
    with pytest.raises(SandboxError) as excinfo, Sandbox(SUITE, "sbx-32", paths, repo_root()):
        pass
    assert str(excinfo.value) == (
        f"create {paths.run_dir}: [Errno 17] File exists: '{paths.run_dir}'"
    )
    assert os.listdir(paths.run_dir) == []
    assert _ps("sbx-32") == ""
    assert _nets("sbx-32") == ""


@pytest.mark.docker
def test_sbx_33_refused_enter_keeps_running_sandbox(
    tmp_path: Path,
    harness_image: None,
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-33")
    with Sandbox(SUITE, "sbx-33", paths, repo_root()):
        with pytest.raises(SandboxError) as excinfo, Sandbox(SUITE, "sbx-33", paths, repo_root()):
            pass
        assert str(excinfo.value) == (
            f"create {paths.run_dir}: [Errno 17] File exists: '{paths.run_dir}'"
        )
        assert sorted(_ps("sbx-33").split()) == [
            f"bench-{SUITE}-sbx-33-collector",
            f"bench-{SUITE}-sbx-33-proxy",
        ]
        assert _nets("sbx-33") == f"bench-{SUITE}-sbx-33"


class _FakeDocker:
    """Record every ``docker`` argv and answer it without a daemon."""

    def __init__(self, paths: RunPaths, *, collector_ready: bool = True) -> None:
        self.calls: list[list[str]] = []
        self._paths = paths
        self._collector_ready = collector_ready

    def __call__(
        self,
        args: list[str],
        *,
        timeout: float,
        environ: Mapping[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        stdout = ""
        stderr = ""
        if args[0] == "start" and args[1].endswith("-proxy"):
            (self._paths.ca_dir / "mitmproxy-ca-cert.pem").write_text("ca\n", encoding="utf-8")
        elif args[0] == "logs" and args[1].endswith("-collector"):
            stderr = "info\tservice.go:258\tEverything is ready.\n" if self._collector_ready else ""
        elif args[0] == "wait":
            stdout = "0\n"
        elif args[:2] == ["ps", "-aq"]:
            stdout = "c1\nc2\n"
        elif args[:3] == ["network", "ls", "-q"]:
            stdout = "n1\n"
        return subprocess.CompletedProcess(["docker", *args], 0, stdout, stderr)


def _fake_docker(
    monkeypatch: pytest.MonkeyPatch, paths: RunPaths, *, collector_ready: bool = True
) -> _FakeDocker:
    fake = _FakeDocker(paths, collector_ready=collector_ready)
    monkeypatch.setattr(bench.sandbox, "_docker", fake)
    return fake


def test_sbx_34_every_labelled_or_named_argv_carries_the_suite_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-34")
    fake = _fake_docker(monkeypatch, paths)
    with Sandbox(SUITE, "sbx-34", paths, repo_root()) as sandbox:
        sandbox.run_harness(_inv("true"), 30, ENV)
        sandbox.run_check(EDIT_OK_SPEC)
    flagged = [argv for argv in fake.calls if {"--label", "--name", "--filter"} & set(argv)]
    assert len(flagged) == 7
    for argv in flagged:
        assert any(SUITE in arg for arg in argv), argv


def test_sbx_35_enter_waits_for_collector_before_harness_starts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = RunPaths.under(tmp_path / "sbx-35")
    fake = _fake_docker(monkeypatch, paths)
    collector = f"bench-{SUITE}-sbx-35-collector"
    harness = f"bench-{SUITE}-sbx-35-harness"
    with Sandbox(SUITE, "sbx-35", paths, repo_root()) as sandbox:
        sandbox.run_harness(_inv("true"), 30, ENV)
    started = next(i for i, argv in enumerate(fake.calls) if argv[0] == "run")
    polled = fake.calls.index(["logs", collector])
    created = next(
        i for i, argv in enumerate(fake.calls) if argv[0] == "create" and harness in argv
    )
    assert started < polled < created


def test_sbx_36_enter_raises_when_collector_never_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bench.sandbox, "COLLECTOR_WAIT_SECONDS", 0.5)
    paths = RunPaths.under(tmp_path / "sbx-36")
    fake = _fake_docker(monkeypatch, paths, collector_ready=False)
    started = time.monotonic()
    with pytest.raises(SandboxError) as excinfo, Sandbox(SUITE, "sbx-36", paths, repo_root()):
        pass
    assert time.monotonic() - started < 10
    assert f"bench-{SUITE}-sbx-36-collector" in str(excinfo.value)
    assert not any(argv[0] == "create" for argv in fake.calls)
    assert ["network", "rm", "n1"] in fake.calls


@pytest.mark.docker
def test_sbx_37_real_collector_is_ready_when_enter_returns(
    tmp_path: Path, harness_image: None
) -> None:
    with _sbx("sbx-37", tmp_path):
        logs = _docker("logs", f"bench-{SUITE}-sbx-37-collector")
        assert "Everything is ready" in logs.stdout + logs.stderr
