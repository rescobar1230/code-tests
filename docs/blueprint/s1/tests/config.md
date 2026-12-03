# Test table: config (`CFG-*`)

Module: `bench.config`. Test file: `tests/test_config.py`. No row needs Docker.

`MissingSecretError(name)` renders as `missing secret <name>: export it from your secret store` (`interfaces/bench/errors.py`). `repo_root()` below means the value `bench.config.repo_root()` returns in the same test process.

| Id | Function | Input (literal) | Expected (literal) | Source | Marks |
|---|---|---|---|---|---|
| CFG-01 | `check_secrets` | `names=("CLAUDE_CODE_OAUTH_TOKEN",)`, `environ={"CLAUDE_CODE_OAUTH_TOKEN": "tok-123"}` | returns `None`, no exception | Story 42; `config.check_secrets` docstring | |
| CFG-02 | `check_secrets` | `names=()`, `environ={}` | returns `None`, no exception | `config.check_secrets` docstring (no name to fail) | |
| CFG-03 | `check_secrets` | `names=("CLAUDE_CODE_OAUTH_TOKEN",)`, `environ={}` (unset) | raises `MissingSecretError`; `str(err) == "missing secret CLAUDE_CODE_OAUTH_TOKEN: export it from your secret store"`; `err.name == "CLAUDE_CODE_OAUTH_TOKEN"` | Story 42; `config.check_secrets` docstring; `errors.MissingSecretError.__init__` | |
| CFG-04 | `check_secrets` | `names=("CLAUDE_CODE_OAUTH_TOKEN",)`, `environ={"CLAUDE_CODE_OAUTH_TOKEN": ""}` (empty) | raises `MissingSecretError`; `str(err) == "missing secret CLAUDE_CODE_OAUTH_TOKEN: export it from your secret store"` | Story 42; `config.check_secrets` docstring ("unset or empty") | |
| CFG-05 | `check_secrets` | `names=("SECRET_A", "SECRET_B")`, `environ={}` | raises `MissingSecretError` with `err.name == "SECRET_A"` (first missing in `names` order) | `config.check_secrets` docstring ("first name in `names`") | |
| CFG-06 | `check_secrets` | `names=("SECRET_A", "SECRET_B")`, `environ={"SECRET_A": "a-val"}` | raises `MissingSecretError` with `err.name == "SECRET_B"` | `config.check_secrets` docstring | |
| CFG-07 | `check_secrets` | `names=("SECRET_B", "SECRET_A")`, `environ={"SECRET_A": "", "SECRET_B": ""}` | raises `MissingSecretError` with `err.name == "SECRET_B"` (order follows `names`, not sorted or environ order) | `config.check_secrets` docstring | |
| CFG-08 | `check_secrets` | `names=("SECRET_A", "SECRET_B")`, `environ={"SECRET_A": "s3cr3t-value-0042", "SECRET_B": ""}` | raises `MissingSecretError`, `err.name == "SECRET_B"`; `"s3cr3t-value-0042" not in str(err)` and `"s3cr3t-value-0042" not in repr(err.args)` | Story 42; `errors.MissingSecretError` docstring ("never contains a value"); `conventions.md` Errors | |
| CFG-09 | `check_secrets` | `names=("SECRET_A",)`, `environ={"SECRET_A": " "}` | returns `None` (a single space is non-empty) | `config.check_secrets` docstring ("unset or empty") | |
| CFG-10 | `check_secrets` | `monkeypatch.setenv("SECRET_A", "from-os")`; call `names=("SECRET_A",)`, `environ={}` | raises `MissingSecretError` with `err.name == "SECRET_A"` (reads the `environ` argument, not `os.environ`) | `config.check_secrets` signature; `conventions.md` Configuration and environment | |
| CFG-11 | `check_secrets` | `names=("SECRET_A",)`, `environ=types.MappingProxyType({"SECRET_A": ""})` | raises `MissingSecretError` with `err.name == "SECRET_A"` (any read-only `Mapping` is accepted) | `config.check_secrets` signature (`Mapping[str, str]`) | |
| CFG-12 | `repo_root` | `repo_root()` | `.is_absolute() is True`; `(repo_root() / "pyproject.toml").is_file() is True`; `(repo_root() / "src" / "bench" / "config.py").is_file() is True` | `config.repo_root` docstring; `structure.md` Tree | |
| CFG-13 | `runs_root` | `environ={"BENCH_RUNS_DIR": "/tmp/bench-runs-override"}` | `Path("/tmp/bench-runs-override")` | `config.runs_root` docstring | |
| CFG-14 | `runs_root` | `environ={}` | `repo_root() / "runs"` | `config.runs_root` docstring | |
| CFG-15 | `runs_root` | `environ={"BENCH_RUNS_DIR": ""}` | `repo_root() / "runs"` (empty string falls back) | `config.runs_root` docstring ("set and non-empty") | |
| CFG-16 | `runs_root` | `environ={"BENCH_RUNS_DIR": str(tmp_path / "not-yet")}` | returns `tmp_path / "not-yet"`; afterwards `(tmp_path / "not-yet").exists() is False`. Also `environ={"BENCH_RUNS_DIR": "rel/runs"}` returns `Path("rel/runs")` | `config.runs_root` docstring ("unresolved; nothing is created") | |
| CFG-17 | `catalog_root` | `environ={"BENCH_CATALOG_DIR": "/tmp/bench-catalog-override"}`; and `environ={"BENCH_CATALOG_DIR": "rel/catalog"}` | `Path("/tmp/bench-catalog-override")`; `Path("rel/catalog")` | `config.catalog_root` docstring | |
| CFG-18 | `catalog_root` | `environ={}` | `repo_root() / "catalog"` | `config.catalog_root` docstring | |
| CFG-19 | `catalog_root` | `environ={"BENCH_CATALOG_DIR": ""}`; and `environ={"BENCH_RUNS_DIR": "/tmp/other"}` | both `repo_root() / "catalog"` (empty falls back; the runs variable is ignored) | `config.catalog_root` docstring | |
| CFG-20 | `repo_root` | `(tmp_path / "pkg").mkdir()`; `(tmp_path / "pkg" / "config.py").write_text("")`; `monkeypatch.setattr(bench.config, "__file__", str(tmp_path / "pkg" / "config.py"))`; `repo_root()` | raises `ConfigError` with `str(err) == f"no pyproject.toml above {(tmp_path / 'pkg' / 'config.py').resolve()}"` | `config.repo_root` docstring; answer to #33 | |
