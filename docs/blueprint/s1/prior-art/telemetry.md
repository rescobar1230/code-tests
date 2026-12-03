# Prior art: telemetry

| Function | Source | Author | Licence | Use | Traced against |
|---|---|---|---|---|---|
| `headline` | Python 3.14 standard library: `pathlib.Path.read_bytes`, `bytes.splitlines`, `bytes.decode("utf-8")`, `json.loads` (catch `UnicodeDecodeError` and `json.JSONDecodeError`, which is a `ValueError`); https://docs.python.org/3.14/library/json.html#json.loads | Python Software Foundation | PSF-2.0 (stdlib call, nothing copied) | pattern-only | TEL-01..TEL-18 |

## `headline`

Stdlib pattern (no copied text):

```python
try:
    raw = telemetry_file.read_bytes()
except FileNotFoundError:
    raw = b""
except OSError as exc:  # TEL-18: "<telemetry_file>: cannot read: <exc.strerror>"
    raise BenchError(f"{telemetry_file}: cannot read: {exc.strerror}") from exc
for line in raw.splitlines():
    try:
        doc = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        continue
    if not isinstance(doc, dict):
        continue
    ...  # walk resourceSpans/scopeSpans/spans and resourceLogs/scopeLogs/logRecords,
         # narrowing every level with isinstance (conventions.md "Types")
```

OTLP JSON shape (`resourceSpans[].scopeSpans[].spans[].attributes[]` and `resourceLogs[].scopeLogs[].logRecords[].attributes[]`, each attribute `{"key", "value": {"stringValue"|"intValue"|...}}`, `intValue` serialised as a JSON string) is read off `tests/fixtures/telemetry/run-ok.jsonl`.

External searches (stdlib already fits; recorded so Builders need not repeat them):

| Source | Query | Hits |
|---|---|---|
| SOFA | `sum token usage from OpenTelemetry OTLP JSON file exporter spans`, tag `python`, `min_trust_score=60` | 0 |
| SOFA | `OTLP JSON spans token usage`, `min_trust_score=1` | 1, unrelated (Databricks max_tokens TIL, `e6ce9381-f135-45e3-b1ee-111ad7803049`) |
| GitHub code | `gh search code 'resourceSpans scopeSpans gen_ai.usage.input_tokens' --language python` | 0 |
| GitHub code | `gh search code 'gen_ai.usage.input_tokens scopeSpans' --language python` | 0 |
