"""Rows TEL-01 to TEL-18: headline metrics from collector telemetry."""

from __future__ import annotations

from pathlib import Path

import pytest

from bench.errors import TelemetryError
from bench.model import Headline
from bench.telemetry import headline

F = Path(__file__).parent / "fixtures" / "telemetry"
RUN_OK = (F / "run-ok.jsonl").read_text(encoding="utf-8")


def _write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "t.jsonl"
    path.write_text(content, encoding="utf-8")
    return path


def test_tel_01_headline_reads_recorded_run() -> None:
    assert headline(F / "run-ok.jsonl", 12.5) == Headline(
        wall_seconds=12.5, tokens_total=37579, egress_requests=2
    )


def test_tel_02_headline_reads_spans_only_run() -> None:
    assert headline(F / "spans-only.jsonl", 3.0) == Headline(
        wall_seconds=3.0, tokens_total=37579, egress_requests=0
    )


def test_tel_03_headline_reads_empty_file() -> None:
    assert headline(F / "empty.jsonl", 0.0) == Headline(
        wall_seconds=0.0, tokens_total=0, egress_requests=0
    )


def test_tel_04_headline_skips_corrupt_line() -> None:
    assert headline(F / "corrupt-line.jsonl", 1.0) == Headline(
        wall_seconds=1.0, tokens_total=0, egress_requests=0
    )


def test_tel_05_headline_treats_missing_file_as_zero(tmp_path: Path) -> None:
    assert headline(tmp_path / "absent.jsonl", 7.25) == Headline(
        wall_seconds=7.25, tokens_total=0, egress_requests=0
    )


def test_tel_06_headline_skips_trailing_bad_line(tmp_path: Path) -> None:
    result = headline(_write(tmp_path, RUN_OK + "not json\n"), 0.0)
    assert result.tokens_total == 37579
    assert result.egress_requests == 2


def test_tel_07_headline_skips_leading_bad_line(tmp_path: Path) -> None:
    result = headline(_write(tmp_path, "not json\n" + RUN_OK), 0.0)
    assert result.tokens_total == 37579
    assert result.egress_requests == 2


def test_tel_08_headline_skips_blank_lines(tmp_path: Path) -> None:
    result = headline(_write(tmp_path, "\n\n" + RUN_OK + "\n"), 0.0)
    assert result.tokens_total == 37579
    assert result.egress_requests == 2


def test_tel_09_headline_skips_non_object_json(tmp_path: Path) -> None:
    content = '[1, 2]\n"text"\n42\nnull\n' + RUN_OK
    result = headline(_write(tmp_path, content), 0.0)
    assert result.tokens_total == 37579
    assert result.egress_requests == 2


def test_tel_10_headline_skips_invalid_utf8_line(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    path.write_bytes(b"\xff\xfe\n" + RUN_OK.encode())
    result = headline(path, 0.0)
    assert result.tokens_total == 37579
    assert result.egress_requests == 2


def test_tel_11_headline_accepts_int_values_as_number_and_string(tmp_path: Path) -> None:
    line = (
        '{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"chat m","attributes":['
        '{"key":"gen_ai.operation.name","value":{"stringValue":"chat"}},'
        '{"key":"gen_ai.usage.input_tokens","value":{"intValue":100}},'
        '{"key":"gen_ai.usage.output_tokens","value":{"intValue":"5"}}'
        "]}]}]}]}"
    )
    result = headline(_write(tmp_path, line + "\n"), 0.0)
    assert result.tokens_total == 105
    assert result.egress_requests == 0


def test_tel_12_headline_ignores_non_chat_spans(tmp_path: Path) -> None:
    line = (
        '{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"execute_tool write",'
        '"attributes":['
        '{"key":"gen_ai.operation.name","value":{"stringValue":"execute_tool"}},'
        '{"key":"gen_ai.usage.input_tokens","value":{"intValue":"900"}},'
        '{"key":"gen_ai.usage.output_tokens","value":{"intValue":"9"}}'
        "]}]}]}]}"
    )
    assert headline(_write(tmp_path, line + "\n"), 0.0).tokens_total == 0


def test_tel_13_headline_counts_absent_token_as_zero(tmp_path: Path) -> None:
    line = (
        '{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"chat m","attributes":['
        '{"key":"gen_ai.operation.name","value":{"stringValue":"chat"}},'
        '{"key":"gen_ai.usage.input_tokens","value":{"intValue":"40"}}'
        "]}]}]}]}"
    )
    assert headline(_write(tmp_path, line + "\n"), 0.0).tokens_total == 40


def test_tel_14_headline_counts_non_integer_token_as_zero(tmp_path: Path) -> None:
    line = (
        '{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"chat m","attributes":['
        '{"key":"gen_ai.operation.name","value":{"stringValue":"chat"}},'
        '{"key":"gen_ai.usage.input_tokens","value":{"stringValue":"lots"}},'
        '{"key":"gen_ai.usage.output_tokens","value":{"intValue":"3"}}'
        "]}]}]}]}"
    )
    assert headline(_write(tmp_path, line + "\n"), 0.0).tokens_total == 3


def test_tel_15_headline_counts_only_egress_log_records(tmp_path: Path) -> None:
    line = (
        '{"resourceLogs":[{"scopeLogs":[{"logRecords":['
        '{"attributes":[{"key":"log.file.name","value":{"stringValue":"egress.jsonl"}}]},'
        '{"attributes":[{"key":"log.file.name","value":{"stringValue":"other.jsonl"}}]},'
        '{"attributes":[]},'
        '{"body":{"stringValue":"no attributes"}}'
        "]}]}]}"
    )
    result = headline(_write(tmp_path, line + "\n"), 0.0)
    assert result.egress_requests == 1
    assert result.tokens_total == 0


def test_tel_16_headline_reads_mixed_signal_line(tmp_path: Path) -> None:
    line = (
        '{"resourceMetrics":[{"scopeMetrics":[]}],'
        '"resourceLogs":[{"scopeLogs":[{"logRecords":['
        '{"attributes":[{"key":"log.file.name","value":{"stringValue":"egress.jsonl"}}]}'
        "]}]}]}"
    )
    result = headline(_write(tmp_path, line + "\n"), 0.0)
    assert result.egress_requests == 1
    assert result.tokens_total == 0


def test_tel_17_headline_counts_across_repeated_content(tmp_path: Path) -> None:
    result = headline(_write(tmp_path, RUN_OK + RUN_OK), 0.0)
    assert result.tokens_total == 75158
    assert result.egress_requests == 4


def test_tel_18_headline_reports_unreadable_file(tmp_path: Path) -> None:
    with pytest.raises(TelemetryError) as excinfo:
        headline(tmp_path, 1.0)
    assert str(excinfo.value) == f"{tmp_path}: cannot read: Is a directory"
