# Test table: sheets (`SHT-01`..`SHT-01`)

Seam: the verbatim files that Sheets fix in fenced blocks. No `bench` module; the test reads Sheets and files only. Tests live in `tests/test_sheets.py`. No row needs Docker. Stories 36, 37, 62, 70.

## Literals

- `ROOT` is `bench.config.repo_root()`; `S` is `ROOT / "docs" / "blueprint" / "s1" / "tests"`.
- `BLOCK(sheet, path)`: the lines of `S / sheet` read as UTF-8 and split on `\n`; find the line equal to ``### `<path>` ``; the opening fence is the first later line starting with three backticks; the block is every line after it up to, not including, the next line equal to three backticks. Value: those lines joined with `\n`, plus one trailing `\n`, encoded UTF-8.
- `FILES` = the seven pairs `("sandbox.md", "docker/proxy/addon.py")`, `("sandbox.md", "docker/collector/config.yaml")`, `("sandbox.md", "docker/harness/Dockerfile")`, `("omp.md", "docker/harness/omp-config.yml")`, `("catalog.md", "catalog/probes/smoke-edit/probe.toml")`, `("catalog.md", "catalog/probes/smoke-edit/fixture/greeting.txt")`, `("catalog.md", "catalog/probes/smoke-edit/check/check.sh")`.

`omp.md` has no `### ` heading for its file; for that pair the heading line is `## omp-config.yml`.

## Rows

| Id | Function | Input (literal) | Expected (literal) | Source |
|---|---|---|---|---|
| SHT-01 | none (files) | for each `(sheet, path)` in `FILES`: `BLOCK(sheet, path)` and `(ROOT / path).read_bytes()` | equal for all seven pairs; on a mismatch the assertion message names `path` | `structure.md` (Units 03, 04, 05, 06 write these files verbatim from their Sheets); answer to #33 |
