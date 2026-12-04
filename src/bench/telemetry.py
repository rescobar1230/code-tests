"""Headline Run Metrics derived from a Run's telemetry file.

The telemetry file is the collector's JSONL output: one OTLP JSON export
object per line (``resourceSpans``, ``resourceLogs``, or ``resourceMetrics``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from bench.errors import TelemetryError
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
    tokens_total = 0
    egress_requests = 0
    try:
        raw = telemetry_file.read_bytes()
    except FileNotFoundError:
        raw = b""
    except OSError as exc:
        raise TelemetryError(f"{telemetry_file}: cannot read: {exc.strerror}") from exc
    for line in raw.splitlines():
        try:
            text = line.decode("utf-8")
        except UnicodeDecodeError:
            continue
        try:
            document: object = json.loads(text)
        except ValueError, RecursionError:
            continue
        if not isinstance(document, dict):
            continue
        tokens_total += _span_tokens(document.get("resourceSpans"))
        egress_requests += _egress_requests(document.get("resourceLogs"))
    return Headline(
        wall_seconds=wall_seconds,
        tokens_total=tokens_total,
        egress_requests=egress_requests,
    )


def _span_tokens(resource_spans: object) -> int:
    """Sum chat token counts over every span under ``resourceSpans``."""
    if not isinstance(resource_spans, list):
        return 0
    total = 0
    for resource_span in resource_spans:
        if not isinstance(resource_span, dict):
            continue
        scope_spans = resource_span.get("scopeSpans")
        if not isinstance(scope_spans, list):
            continue
        for scope_span in scope_spans:
            if not isinstance(scope_span, dict):
                continue
            spans = scope_span.get("spans")
            if not isinstance(spans, list):
                continue
            for span in spans:
                if isinstance(span, dict):
                    total += _chat_token_total(span.get("attributes"))
    return total


def _chat_token_total(attributes: object) -> int:
    """Return one span's chat token total from its attribute list."""
    if not isinstance(attributes, list):
        return 0
    is_chat = False
    tokens = 0
    for attribute in attributes:
        if not isinstance(attribute, dict):
            continue
        key = attribute.get("key")
        if key == "gen_ai.operation.name":
            is_chat = _string_value(attribute.get("value")) == "chat"
        elif key in {"gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens"}:
            tokens += _int_value(attribute.get("value"))
    return tokens if is_chat else 0


def _egress_requests(resource_logs: object) -> int:
    """Count log records whose ``log.file.name`` is ``EGRESS_LOG_FILE``."""
    if not isinstance(resource_logs, list):
        return 0
    count = 0
    for resource_log in resource_logs:
        if not isinstance(resource_log, dict):
            continue
        scope_logs = resource_log.get("scopeLogs")
        if not isinstance(scope_logs, list):
            continue
        for scope_log in scope_logs:
            if not isinstance(scope_log, dict):
                continue
            log_records = scope_log.get("logRecords")
            if not isinstance(log_records, list):
                continue
            for log_record in log_records:
                if isinstance(log_record, dict) and _mentions_egress(log_record.get("attributes")):
                    count += 1
    return count


def _mentions_egress(attributes: object) -> bool:
    """Return whether an attribute list names ``EGRESS_LOG_FILE``."""
    if not isinstance(attributes, list):
        return False
    for attribute in attributes:
        if not isinstance(attribute, dict):
            continue
        if attribute.get("key") != "log.file.name":
            continue
        if _string_value(attribute.get("value")) == EGRESS_LOG_FILE:
            return True
    return False


def _string_value(value: object) -> str | None:
    """Return an OTLP attribute value's ``stringValue``, or ``None``."""
    if isinstance(value, dict):
        raw = value.get("stringValue")
        if isinstance(raw, str):
            return raw
    return None


def _int_value(value: object) -> int:
    """Return an OTLP attribute value's ``intValue`` as an int, or 0."""
    if not isinstance(value, dict):
        return 0
    raw = value.get("intValue")
    if isinstance(raw, bool):
        return 0
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str):
        if re.fullmatch(r"-?[0-9]+", raw) is None:
            return 0
        try:
            return int(raw)
        except ValueError:
            return 0
    return 0
