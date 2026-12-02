"""Headline Run Metrics derived from a Run's telemetry file.

The telemetry file is the collector's JSONL output: one OTLP JSON export
object per line (``resourceSpans``, ``resourceLogs``, or ``resourceMetrics``).
"""

from __future__ import annotations

from pathlib import Path

from bench.model import Headline

EGRESS_LOG_FILE = "egress.jsonl"


def headline(telemetry_file: Path, wall_seconds: float) -> Headline:
    """Return headline metrics for one Run.

    ``tokens_total`` sums ``gen_ai.usage.input_tokens`` plus
    ``gen_ai.usage.output_tokens`` over every span whose
    ``gen_ai.operation.name`` is ``chat``. ``egress_requests`` counts log
    records whose ``log.file.name`` attribute equals ``EGRESS_LOG_FILE``.
    A missing or empty file yields zero counts; a line that is not valid JSON
    is skipped. Never raises for file content.
    """
    raise NotImplementedError
