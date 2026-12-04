# Test table: sheets (`SHT-01`..`SHT-03`)

Seam: files the Sheets fix verbatim, and the import table in `structure.md`. No `bench` module; the tests read Sheets and files only. SHT-01 lives in `tests/test_sheets.py`; SHT-02 and SHT-03 live in `tests/test_import_dag.py`. No row needs Docker. Stories 36, 37, 62, 70.

## Literals

- `ROOT` is `bench.config.repo_root()`; `S` is `ROOT / "docs" / "blueprint" / "s1" / "tests"`.
- `BLOCK(sheet, path)`: the lines of `S / sheet` read as UTF-8 and split on `\n`; find the line equal to ``### `<path>` ``; the opening fence is the first later line starting with three backticks; the block is every line after it up to, not including, the next line equal to three backticks. Value: those lines joined with `\n`, plus one trailing `\n`, encoded UTF-8.
- `FILES` = the seven pairs `("sandbox.md", "docker/proxy/addon.py")`, `("sandbox.md", "docker/collector/config.yaml")`, `("sandbox.md", "docker/harness/Dockerfile")`, `("omp.md", "docker/harness/omp-config.yml")`, `("catalog.md", "catalog/probes/smoke-edit/probe.toml")`, `("catalog.md", "catalog/probes/smoke-edit/fixture/greeting.txt")`, `("catalog.md", "catalog/probes/smoke-edit/check/check.sh")`.

`omp.md` has no `### ` heading for its file; for that pair the heading line is `## omp-config.yml`.

- `TABLE`: the `Module | Imports` table under `## Module boundaries` in `ROOT / "docs" / "blueprint" / "s1" / "structure.md"`; each row gives a module and its edges (every backticked `bench…` name in the Imports cell; `none` means no edge).
- `CODE`: for each `src/bench/**/*.py` (module name from its path; `__init__.py` names the package), parse with `ast` and walk every `Import` and `ImportFrom` node anywhere in the file, `if TYPE_CHECKING:` blocks included. Relative imports resolve against the module's package. `from P import x` is an edge to `P.x` when `P.x` is a module under `src/bench`, else to `P`. Keep edges whose target is `bench` or starts with `bench.`.

## Rows

| Id | Function | Input (literal) | Expected (literal) | Source |
|---|---|---|---|---|
| SHT-01 | none (files) | for each `(sheet, path)` in `FILES`: `BLOCK(sheet, path)` and `(ROOT / path).read_bytes()` | equal for all seven pairs; on a mismatch the assertion message names `path` | `structure.md` (Units 03, 04, 05, 06 write these files verbatim from their Sheets); answer to #33 |
| SHT-02 | none (files) | `CODE` and `TABLE` | same module set and same edge set; on a mismatch the assertion message names each extra or missing edge as `a -> b` | `structure.md` Module boundaries; #37 |
| SHT-03 | none (files) | the `CODE` edges | the graph has no cycle (`graphlib.TopologicalSorter.static_order` does not raise); on a cycle the assertion message names the cycle | `structure.md` Module boundaries; #37 |
