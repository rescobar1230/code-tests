# Test table: telemetry (`TEL-*`)

Seam: `bench.telemetry.headline` (`interfaces/bench/telemetry.py`). Story 62. Tests live in `tests/test_telemetry.py`.

`F` is `tests/fixtures/telemetry/`. Rows that say "file containing" write that exact content (UTF-8 unless stated) to `tmp_path / "t.jsonl"` and pass that path. `RUN_OK` is the content of `F/run-ok.jsonl`. `\n` in an input means one newline character.

jq commands below were run from `docs/blueprint/s1/fixtures/tests/fixtures/telemetry/` against the authored fixtures:

- **tokens**: `jq -n '[inputs | .resourceSpans[]?.scopeSpans[]?.spans[]? | (.attributes|map({key, value:(.value|to_entries[0].value)})|from_entries) as $a | select($a["gen_ai.operation.name"]=="chat") | (($a["gen_ai.usage.input_tokens"]//0|tonumber)+($a["gen_ai.usage.output_tokens"]//0|tonumber))] | add // 0' <file>`
- **egress**: `jq -n '[inputs | .resourceLogs[]?.scopeLogs[]?.logRecords[]? | select(any(.attributes[]?; .key=="log.file.name" and .value.stringValue=="egress.jsonl"))] | length' <file>`

Results: `run-ok.jsonl` tokens 37579 (chat spans 18672+77 and 18782+48), egress 2; `spans-only.jsonl` tokens 37579, egress 0. `empty.jsonl` is 0 bytes. `corrupt-line.jsonl` is `{"resourceSpans":[]}` then `not json`.

| Id | Function | Input (literal) | Expected (literal) | Source |
|---|---|---|---|---|
| TEL-01 | `headline` | `headline(F / "run-ok.jsonl", 12.5)` | `Headline(wall_seconds=12.5, tokens_total=37579, egress_requests=2)` | fixture `run-ok.jsonl`, tokens and egress jq above |
| TEL-02 | `headline` | `headline(F / "spans-only.jsonl", 3.0)` | `Headline(wall_seconds=3.0, tokens_total=37579, egress_requests=0)` | fixture `spans-only.jsonl`, tokens and egress jq above |
| TEL-03 | `headline` | `headline(F / "empty.jsonl", 0.0)` | `Headline(wall_seconds=0.0, tokens_total=0, egress_requests=0)` | fixture `empty.jsonl` (`wc -c` = 0); docstring "A missing or empty file yields zero counts" |
| TEL-04 | `headline` | `headline(F / "corrupt-line.jsonl", 1.0)` | `Headline(wall_seconds=1.0, tokens_total=0, egress_requests=0)`; no exception | fixture `corrupt-line.jsonl` (`cat`: line 1 has empty `resourceSpans`, line 2 `not json`); docstring "not valid JSON ... is skipped" |
| TEL-05 | `headline` | `headline(tmp_path / "absent.jsonl", 7.25)` (file never created) | `Headline(wall_seconds=7.25, tokens_total=0, egress_requests=0)`; no exception | docstring "A missing or empty file yields zero counts" |
| TEL-06 | `headline` | file containing `RUN_OK + "not json\n"` | `tokens_total == 37579`, `egress_requests == 2` | `run-ok.jsonl` jq above; docstring "a line that is ... not valid JSON ... is skipped" |
| TEL-07 | `headline` | file containing `"not json\n" + RUN_OK` | `tokens_total == 37579`, `egress_requests == 2` | as TEL-06 (bad line first, later lines still read) |
| TEL-08 | `headline` | file containing `"\n\n" + RUN_OK + "\n"` | `tokens_total == 37579`, `egress_requests == 2` | `run-ok.jsonl` jq above; docstring "A line that is blank ... is skipped" |
| TEL-09 | `headline` | file containing `"[1, 2]\n\"text\"\n42\nnull\n" + RUN_OK` | `tokens_total == 37579`, `egress_requests == 2`; no exception | docstring "not a JSON object is skipped. Never raises for file content" |
| TEL-10 | `headline` | file written as bytes `b"\xff\xfe\n" + RUN_OK.encode()` | `tokens_total == 37579`, `egress_requests == 2`; no exception | docstring "not valid UTF-8 ... is skipped" |
| TEL-11 | `headline` | file containing one line `{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"chat m","attributes":[{"key":"gen_ai.operation.name","value":{"stringValue":"chat"}},{"key":"gen_ai.usage.input_tokens","value":{"intValue":100}},{"key":"gen_ai.usage.output_tokens","value":{"intValue":"5"}}]}]}]}]}` | `tokens_total == 105`, `egress_requests == 0` | docstring "an `intValue` is accepted as a JSON string ... or a JSON number" |
| TEL-12 | `headline` | file containing one line `{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"execute_tool write","attributes":[{"key":"gen_ai.operation.name","value":{"stringValue":"execute_tool"}},{"key":"gen_ai.usage.input_tokens","value":{"intValue":"900"}},{"key":"gen_ai.usage.output_tokens","value":{"intValue":"9"}}]}]}]}]}` | `tokens_total == 0` | docstring "over every span whose `gen_ai.operation.name` is `chat`" |
| TEL-13 | `headline` | file containing one line `{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"chat m","attributes":[{"key":"gen_ai.operation.name","value":{"stringValue":"chat"}},{"key":"gen_ai.usage.input_tokens","value":{"intValue":"40"}}]}]}]}]}` | `tokens_total == 40` | docstring "A token attribute that is absent ... counts as 0" |
| TEL-14 | `headline` | file containing one line `{"resourceSpans":[{"scopeSpans":[{"spans":[{"name":"chat m","attributes":[{"key":"gen_ai.operation.name","value":{"stringValue":"chat"}},{"key":"gen_ai.usage.input_tokens","value":{"stringValue":"lots"}},{"key":"gen_ai.usage.output_tokens","value":{"intValue":"3"}}]}]}]}]}` | `tokens_total == 3`; no exception | docstring "A token attribute that is ... not an integer counts as 0" |
| TEL-15 | `headline` | file containing one line `{"resourceLogs":[{"scopeLogs":[{"logRecords":[{"attributes":[{"key":"log.file.name","value":{"stringValue":"egress.jsonl"}}]},{"attributes":[{"key":"log.file.name","value":{"stringValue":"other.jsonl"}}]},{"attributes":[]},{"body":{"stringValue":"no attributes"}}]}]}]}` | `egress_requests == 1`, `tokens_total == 0` | docstring "`egress_requests` counts log records whose `log.file.name` attribute equals `EGRESS_LOG_FILE`" (`"egress.jsonl"`) |
| TEL-16 | `headline` | file containing one line `{"resourceMetrics":[{"scopeMetrics":[]}],"resourceLogs":[{"scopeLogs":[{"logRecords":[{"attributes":[{"key":"log.file.name","value":{"stringValue":"egress.jsonl"}}]}]}]}]}` | `egress_requests == 1`, `tokens_total == 0` | docstring "a line may hold any mix of `resourceSpans`, `resourceLogs`, and `resourceMetrics` (metrics are ignored)" |
| TEL-17 | `headline` | file containing `RUN_OK + RUN_OK` | `tokens_total == 75158`, `egress_requests == 4` | `run-ok.jsonl` jq above, doubled; docstring "Lines are counted across the whole file" |
| TEL-18 | `headline` | `headline(tmp_path, 1.0)` (a directory, not a file) | raises `TelemetryError` with `str(err) == f"{tmp_path}: cannot read: Is a directory"` | `headline` docstring (any `OSError` other than `FileNotFoundError`); answer to #31 |
