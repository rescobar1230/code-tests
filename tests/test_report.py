"""Rows REP-01 to REP-20: run records and the Suite report."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from bench.errors import ReportError
from bench.model import Flag, Headline, RunRecord, SubjectKind, SuiteResult, Verdict
from bench.report import read_record, render_suite, write_record, write_suite_report

REC_A = RunRecord(
    suite_id="20261201T180000Z",
    run_id="edit-ok-r1",
    subject_id="edit-ok",
    kind=SubjectKind.PROBE,
    harness="fake",
    verdict=Verdict.PASS,
    flags=(),
    fault=None,
    started_at="2026-12-01T18:00:01Z",
    ended_at="2026-12-01T18:00:43Z",
    harness_exit_code=0,
    harness_error=None,
    check_exit_code=0,
    headline=Headline(wall_seconds=41.96, tokens_total=1234, egress_requests=1),
)

REC_B = RunRecord(
    suite_id="20261201T180000Z",
    run_id="slow-r1",
    subject_id="slow",
    kind=SubjectKind.PROBE,
    harness="fake",
    verdict=Verdict.FAIL,
    flags=(Flag.TIMEOUT,),
    fault=None,
    started_at="2026-12-01T18:00:44Z",
    ended_at="2026-12-01T18:00:48Z",
    harness_exit_code=None,
    harness_error="délai dépassé",
    check_exit_code=1,
    headline=Headline(wall_seconds=3.04, tokens_total=0, egress_requests=0),
)

REC_C = dataclasses.replace(
    REC_A,
    run_id="odd-r1",
    harness="a|b",
    fault="kill|resume",
    headline=Headline(wall_seconds=599.99, tokens_total=7, egress_requests=0),
)

JSON_A = (
    "{\n"
    '  "suite_id": "20261201T180000Z",\n'
    '  "run_id": "edit-ok-r1",\n'
    '  "subject_id": "edit-ok",\n'
    '  "kind": "probe",\n'
    '  "harness": "fake",\n'
    '  "verdict": "pass",\n'
    '  "flags": [],\n'
    '  "fault": null,\n'
    '  "started_at": "2026-12-01T18:00:01Z",\n'
    '  "ended_at": "2026-12-01T18:00:43Z",\n'
    '  "harness_exit_code": 0,\n'
    '  "harness_error": null,\n'
    '  "check_exit_code": 0,\n'
    '  "headline": {\n'
    '    "wall_seconds": 41.96,\n'
    '    "tokens_total": 1234,\n'
    '    "egress_requests": 1\n'
    "  }\n"
    "}\n"
)

JSON_B = (
    "{\n"
    '  "suite_id": "20261201T180000Z",\n'
    '  "run_id": "slow-r1",\n'
    '  "subject_id": "slow",\n'
    '  "kind": "probe",\n'
    '  "harness": "fake",\n'
    '  "verdict": "fail",\n'
    '  "flags": [\n'
    '    "timeout"\n'
    "  ],\n"
    '  "fault": null,\n'
    '  "started_at": "2026-12-01T18:00:44Z",\n'
    '  "ended_at": "2026-12-01T18:00:48Z",\n'
    '  "harness_exit_code": null,\n'
    '  "harness_error": "délai dépassé",\n'
    '  "check_exit_code": 1,\n'
    '  "headline": {\n'
    '    "wall_seconds": 3.04,\n'
    '    "tokens_total": 0,\n'
    '    "egress_requests": 0\n'
    "  }\n"
    "}\n"
)

REPORT_AB = (
    "# Suite 20261201T180000Z\n"
    "\n"
    "| Run | Subject | Kind | Harness | Verdict | Flags | Fault | Wall s | Tokens | Egress |\n"
    "|---|---|---|---|---|---|---|---|---|---|\n"
    "| edit-ok-r1 | edit-ok | probe | fake | pass | - | - | 42.0 | 1234 | 1 |\n"
    "| slow-r1 | slow | probe | fake | fail | timeout | - | 3.0 | 0 | 0 |\n"
)

REPORT_EMPTY = (
    "# Suite 20261201T180000Z\n"
    "\n"
    "| Run | Subject | Kind | Harness | Verdict | Flags | Fault | Wall s | Tokens | Egress |\n"
    "|---|---|---|---|---|---|---|---|---|---|\n"
)

ROW_C = "| odd-r1 | edit-ok | probe | a\\|b | pass | - | kill\\|resume | 600.0 | 7 | 0 |\n"

BAD_BYTES = b"\xff\xfe{}\n"
BAD_SYNTAX = '{"suite_id": '
BAD_ARRAY = "[]\n"
BAD_MISSING = JSON_A.replace('  "verdict": "pass",\n', "")
BAD_EXTRA = JSON_A.replace("{", '{"extra": 1, ', 1)
BAD_ENUM = JSON_A.replace('"verdict": "pass"', '"verdict": "maybe"')
BAD_BOOL = JSON_A.replace('"harness_exit_code": 0', '"harness_exit_code": true')
BAD_HEADLINE = JSON_A.replace('"tokens_total": 1234', '"tokens_total": "1234"')


def test_rep_01_write_record_writes_exact_json(tmp_path: Path) -> None:
    path = write_record(REC_A, tmp_path / "edit-ok-r1")
    assert path == tmp_path / "edit-ok-r1" / "run.json"
    assert path.read_bytes() == JSON_A.encode("utf-8")


def test_rep_02_write_record_writes_flags_and_unicode(tmp_path: Path) -> None:
    path = write_record(REC_B, tmp_path / "slow-r1")
    assert path.read_bytes() == JSON_B.encode("utf-8")
    assert b"d\xc3\xa9lai" in path.read_bytes()
    assert b"\\u00e9" not in path.read_bytes()


def test_rep_03_write_record_creates_parent_directories(tmp_path: Path) -> None:
    path = write_record(REC_A, tmp_path / "a" / "b" / "edit-ok-r1")
    assert path == tmp_path / "a" / "b" / "edit-ok-r1" / "run.json"
    assert path.read_bytes() == JSON_A.encode("utf-8")


def test_rep_04_write_record_replaces_existing_file(tmp_path: Path) -> None:
    run_dir = tmp_path / "r"
    run_dir.mkdir()
    (run_dir / "run.json").write_bytes(b"old\n")
    write_record(REC_A, run_dir)
    assert (run_dir / "run.json").read_bytes() == JSON_A.encode("utf-8")


def test_rep_05_read_record_round_trips_a(tmp_path: Path) -> None:
    result = read_record(write_record(REC_A, tmp_path / "r"))
    assert result == REC_A
    assert type(result.headline.wall_seconds) is float
    assert result.kind is SubjectKind.PROBE
    assert result.flags == ()


def test_rep_06_read_record_round_trips_b(tmp_path: Path) -> None:
    result = read_record(write_record(REC_B, tmp_path / "r"))
    assert result == REC_B
    assert result.flags == (Flag.TIMEOUT,)
    assert result.harness_error == "délai dépassé"


def test_rep_07_read_record_accepts_integer_wall_seconds(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    path.write_text(
        JSON_A.replace('"wall_seconds": 41.96', '"wall_seconds": 42'),
        encoding="utf-8",
    )
    result = read_record(path)
    assert result.headline.wall_seconds == 42.0
    assert type(result.headline.wall_seconds) is float


def test_rep_08_read_record_reports_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "run.json"
    with pytest.raises(ReportError) as excinfo:
        read_record(path)
    assert str(path) in str(excinfo.value)


def test_rep_09_read_record_reports_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    path.write_bytes(BAD_BYTES)
    with pytest.raises(ReportError) as excinfo:
        read_record(path)
    assert str(path) in str(excinfo.value)


def test_rep_10_read_record_reports_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    path.write_text(BAD_SYNTAX, encoding="utf-8")
    with pytest.raises(ReportError) as excinfo:
        read_record(path)
    assert str(path) in str(excinfo.value)


def test_rep_11_read_record_reports_non_object(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    path.write_text(BAD_ARRAY, encoding="utf-8")
    with pytest.raises(ReportError) as excinfo:
        read_record(path)
    assert str(path) in str(excinfo.value)


def test_rep_12_read_record_requires_exact_keys(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    for content in (BAD_MISSING, BAD_EXTRA):
        path.write_text(content, encoding="utf-8")
        with pytest.raises(ReportError) as excinfo:
            read_record(path)
        assert str(path) in str(excinfo.value)


def test_rep_13_read_record_rejects_unknown_enum(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    path.write_text(BAD_ENUM, encoding="utf-8")
    with pytest.raises(ReportError) as excinfo:
        read_record(path)
    assert "verdict" in str(excinfo.value)


def test_rep_14_read_record_rejects_bool_for_int(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    path.write_text(BAD_BOOL, encoding="utf-8")
    with pytest.raises(ReportError) as excinfo:
        read_record(path)
    assert "harness_exit_code" in str(excinfo.value)


def test_rep_15_read_record_rejects_wrong_headline_type(tmp_path: Path) -> None:
    path = tmp_path / "run.json"
    path.write_text(BAD_HEADLINE, encoding="utf-8")
    with pytest.raises(ReportError) as excinfo:
        read_record(path)
    assert "tokens_total" in str(excinfo.value)


def test_rep_16_render_suite_renders_records() -> None:
    assert render_suite(SuiteResult("20261201T180000Z", (REC_A, REC_B))) == REPORT_AB


def test_rep_17_render_suite_renders_empty_suite() -> None:
    assert render_suite(SuiteResult("20261201T180000Z", ())) == REPORT_EMPTY


def test_rep_18_render_suite_escapes_pipes_and_rounds_wall() -> None:
    result = render_suite(SuiteResult("20261201T180000Z", (REC_C,)))
    assert result.splitlines()[-1] + "\n" == ROW_C
    assert result.endswith("\n")


def test_rep_19_write_suite_report_creates_parent_directories(tmp_path: Path) -> None:
    path = write_suite_report(
        SuiteResult("20261201T180000Z", (REC_A, REC_B)),
        tmp_path / "runs" / "20261201T180000Z",
    )
    assert path == tmp_path / "runs" / "20261201T180000Z" / "report.md"
    assert path.read_bytes() == REPORT_AB.encode("utf-8")


def test_rep_20_write_suite_report_maps_os_error(tmp_path: Path) -> None:
    (tmp_path / "f").write_text("x\n", encoding="utf-8")
    with pytest.raises(ReportError) as excinfo:
        write_suite_report(SuiteResult("20261201T180000Z", (REC_A,)), tmp_path / "f" / "s")
    assert str(excinfo.value) == (
        f"{tmp_path}/f/s/report.md: cannot write Suite report: "
        f"[Errno 20] Not a directory: '{tmp_path}/f/s'"
    )
