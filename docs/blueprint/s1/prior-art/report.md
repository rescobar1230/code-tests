# Prior art: report

Module `bench.report`. Test table `tests/report.md`. Every row stops at source 1 (standard library); the project pins no runtime dependency.

`write_suite_report` is glue (`render_suite` plus one file write, `OSError` mapped to `BenchError`); its failure path has row REP-20 (Amendment Q#33).

Searches tried before settling on the standard library (draft time 2026-12-01):

- SOFA, session opened with `X-Sofa-Client-Name: omp`, `X-Sofa-Model-Name: claude-opus-5-5`, then closed: `python dataclass to json round trip enum` (`min_trust_score=60`: 0 hits; `min_trust_score=1`: 3 hits, none about decoding a dataclass from JSON; best `92f44903-93b2-4950-a887-40b54c7373a1`, a question about exact-type checks with no trust score, so never usable). `render markdown table python escape pipe` (0 hits at 60, 0 at 1).
- GitHub: `gh search code 'json.loads "isinstance(value, bool)" "must be an integer" dataclass' --language python`: 0 hits. `gh search code 'isinstance json.loads raise "not an object" dataclass from_dict' --language python`: 0 hits.
- Stack Overflow: `json to dataclass with enum` tagged `python`, accepted: 0 hits.

| Function | Source | Author | Licence | Use | Traced against |
|---|---|---|---|---|---|
| `write_record` | `json.dumps(obj, indent=2, ensure_ascii=False)` plus `"\n"`; `dataclasses.asdict(record)` keeps declaration order and recurses into `headline`; `StrEnum` members serialize as their values; tuples as arrays. Docs: https://docs.python.org/3.14/library/json.html#json.dumps, https://docs.python.org/3.14/library/dataclasses.html#dataclasses.asdict | Python Software Foundation | PSF-2.0 (stdlib call) | call | REP-01..REP-04 (traced: `asdict(REC_A)` dumped this way gives exactly `JSON_A`; `REC_B` gives `JSON_B`, `é` unescaped) |
| `read_record` | `Path.read_bytes()` then `bytes.decode("utf-8")` (raises `UnicodeDecodeError`), `json.loads` (raises `json.JSONDecodeError`), `isinstance` narrowing per `conventions.md` Types, `Verdict(value)` / `SubjectKind(value)` / `Flag(value)` (raise `ValueError` on unknown values); each caught and re-raised as `BenchError` naming the path or field. Exact-key check by comparing `set(obj)` with `{f.name for f in dataclasses.fields(RunRecord)}`. `bool` excluded by `type(v) is int` or `isinstance(v, bool)` first. Docs: https://docs.python.org/3.14/library/json.html#json.loads, https://docs.python.org/3.14/library/dataclasses.html#dataclasses.fields | Python Software Foundation | PSF-2.0 (stdlib call) | pattern-only | REP-05..REP-15 |
| `render_suite` | f-strings and `str.join`: `", ".join(f.value for f in flags) or "-"`, `f"{wall_seconds:.1f}"`, `value.replace("\|", "\\\|")` per cell, `"\n".join(lines) + "\n"`. Docs: https://docs.python.org/3.14/library/string.html#format-specification-mini-language | Python Software Foundation | PSF-2.0 (stdlib call) | call | REP-16..REP-18 (traced: `f"{41.96:.1f}" == "42.0"`, `f"{3.04:.1f}" == "3.0"`, `f"{599.99:.1f}" == "600.0"`, checked on Python 3.14.4) |
