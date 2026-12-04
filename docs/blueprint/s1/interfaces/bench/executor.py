"""One Run end to end: secrets check, sandbox, Harness, Check, metrics, record."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from bench.model import Adapter, RunRecord, RunSpec

HARNESS_STDOUT_FILE = "harness.stdout"
HARNESS_STDERR_FILE = "harness.stderr"
CHECK_LOG_FILE = "check.log"


def execute_run(
    spec: RunSpec,
    adapter: Adapter,
    environ: Mapping[str, str],
    assets_dir: Path,
    now: Callable[[], datetime],
) -> RunRecord:
    """Execute one Probe Run and write its ``run.json``.

    Raises ``MissingSecretError`` before any container starts when a secret in
    ``adapter.required_secrets`` is missing. Otherwise always returns a
    record, even when the Harness fails or hits its cap.

    A secret is missing when its name is unset or empty in ``environ``; the
    first missing name in ``required_secrets`` order is raised, and nothing is
    created under ``spec.run_dir``. A ``SandboxError`` propagates unchanged and
    no ``run.json`` is written. A ``TelemetryError`` from ``telemetry.headline``
    (the telemetry file cannot be read) propagates unchanged and no
    ``run.json`` is written.

    Order: ``now()`` once for ``started_at``; inside one ``Sandbox`` over
    ``RunPaths.under(spec.run_dir)``: seed the worktree from
    ``spec.probe.fixture_dir``, run the Harness from
    ``adapter.invocation(spec.probe.prompt, sandbox.context())`` with cap
    ``spec.probe.cap_seconds`` and ``environ``, then run the Check (always, also
    after a cap or a non-zero exit); after the sandbox exits, ``now()`` once for
    ``ended_at``. ``now`` is called exactly twice. ``wall_seconds`` is
    ``ended_at`` minus ``started_at`` in seconds. The headline comes from
    ``telemetry.headline`` on the Run's telemetry file, read after the sandbox
    exits.

    Files in ``spec.run_dir`` besides the sandbox layout: ``HARNESS_STDOUT_FILE``
    and ``HARNESS_STDERR_FILE`` hold the Harness container's captured stdout and
    stderr verbatim; ``CHECK_LOG_FILE`` holds the Check's stdout followed by its
    stderr, verbatim (nothing is added: a silent Check yields an empty file);
    ``run.json`` via ``report.write_record``. An ``OSError`` writing a
    captured-output file raises ``ReportError``
    ``<path>: cannot write captured output: <error>``, where ``<error>`` is
    ``str()`` of the ``OSError``, and no ``run.json`` is written.

    Record fields: ``subject_id`` is the Probe id; ``kind`` is ``probe``;
    ``harness`` is ``adapter.name``; ``fault`` is ``None``;
    ``check_exit_code`` is the Check's exit code. ``verdict`` is ``pass`` only
    when the Check exits 0 and the Harness did not hit its cap; otherwise
    ``fail``. ``flags`` is ``(Flag.TIMEOUT,)`` when the Harness hit its cap,
    else empty. Without a cap: ``harness_exit_code`` is the Harness exit code
    and ``harness_error`` is ``adapter.outcome(exit_code, stdout).error``. On
    the cap: ``harness_exit_code`` is ``None``, ``harness_error`` is
    ``"timeout after <cap_seconds> s"``, and ``adapter.outcome`` is not called.
    """
    raise NotImplementedError
