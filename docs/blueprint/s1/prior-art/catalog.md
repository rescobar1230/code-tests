# Prior art: catalog

Source order per PROTOCOL §17. Both rows stop at source 1 (standard library): `tomllib` and `pathlib` reproduce every expected value in the cited rows, so no external search was needed. The SOFA hits for this seam are recorded under `## Queries`; none was used.

| Function | Source | Author | Licence | Use | Traced against | Snippet |
|---|---|---|---|---|---|---|
| `load_probe` | Python 3.14 stdlib: [`tomllib.loads`](https://docs.python.org/3.14/library/tomllib.html#tomllib.loads) and `tomllib.TOMLDecodeError`; [`Path.read_bytes`](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.read_bytes), `OSError.strerror`, `bytes.decode` / `UnicodeDecodeError`; [`Path.resolve`](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.resolve), [`Path.stat`](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.stat), [`stat.S_ISDIR`](https://docs.python.org/3.14/library/stat.html#stat.S_ISDIR) | Python Software Foundation | PSF-2.0 (calling the API; nothing copied) | pattern-only | CAT-01..CAT-24, CAT-29..CAT-32, CAT-34 | see below |
| `list_probes` | Python 3.14 stdlib: [`Path.iterdir`](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.iterdir), [`Path.stat`](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.stat), [`stat.S_ISDIR`](https://docs.python.org/3.14/library/stat.html#stat.S_ISDIR), [`sorted`](https://docs.python.org/3.14/library/functions.html#sorted) | Python Software Foundation | PSF-2.0 (calling the API; nothing copied) | pattern-only | CAT-25..CAT-28, CAT-33, CAT-34 | see below |

`load_probe` call pattern:

```python
try:
    raw = path.read_bytes()
except OSError as exc:  # CAT-31: "cannot read probe.toml: <exc.strerror>"
    ...
try:
    text = raw.decode("utf-8")
except UnicodeDecodeError:  # CAT-30, CAT-32: "probe.toml is not UTF-8"
    ...
data = tomllib.loads(text)  # TOMLDecodeError -> "invalid probe.toml: <str(exc)>"
```

`tomllib` returns `dict[str, Any]`; narrow each value with `isinstance` (`conventions.md` Types). TOML booleans load as `bool`, which is a subclass of `int`, so the `cap_seconds` check must reject `bool` explicitly (CAT-21). Unknown keys are `sorted(data.keys() - {"id", "prompt", "cap_seconds", "check"})`; report the first (CAT-15). Absolute paths come from `catalog_dir.resolve() / "probes" / probe_id` (CAT-05).

Existence is decided by `stat`, never by `Path.is_dir` or `Path.exists`, which report an unreadable path as absent (Amendment Q#29). Pattern: `try: st = path.stat()`; `except (FileNotFoundError, NotADirectoryError)`: absent; `except OSError as exc`: `CatalogError(f"{path}: cannot read: {exc.strerror}")` (prefixed `probe <id>: ` in `load_probe`); a directory is `stat.S_ISDIR(st.st_mode)`.

`list_probes` call pattern: return `()` when `probes` is absent or not a directory (decided as above); otherwise list it inside `try`/`except OSError` (same message), keep the entries whose `stat` is a directory, sort their names, then `load_probe` each in that order.

## Queries

SOFA (`GET /api/posts`, `tag=python`, `sort=trust`):

| Query | `min_trust_score=60` hits | `min_trust_score=1` hits | Used |
|---|---|---|---|
| `validate toml config file reject unknown keys tomllib` | 0 | 4+, none on topic (top: til `2042851b-e877-4295-b72f-450e63c93df5`, trust 37, a third-party tool's validator) | no |
