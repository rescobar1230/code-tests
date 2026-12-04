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

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType

from bench.model import ExecResult, HarnessContext, HarnessInvocation, ProbeSpec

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
        raise NotImplementedError


def ensure_harness_image(assets_dir: Path) -> None:
    """Build ``HARNESS_IMAGE`` from ``<assets_dir>/docker/harness`` when it is absent.

    Present means ``docker image inspect HARNESS_IMAGE`` succeeds; then nothing
    is built and ``assets_dir`` is not read, so a second call is a no-op.
    ``HARNESS_IMAGE`` is read at call time.

    Raises ``SandboxError`` with Docker's stderr when the build fails or the
    Docker daemon is unreachable.
    """
    raise NotImplementedError


class Sandbox:
    """Context manager owning one Run's containers and network."""

    def __init__(self, suite_id: str, run_id: str, paths: RunPaths, assets_dir: Path) -> None:
        """Bind to one Run of one Suite; nothing starts until ``__enter__``."""
        raise NotImplementedError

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
        raise NotImplementedError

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
        raise NotImplementedError

    def context(self) -> HarnessContext:
        """Return the in-container facts an Adapter needs.

        Built from this module's constants; needs no running sandbox.
        """
        raise NotImplementedError

    def seed_worktree(self, fixture_dir: Path) -> None:
        """Copy ``fixture_dir`` into the empty worktree, preserving modes and symlinks.

        Symlinks are copied as links (target text unchanged, dangling ones too).
        Needs only that ``worktree`` exists; uses no Docker. Never modifies
        ``fixture_dir``. An ``OSError`` while copying (``shutil.Error`` included)
        raises ``SandboxError`` ``copy <fixture_dir>: <error>``, where
        ``<error>`` is ``str()`` of the ``OSError``.
        """
        raise NotImplementedError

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
        raise NotImplementedError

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
        raise NotImplementedError
