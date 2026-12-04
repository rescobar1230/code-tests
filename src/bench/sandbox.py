"""Docker lifecycle for one Run.

Per Run the sandbox creates, all labelled ``bench.run=<suite_id>/<run_id>``:

- an internal network ``bench-<suite_id>-<run_id>`` (no route to the internet);
- the collector container (alias ``collector``), OTLP/HTTP on 4318, tailing
  ``<run_dir>/telemetry/egress.jsonl`` and writing
  ``<run_dir>/telemetry/telemetry.jsonl``;
- the proxy container (alias ``proxy``), port 8080, also attached to the
  default ``bridge`` network so it alone can reach the internet; its CA lives
  in ``<run_dir>/ca``;
- one Harness container per ``run_harness`` call and one Check container per
  ``run_check`` call, both on the internal network only.

No secret value ever appears in a ``docker`` argument list: secrets pass as
``-e NAME`` and Docker reads them from the ``bench`` process environment.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType

from bench.errors import SandboxError
from bench.model import ExecResult, HarnessContext, HarnessInvocation, Mount, ProbeSpec

HARNESS_IMAGE = "bench-harness:s1"
PROXY_IMAGE = (
    "mitmproxy/mitmproxy:12.3.1"
    "@sha256:2711066c855659b5af8b1dbb84494ed3eff69b42ece439c60b4fe09a2db829d4"
)
COLLECTOR_IMAGE = (
    "otel/opentelemetry-collector-contrib:0.166.0"
    "@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f"
)
WORKDIR = "/work"
HOME = "/home/bench"
CA_CERT_PATH = "/etc/bench/ca.pem"
PROXY_URL = "http://proxy:8080"
OTLP_ENDPOINT = "http://collector:4318"
NO_PROXY = ("127.0.0.1", "localhost", "collector")
CHECK_CAP_SECONDS = 120
CA_WAIT_SECONDS = 30
COLLECTOR_WAIT_SECONDS = 30

_CHECK_DIR = "/check"
_ADDON_PATH = "/addon.py"
_COLLECTOR_CONFIG_PATH = "/etc/otelcol-contrib/config.yaml"
_COLLECTOR_READY_LINE = "Everything is ready"
_PROXY_CA_DIR = "/home/mitmproxy/.mitmproxy"
_TELEMETRY_DIR = "/out"
_DOCKER_TIMEOUT_SECONDS = 60
_BUILD_TIMEOUT_SECONDS = 900
_STOP_TIMEOUT_SECONDS = 30
_POLL_INTERVAL_SECONDS = 0.25


def _docker(
    args: Sequence[str],
    *,
    timeout: float,
    environ: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run ``docker`` with the project's fixed capture options."""
    return subprocess.run(
        ["docker", *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=None if environ is None else dict(environ),
    )


def _docker_error_line(result: subprocess.CompletedProcess[str]) -> str:
    """Return docker's first non-empty stderr line, then stdout, then the status."""
    for stream in (result.stderr, result.stdout):
        for line in stream.splitlines():
            if line.strip():
                return line.strip()
    return f"exit status {result.returncode}"


def _checked(
    verb: str,
    args: Sequence[str],
    *,
    timeout: float = _DOCKER_TIMEOUT_SECONDS,
    environ: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run ``docker`` and raise ``SandboxError`` on a non-zero exit."""
    try:
        result = _docker(args, timeout=timeout, environ=environ)
    except subprocess.TimeoutExpired as exc:
        raise SandboxError(f"docker {verb}: timed out after {timeout:g}s") from exc
    except OSError as exc:
        raise SandboxError(f"docker {verb}: {exc}") from exc
    if result.returncode != 0:
        raise SandboxError(f"docker {verb}: {_docker_error_line(result)}")
    return result


def _best_effort(
    args: Sequence[str],
    *,
    environ: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str] | None:
    """Run ``docker`` and return the result, or ``None`` on any failure."""
    try:
        return _docker(args, timeout=_STOP_TIMEOUT_SECONDS, environ=environ)
    except OSError, subprocess.SubprocessError:
        return None


def _mount_argument(source: Path, target: str, *, read_only: bool) -> str:
    """Return one ``--mount`` value binding ``source`` at ``target``."""
    options = f"type=bind,source={source.resolve()},target={target}"
    return f"{options},readonly" if read_only else options


def _create_directory(path: Path, *, exist_ok: bool = True) -> None:
    """Create ``path`` and its parents, mapping ``OSError`` to ``SandboxError``."""
    try:
        path.mkdir(parents=True, exist_ok=exist_ok)
    except OSError as exc:
        raise SandboxError(f"create {path}: {exc}") from exc


def _user_argument() -> str:
    """Return the host uid and gid as Docker's ``--user`` value."""
    return f"{os.getuid()}:{os.getgid()}"


@dataclass(frozen=True, slots=True)
class RunPaths:
    """Host paths of one Run's directory."""

    run_dir: Path
    worktree: Path
    home: Path
    ca_dir: Path
    telemetry_dir: Path
    telemetry_file: Path
    egress_file: Path

    @classmethod
    def under(cls, run_dir: Path) -> RunPaths:
        """Return the layout under ``run_dir``.

        Subdirectories: ``worktree/``, ``home/``, ``ca/``, ``telemetry/``.
        ``telemetry_file`` is ``telemetry/telemetry.jsonl`` and ``egress_file``
        is ``telemetry/egress.jsonl``. Pure: creates nothing on disk.
        """
        telemetry_dir = run_dir / "telemetry"
        return cls(
            run_dir=run_dir,
            worktree=run_dir / "worktree",
            home=run_dir / "home",
            ca_dir=run_dir / "ca",
            telemetry_dir=telemetry_dir,
            telemetry_file=telemetry_dir / "telemetry.jsonl",
            egress_file=telemetry_dir / "egress.jsonl",
        )


def ensure_harness_image(assets_dir: Path) -> None:
    """Build ``HARNESS_IMAGE`` from ``<assets_dir>/docker/harness`` when it is absent.

    Present means ``docker image inspect HARNESS_IMAGE`` succeeds; then nothing
    is built and ``assets_dir`` is not read, so a second call is a no-op.
    ``HARNESS_IMAGE`` is read at call time.

    Raises ``SandboxError`` with Docker's stderr when the build fails or the
    Docker daemon is unreachable.
    """
    # Adapted from https://github.com/ApodexAI/FrontierAgent/blob/0991a7a9f8cb39ad43939aa6fa8a039226a04ef1/apodex/docker.py#L149-L182 (Apache-2.0), ApodexAI  # noqa: E501
    image = HARNESS_IMAGE
    try:
        probe = _docker(["image", "inspect", image], timeout=_DOCKER_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as exc:
        raise SandboxError(
            f"docker image inspect: timed out after {_DOCKER_TIMEOUT_SECONDS:g}s"
        ) from exc
    except OSError as exc:
        raise SandboxError(f"docker image inspect: {exc}") from exc
    if probe.returncode == 0:
        return
    context = assets_dir / "docker" / "harness"
    _checked("build", ["build", "-t", image, str(context)], timeout=_BUILD_TIMEOUT_SECONDS)


class Sandbox:
    """Context manager owning one Run's containers and network."""

    def __init__(self, suite_id: str, run_id: str, paths: RunPaths, assets_dir: Path) -> None:
        """Bind to one Run of one Suite; nothing starts until ``__enter__``."""
        self._suite_id = suite_id
        self._run_id = run_id
        self._paths = paths
        self._assets_dir = assets_dir

    @property
    def _label(self) -> str:
        """Return this Run's Docker label filter value."""
        return f"bench.run={self._suite_id}/{self._run_id}"

    @property
    def _network_name(self) -> str:
        """Return this Run's network name."""
        return f"bench-{self._suite_id}-{self._run_id}"

    @property
    def _collector_name(self) -> str:
        """Return this Run's collector container name."""
        return f"{self._network_name}-collector"

    @property
    def _proxy_name(self) -> str:
        """Return this Run's proxy container name."""
        return f"{self._network_name}-proxy"

    @property
    def _harness_name(self) -> str:
        """Return this Run's Harness container name."""
        return f"{self._network_name}-harness"

    @property
    def _check_name(self) -> str:
        """Return this Run's Check container name."""
        return f"{self._network_name}-check"

    def __enter__(self) -> Sandbox:
        """Create the directories, network, collector, and proxy; wait for both to be ready.

        Creates ``run_dir``, which must not exist yet (``mkdir`` with
        ``parents=True, exist_ok=False``), then ``worktree/``, ``home/``,
        ``ca/``, ``telemetry/`` and an empty ``egress_file``. An ``OSError``
        creating any of them raises ``SandboxError`` ``create <path>: <error>``
        (``<error>`` is ``str()`` of the ``OSError``), so a ``run_dir`` left by an
        earlier Suite with the same id fails before any container starts. That
        failure touches no container or network: resources labelled with the
        same ``<suite_id>/<run_id>`` belong to that earlier Suite and keep running.
        Containers are named ``bench-<suite_id>-<run_id>-collector`` and
        ``bench-<suite_id>-<run_id>-proxy``. Host paths are
        bound with ``--mount type=bind``, so a missing host path fails the step.
        The collector reads ``<assets_dir>/docker/collector/config.yaml`` at
        ``/etc/otelcol-contrib/config.yaml`` (read-only) and binds
        ``telemetry_dir`` at ``/out``. After starting it, ``docker logs`` on the
        collector is polled until its output holds ``Everything is ready``,
        before the proxy is created. The proxy runs
        ``mitmdump --listen-port 8080 -s /addon.py`` with
        ``<assets_dir>/docker/proxy/addon.py`` at ``/addon.py`` (read-only),
        ``ca_dir`` at ``/home/mitmproxy/.mitmproxy``, and ``telemetry_dir`` at
        ``/out``. The CA file is ``<ca_dir>/mitmproxy-ca-cert.pem``.

        Raises ``SandboxError`` when any step fails, the collector is not ready
        within ``COLLECTOR_WAIT_SECONDS`` (the message names the collector
        container), or the CA file does not appear within ``CA_WAIT_SECONDS``;
        whatever containers and networks were created are removed first.
        """
        # Adapted from https://github.com/SREGym/SREGym/blob/41ddeeaca5806912e3a8043b5487104e09b74d4d/sregym/service/docker_egress.py#L193-L256 (MIT), SREGym  # noqa: E501
        self._create_layout()
        try:
            _checked(
                "network create",
                ["network", "create", "--internal", "--label", self._label, self._network_name],
            )
            self._start_collector()
            self._start_proxy()
        except BaseException:
            self._cleanup()
            raise
        return self

    def _create_layout(self) -> None:
        """Create the Run's directories and empty egress file, mapping ``OSError``."""
        paths = self._paths
        _create_directory(paths.run_dir, exist_ok=False)
        for directory in (paths.worktree, paths.home, paths.ca_dir, paths.telemetry_dir):
            _create_directory(directory)
        try:
            paths.egress_file.write_text("", encoding="utf-8")
        except OSError as exc:
            raise SandboxError(f"create {paths.egress_file}: {exc}") from exc

    def _start_collector(self) -> None:
        """Start the collector container on this Run's network, then wait until it is ready."""
        config = self._assets_dir / "docker" / "collector" / "config.yaml"
        _checked(
            "run",
            [
                "run",
                "--detach",
                "--name",
                self._collector_name,
                "--label",
                self._label,
                "--network",
                self._network_name,
                "--network-alias",
                "collector",
                "--user",
                _user_argument(),
                "--mount",
                _mount_argument(config, _COLLECTOR_CONFIG_PATH, read_only=True),
                "--mount",
                _mount_argument(self._paths.telemetry_dir, _TELEMETRY_DIR, read_only=False),
                COLLECTOR_IMAGE,
            ],
        )
        # Adapted from https://github.com/SREGym/SREGym/blob/41ddeeaca5806912e3a8043b5487104e09b74d4d/sregym/service/docker_egress.py#L332-L358 (MIT), SREGym  # noqa: E501
        deadline = time.monotonic() + COLLECTOR_WAIT_SECONDS
        while time.monotonic() < deadline:
            logs = _checked("logs", ["logs", self._collector_name])
            if _COLLECTOR_READY_LINE in logs.stdout + logs.stderr:
                return
            time.sleep(_POLL_INTERVAL_SECONDS)
        raise SandboxError(
            f"docker logs: {self._collector_name} not ready within {COLLECTOR_WAIT_SECONDS}s"
        )

    def _start_proxy(self) -> None:
        """Create, attach, and start the proxy container, then wait for its CA."""
        addon = self._assets_dir / "docker" / "proxy" / "addon.py"
        _checked(
            "create",
            [
                "create",
                "--name",
                self._proxy_name,
                "--label",
                self._label,
                "--network",
                self._network_name,
                "--network-alias",
                "proxy",
                "--mount",
                _mount_argument(addon, _ADDON_PATH, read_only=True),
                "--mount",
                _mount_argument(self._paths.ca_dir, _PROXY_CA_DIR, read_only=False),
                "--mount",
                _mount_argument(self._paths.telemetry_dir, _TELEMETRY_DIR, read_only=False),
                PROXY_IMAGE,
                "mitmdump",
                "--listen-port",
                "8080",
                "-s",
                _ADDON_PATH,
            ],
        )
        _checked("network connect", ["network", "connect", "bridge", self._proxy_name])
        _checked("start", ["start", self._proxy_name])
        ca_file = self._paths.ca_dir / "mitmproxy-ca-cert.pem"
        # Adapted from https://github.com/SREGym/SREGym/blob/41ddeeaca5806912e3a8043b5487104e09b74d4d/sregym/service/docker_egress.py#L332-L358 (MIT), SREGym  # noqa: E501
        deadline = time.monotonic() + CA_WAIT_SECONDS
        while time.monotonic() < deadline:
            try:
                if ca_file.stat().st_size > 0:
                    return
            except FileNotFoundError:
                pass
            time.sleep(_POLL_INTERVAL_SECONDS)
        raise SandboxError(f"docker start: {ca_file.name} did not appear within {CA_WAIT_SECONDS}s")

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Stop the proxy, then the collector, then remove everything.

        The collector stops last so the telemetry file is flushed. Removes every
        container and network labelled ``bench.run=<suite_id>/<run_id>``. Returns ``None``,
        so an exception raised inside the ``with`` block propagates.

        Never raises; never removes ``run_dir``.
        """
        self._cleanup()

    def _cleanup(self) -> None:
        """Stop the proxy then the collector and remove every labelled resource."""
        _best_effort(["stop", self._proxy_name])
        _best_effort(["stop", self._collector_name])
        containers = _best_effort(["ps", "-aq", "--filter", f"label={self._label}"])
        if containers is not None and containers.returncode == 0:
            for container in containers.stdout.split():
                _best_effort(["rm", "-f", container])
        networks = _best_effort(["network", "ls", "-q", "--filter", f"label={self._label}"])
        if networks is not None and networks.returncode == 0:
            for network in networks.stdout.split():
                _best_effort(["network", "rm", network])

    def context(self) -> HarnessContext:
        """Return the in-container facts an Adapter needs.

        Built from this module's constants; needs no running sandbox.
        """
        return HarnessContext(
            workdir=WORKDIR,
            home=HOME,
            proxy_url=PROXY_URL,
            otlp_endpoint=OTLP_ENDPOINT,
            ca_cert_path=CA_CERT_PATH,
            no_proxy=NO_PROXY,
        )

    def seed_worktree(self, fixture_dir: Path) -> None:
        """Copy ``fixture_dir`` into the empty worktree, preserving modes and symlinks.

        Symlinks are copied as links (target text unchanged, dangling ones too).
        Needs only that ``worktree`` exists; uses no Docker. Never modifies
        ``fixture_dir``. An ``OSError`` while copying (``shutil.Error`` included)
        raises ``SandboxError`` ``copy <fixture_dir>: <error>``, where
        ``<error>`` is ``str()`` of the ``OSError``.
        """
        try:
            shutil.copytree(fixture_dir, self._paths.worktree, symlinks=True, dirs_exist_ok=True)
        except OSError as exc:
            raise SandboxError(f"copy {fixture_dir}: {exc}") from exc

    def run_harness(
        self,
        invocation: HarnessInvocation,
        cap_seconds: int,
        environ: Mapping[str, str],
    ) -> ExecResult:
        """Run the Harness container to completion or until ``cap_seconds`` elapse.

        The container ``bench-<suite_id>-<run_id>-harness`` runs ``HARNESS_IMAGE`` as the
        host uid and gid with ``HOME`` set to ``HOME``, the
        worktree at ``WORKDIR`` (read-write, also the working directory), the
        Run's ``home`` at ``HOME``, the CA certificate at ``CA_CERT_PATH``
        (read-only), and every ``invocation.mounts`` entry. Before starting it
        creates, under ``home``, every parent directory of a mount target that
        lies inside ``HOME``. ``invocation.env`` passes by value;
        ``invocation.secret_names`` pass by name from ``environ`` (a name absent
        from ``environ`` is unset in the container). ``environ`` is also the
        ``docker`` child process environment. On the cap the
        container is killed and ``timed_out`` is true; ``exit_code`` is then 137
        and ``stdout``/``stderr`` hold what the container wrote before the kill.
        ``seconds`` is the elapsed wall time. The container is removed before
        this returns.
        """
        self._prepare_mount_parents(invocation.mounts)
        # Adapted from https://github.com/Ataraxy-Labs/sem/blob/099315b0edbf26d9214cf15f1d2fb88946d8a1d1/witness/sandbox.py#L51-L71 (Apache-2.0), Ataraxy-Labs  # noqa: E501
        args = [
            "--name",
            self._harness_name,
            "--label",
            self._label,
            "--network",
            self._network_name,
            "--user",
            _user_argument(),
            "--workdir",
            WORKDIR,
            "-e",
            f"HOME={HOME}",
            "--mount",
            _mount_argument(self._paths.worktree, WORKDIR, read_only=False),
            "--mount",
            _mount_argument(self._paths.home, HOME, read_only=False),
            "--mount",
            _mount_argument(
                self._paths.ca_dir / "mitmproxy-ca-cert.pem", CA_CERT_PATH, read_only=True
            ),
        ]
        for mount in invocation.mounts:
            mount_argument = _mount_argument(mount.source, mount.target, read_only=mount.read_only)
            args.extend(["--mount", mount_argument])
        for key, value in invocation.env.items():
            args.extend(["-e", f"{key}={value}"])
        for name in invocation.secret_names:
            args.extend(["-e", name])
        args.extend([HARNESS_IMAGE, *invocation.argv])
        return self._run_container(self._harness_name, args, cap_seconds, environ)

    def _prepare_mount_parents(self, mounts: Sequence[Mount]) -> None:
        """Create the host directories for mount targets that lie inside ``HOME``."""
        container_home = Path(HOME)
        for mount in mounts:
            target = Path(mount.target)
            if not target.is_relative_to(container_home):
                continue
            parent = target.parent
            if parent == container_home:
                continue
            host_parent = self._paths.home / parent.relative_to(container_home)
            _create_directory(host_parent)

    def _run_container(
        self,
        name: str,
        args: Sequence[str],
        cap_seconds: int,
        environ: Mapping[str, str] | None,
    ) -> ExecResult:
        """Create, start, and await one container, killing it at ``cap_seconds``."""
        started = time.monotonic()
        _checked("create", ["create", *args], environ=environ)
        try:
            _checked("start", ["start", name], environ=environ)
            timed_out, exit_code = self._await_exit(name, cap_seconds, environ)
            logs = _checked("logs", ["logs", name], environ=environ)
        finally:
            _best_effort(["rm", "-f", name], environ=environ)
        return ExecResult(
            exit_code=exit_code,
            stdout=logs.stdout,
            stderr=logs.stderr,
            timed_out=timed_out,
            seconds=time.monotonic() - started,
        )

    def _await_exit(
        self,
        name: str,
        cap_seconds: int,
        environ: Mapping[str, str] | None,
    ) -> tuple[bool, int]:
        """Wait for the container to exit, killing it at ``cap_seconds``."""
        try:
            result = _docker(["wait", name], timeout=cap_seconds, environ=environ)
        except subprocess.TimeoutExpired:
            _best_effort(["kill", name], environ=environ)
            _best_effort(["wait", name], environ=environ)
            return True, 137
        except OSError as exc:
            raise SandboxError(f"docker wait: {exc}") from exc
        if result.returncode != 0:
            raise SandboxError(f"docker wait: {_docker_error_line(result)}")
        try:
            return False, int(result.stdout.strip())
        except ValueError as exc:
            raise SandboxError(
                f"docker wait: unexpected exit status {result.stdout.strip()!r}"
            ) from exc

    def run_check(self, probe: ProbeSpec) -> ExecResult:
        """Run the Probe's Check in a fresh container with no network.

        The container ``bench-<suite_id>-<run_id>-check`` runs ``HARNESS_IMAGE`` with
        ``--network none``, as the host uid and gid, with ``HOME`` set to ``HOME``.
        The worktree is mounted read-only at ``WORKDIR`` and ``probe.check_dir``
        read-only at ``/check`` (the working directory); the command is
        ``bash -c <probe.check_command>``; cap ``CHECK_CAP_SECONDS``, read at
        call time. On the cap the result is as for ``run_harness``. The container
        is removed before this returns.
        """
        cap_seconds = CHECK_CAP_SECONDS
        # Adapted from https://github.com/Ataraxy-Labs/sem/blob/099315b0edbf26d9214cf15f1d2fb88946d8a1d1/witness/sandbox.py#L51-L71 (Apache-2.0), Ataraxy-Labs  # noqa: E501
        args = [
            "--name",
            self._check_name,
            "--label",
            self._label,
            "--network",
            "none",
            "--user",
            _user_argument(),
            "--workdir",
            _CHECK_DIR,
            "-e",
            f"HOME={HOME}",
            "--mount",
            _mount_argument(self._paths.worktree, WORKDIR, read_only=True),
            "--mount",
            _mount_argument(probe.check_dir, _CHECK_DIR, read_only=True),
            HARNESS_IMAGE,
            "bash",
            "-c",
            probe.check_command,
        ]
        return self._run_container(self._check_name, args, cap_seconds, None)
