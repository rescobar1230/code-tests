# Test table: report (`REP-01`..`REP-20`)

Module: `bench.report`. Tests: `tests/test_report.py`. Story 66. No row needs Docker.

## Literals

Every row uses these values by name. `<tmp>` is pytest's `tmp_path`.

`REC_A`:

```python
RunRecord(
    suite_id="20261201T180000Z", run_id="edit-ok-r1", subject_id="edit-ok",
    kind=SubjectKind.PROBE, harness="fake", verdict=Verdict.PASS, flags=(), fault=None,
    started_at="2026-12-01T18:00:01Z", ended_at="2026-12-01T18:00:43Z",
    harness_exit_code=0, harness_error=None, check_exit_code=0,
    headline=Headline(wall_seconds=41.96, tokens_total=1234, egress_requests=1),
)
```

`REC_B`:

```python
RunRecord(
    suite_id="20261201T180000Z", run_id="slow-r1", subject_id="slow",
    kind=SubjectKind.PROBE, harness="fake", verdict=Verdict.FAIL, flags=(Flag.TIMEOUT,),
    fault=None, started_at="2026-12-01T18:00:44Z", ended_at="2026-12-01T18:00:48Z",
    harness_exit_code=None, harness_error="délai dépassé", check_exit_code=1,
    headline=Headline(wall_seconds=3.04, tokens_total=0, egress_requests=0),
)
```

`REC_C`: `dataclasses.replace(REC_A, run_id="odd-r1", harness="a|b", fault="kill|resume", headline=Headline(wall_seconds=599.99, tokens_total=7, egress_requests=0))`.

`JSON_A` (exact file text, UTF-8, ends with one newline):

```json
{
  "suite_id": "20261201T180000Z",
  "run_id": "edit-ok-r1",
  "subject_id": "edit-ok",
  "kind": "probe",
  "harness": "fake",
  "verdict": "pass",
  "flags": [],
  "fault": null,
  "started_at": "2026-12-01T18:00:01Z",
  "ended_at": "2026-12-01T18:00:43Z",
  "harness_exit_code": 0,
  "harness_error": null,
  "check_exit_code": 0,
  "headline": {
    "wall_seconds": 41.96,
    "tokens_total": 1234,
    "egress_requests": 1
  }
}
```

`JSON_B` (exact file text, UTF-8, ends with one newline; `é` is the two bytes `c3 a9`, never `\u00e9`):

```json
{
  "suite_id": "20261201T180000Z",
  "run_id": "slow-r1",
  "subject_id": "slow",
  "kind": "probe",
  "harness": "fake",
  "verdict": "fail",
  "flags": [
    "timeout"
  ],
  "fault": null,
  "started_at": "2026-12-01T18:00:44Z",
  "ended_at": "2026-12-01T18:00:48Z",
  "harness_exit_code": null,
  "harness_error": "délai dépassé",
  "check_exit_code": 1,
  "headline": {
    "wall_seconds": 3.04,
    "tokens_total": 0,
    "egress_requests": 0
  }
}
```

`REPORT_AB` (exact string; every line ends with `\n`, including the last):

```markdown
# Suite 20261201T180000Z

| Run | Subject | Kind | Harness | Verdict | Flags | Fault | Wall s | Tokens | Egress |
|---|---|---|---|---|---|---|---|---|---|
| edit-ok-r1 | edit-ok | probe | fake | pass | - | - | 42.0 | 1234 | 1 |
| slow-r1 | slow | probe | fake | fail | timeout | - | 3.0 | 0 | 0 |
```

`REPORT_EMPTY` (exact string; four lines, the second blank, each ending with `\n`):

```markdown
# Suite 20261201T180000Z

| Run | Subject | Kind | Harness | Verdict | Flags | Fault | Wall s | Tokens | Egress |
|---|---|---|---|---|---|---|---|---|---|
```

`ROW_C` (exact line, followed by `\n`):

```markdown
| odd-r1 | edit-ok | probe | a\|b | pass | - | kill\|resume | 600.0 | 7 | 0 |
```

`BAD_*` file contents for `read_record`, each written to `<tmp>/run.json`:

- `BAD_BYTES`: the bytes `b"\xff\xfe{}\n"`.
- `BAD_SYNTAX`: the text `{"suite_id": ` (truncated JSON).
- `BAD_ARRAY`: the text `[]\n`.
- `BAD_MISSING`: `JSON_A` with the line `  "verdict": "pass",` removed.
- `BAD_EXTRA`: `JSON_A` with `"extra": 1, ` inserted after the opening `{`.
- `BAD_ENUM`: `JSON_A` with `"verdict": "pass"` replaced by `"verdict": "maybe"`.
- `BAD_BOOL`: `JSON_A` with `"harness_exit_code": 0` replaced by `"harness_exit_code": true`.
- `BAD_HEADLINE`: `JSON_A` with `"tokens_total": 1234` replaced by `"tokens_total": "1234"`.

## Rows

