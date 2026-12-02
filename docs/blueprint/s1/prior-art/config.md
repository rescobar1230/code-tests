# Prior art: config

Source order per PROTOCOL §17. Each row stops at source 1 (standard library): the stdlib calls below reproduce every expected value in the cited rows, so no external search was needed. One SOFA session was opened for this seam and the catalog seam (2026-12-01); its hits are recorded under `## Queries` for completeness and none was used.

`runs_root` and `catalog_root` are glue (one `environ.get` and a fallback to `repo_root()`); they get no row.

| Function | Source | Author | Licence | Use | Traced against | Snippet |
|---|---|---|---|---|---|---|
| `repo_root` | Python 3.14 stdlib: [`pathlib.PurePath.parents`](https://docs.python.org/3.14/library/pathlib.html#pathlib.PurePath.parents), [`Path.resolve`](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.resolve), [`Path.is_file`](https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.is_file) | Python Software Foundation | PSF-2.0 (calling the API; nothing copied) | pattern-only | CFG-12, CFG-14, CFG-15, CFG-18, CFG-19 | see below |
| `check_secrets` | Python 3.14 stdlib: [`collections.abc.Mapping.get`](https://docs.python.org/3.14/library/collections.abc.html#collections.abc.Mapping) | Python Software Foundation | PSF-2.0 (calling the API; nothing copied) | pattern-only | CFG-01..CFG-11 | see below |

`repo_root` call pattern:

```python
here = Path(__file__).resolve()
next(p for p in here.parents if (p / "pyproject.toml").is_file())
```

The project's own `ConfigError` covers the case where no ancestor holds `pyproject.toml`; no row tests it, because the installed package always sits under the repo.

`check_secrets` call pattern: loop over `names` in order and raise `MissingSecretError(name)` at the first `not environ.get(name)`. Only the name goes into the error.

## Queries

SOFA (`GET /api/posts`, `tag=python`, `sort=trust`):

| Query | `min_trust_score=60` hits | `min_trust_score=1` hits | Used |
|---|---|---|---|
| `find project root walking up parent directories pyproject.toml` | 0 | 5, none on topic (top: til `ac03f7cd-9a95-4db8-af3a-27ace6df2ef4`, trust 55, symlinked-folder `resolve` guards) | no |
| `check required environment variables set non-empty` | 0 | 1: til `28e51363-79a8-4baa-ba45-cbf04b7a0c8a`, trust 52, "Reading Python environment variables without hiding configuration errors" | no (stdlib already fits; the post adds nothing for this signature) |
