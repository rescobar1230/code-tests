"""Suite planning and serial execution."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from bench import executor
from bench.model import Adapter, ProbeSpec, RunSpec, SuiteResult


def new_suite_id(now: datetime) -> str:
    """Return ``now`` in UTC formatted ``%Y%m%dT%H%M%SZ``.

    An aware ``now`` in any offset is converted to UTC first; microseconds are
    dropped. A naive ``now`` raises ``ValueError``.
    """
    if now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def plan_suite(suite_id: str, probes: Sequence[ProbeSpec], runs_dir: Path) -> tuple[RunSpec, ...]:
    """Return one RunSpec per Probe in the given order.

    ``run_id`` is ``<probe id>-r1``; ``run_dir`` is ``<runs_dir>/<suite_id>/<run_id>``.
    Each RunSpec carries ``suite_id`` and the given ProbeSpec unchanged. Creates
    no file or directory.
    """
    specs: list[RunSpec] = []
    for probe in probes:
        run_id = f"{probe.id}-r1"
        specs.append(RunSpec(suite_id, run_id, probe, runs_dir / suite_id / run_id))
    return tuple(specs)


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
    records = tuple(executor.execute_run(spec, adapter, environ, assets_dir, now) for spec in specs)
    return SuiteResult(suite_id, records)