| Id | Function | Input (literal) | Expected (literal) | Source |
|---|---|---|---|---|
| REP-01 | `write_record` | `write_record(REC_A, <tmp>/edit-ok-r1)` | Returns `<tmp>/edit-ok-r1/run.json`. File bytes equal `JSON_A` encoded UTF-8. | `interfaces/bench/report.py` `write_record` docstring (field order, enum values, two-space indent, trailing newline); `RUN_RECORD_FILE`; story 66 |
| REP-02 | `write_record` | `write_record(REC_B, <tmp>/slow-r1)` | File bytes equal `JSON_B` encoded UTF-8; bytes contain `d\xc3\xa9lai` and not `\\u00e9`. | `write_record` docstring (tuples as arrays, one element per line, non-ASCII as itself, `None` as `null`) |
| REP-03 | `write_record` | `write_record(REC_A, <tmp>/a/b/edit-ok-r1)` where `<tmp>/a` does not exist | Returns `<tmp>/a/b/edit-ok-r1/run.json`; file bytes equal `JSON_A`. | `write_record` docstring (creates `run_dir` and parents) |
| REP-04 | `write_record` | `<tmp>/r/run.json` pre-filled with `old\n`; `write_record(REC_A, <tmp>/r)` | File bytes equal `JSON_A`. | `write_record` docstring (replaces an existing `run.json`) |
| REP-05 | `read_record` | `read_record(write_record(REC_A, <tmp>/r))` | `== REC_A`; `type(result.headline.wall_seconds) is float`; `result.kind is SubjectKind.PROBE`; `result.flags == ()` (a tuple). | `read_record` docstring (lossless round trip) |
| REP-06 | `read_record` | `read_record(write_record(REC_B, <tmp>/r))` | `== REC_B`; `result.flags == (Flag.TIMEOUT,)`; `result.harness_error == "délai dépassé"`. | `read_record` docstring (lossless round trip) |
| REP-07 | `read_record` | `<tmp>/run.json` holds `JSON_A` with `"wall_seconds": 41.96` replaced by `"wall_seconds": 42` | `result.headline.wall_seconds == 42.0` and `type(...) is float`. | `read_record` docstring (integer `wall_seconds` accepted as `float`) |
| REP-08 | `read_record` | `read_record(<tmp>/missing/run.json)` (no such file) | Raises `BenchError` (or a subclass); `str(exc)` contains `str(<tmp>/missing/run.json)`. | `read_record` docstring (missing file) |
| REP-09 | `read_record` | `<tmp>/run.json` holds `BAD_BYTES` | Raises `BenchError`; `str(exc)` contains `str(<tmp>/run.json)`; never `UnicodeDecodeError`. | `read_record` docstring (not UTF-8) |
| REP-10 | `read_record` | `<tmp>/run.json` holds `BAD_SYNTAX` | Raises `BenchError`; `str(exc)` contains `str(<tmp>/run.json)`; never `json.JSONDecodeError`. | `read_record` docstring (not JSON) |
| REP-11 | `read_record` | `<tmp>/run.json` holds `BAD_ARRAY` | Raises `BenchError`; message contains `str(<tmp>/run.json)`. | `read_record` docstring (not an object) |
| REP-12 | `read_record` | `<tmp>/run.json` holds `BAD_MISSING`; separately `BAD_EXTRA` | Each raises `BenchError`; message contains `str(<tmp>/run.json)`; never `KeyError` or `TypeError`. | `read_record` docstring (exactly the keys `write_record` writes) |
| REP-13 | `read_record` | `<tmp>/run.json` holds `BAD_ENUM` | Raises `BenchError`; message contains `verdict`; never `ValueError`. | `read_record` docstring (unknown enum value names the field) |
| REP-14 | `read_record` | `<tmp>/run.json` holds `BAD_BOOL` | Raises `BenchError`; message contains `harness_exit_code`. | `read_record` docstring (`bool` never accepted as `int`) |
| REP-15 | `read_record` | `<tmp>/run.json` holds `BAD_HEADLINE` | Raises `BenchError`; message contains `tokens_total`. | `read_record` docstring (`headline` likewise; wrong type names the field) |
| REP-16 | `render_suite` | `render_suite(SuiteResult("20261201T180000Z", (REC_A, REC_B)))` | `== REPORT_AB`. | `render_suite` docstring (layout, `-` for no flags and no fault, `f"{x:.1f}"`); story 66 (verdict, flags, Fault status, headline metrics per Run) |
| REP-17 | `render_suite` | `render_suite(SuiteResult("20261201T180000Z", ()))` | `== REPORT_EMPTY`. | `render_suite` docstring (no rows when empty) |
| REP-18 | `render_suite` | `render_suite(SuiteResult("20261201T180000Z", (REC_C,)))` | Last line of the result, plus `\n`, `== ROW_C`; the result ends with `\n`. | `render_suite` docstring (`|` in a cell escaped, fault text shown, one decimal: `599.99` → `600.0`) |
| REP-19 | `write_suite_report` | `write_suite_report(SuiteResult("20261201T180000Z", (REC_A, REC_B)), <tmp>/runs/20261201T180000Z)` where `<tmp>/runs` does not exist | Returns `<tmp>/runs/20261201T180000Z/report.md`; file bytes equal `REPORT_AB` encoded UTF-8. | `write_suite_report` docstring; `SUITE_REPORT_FILE` |
| REP-20 | `write_suite_report` | `(<tmp>/f).write_text("x\n")`; `write_suite_report(SuiteResult("20261201T180000Z", (REC_A,)), <tmp>/f/s)` | raises `BenchError` with `str(err) == f"{<tmp>}/f/s/report.md: cannot write Suite report: [Errno 20] Not a directory: '{<tmp>}/f/s'"` | `write_suite_report` docstring (`<path>: cannot write Suite report: <error>`); answer to #33 |
