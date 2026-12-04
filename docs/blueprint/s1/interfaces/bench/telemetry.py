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
    ``wall_seconds`` is copied into the result unchanged.

    Attributes are OTLP JSON ``{"key": ..., "value": {"<kind>Value": ...}}``
    entries; an ``intValue`` is accepted as a JSON string (``"18672"``) or a
    JSON number. A token attribute that is absent or not an integer counts
    as 0. Lines are counted across the whole file; a line may hold any mix of
    ``resourceSpans``, ``resourceLogs``, and ``resourceMetrics`` (metrics are
    ignored).

    A missing or empty file yields zero counts. A line that is blank, not
    valid UTF-8, not valid JSON, or not a JSON object is skipped. Never raises
    for file content. Reading the file raising any ``OSError`` other than
    ``FileNotFoundError`` raises ``TelemetryError``
    ``<telemetry_file>: cannot read: <reason>``, where ``<reason>`` is the
    error's ``strerror`` (for example ``Is a directory``).
    """
    raise NotImplementedError
