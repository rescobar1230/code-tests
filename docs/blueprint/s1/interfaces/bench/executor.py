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
    """
    raise NotImplementedError
