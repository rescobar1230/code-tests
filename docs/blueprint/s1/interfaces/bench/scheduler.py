"""Suite planning and serial execution."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path

from bench.model import Adapter, ProbeSpec, RunSpec, SuiteResult


def new_suite_id(now: datetime) -> str:
    """Return ``now`` in UTC formatted ``%Y%m%dT%H%M%SZ``.

    An aware ``now`` in any offset is converted to UTC first; microseconds are
    dropped. A naive ``now`` raises ``ValueError``.
    """
    raise NotImplementedError


def plan_suite(suite_id: str, probes: Sequence[ProbeSpec], runs_dir: Path) -> tuple[RunSpec, ...]:
    """Return one RunSpec per Probe in the given order.

    ``run_id`` is ``<probe id>-r1``; ``run_dir`` is ``<runs_dir>/<suite_id>/<run_id>``.
    Each RunSpec carries ``suite_id`` and the given ProbeSpec unchanged. Creates
    no file or directory.
    """
    raise NotImplementedError


def run_suite(
    suite_id: str,
    specs: Sequence[RunSpec],
    adapter: Adapter,
    environ: Mapping[str, str],
    assets_dir: Path,
    now: Callable[[], datetime],
) -> SuiteResult:
    """Execute every RunSpec in order, one at a time, and return their records.

    Calls ``execute_run`` once per spec through the module attribute
    (``executor.execute_run(...)`` after ``from bench import executor``), so a
    test may replace ``bench.executor.execute_run``. A ``BenchError`` it raises
    propagates unchanged and stops the Suite. Empty ``specs`` yields
    ``SuiteResult(suite_id, ())``.
    """
    raise NotImplementedError
