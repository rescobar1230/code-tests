# Test table: catalog (`CAT-*`)

Module: `bench.catalog`. Test file: `tests/test_catalog.py`. No row needs Docker.

Names used below:

- `TEST_CATALOG`, `BAD_CATALOG`: the constants in `tests/conftest.py` (`tests/fixtures/catalog`, `tests/fixtures/catalog-bad`).
- `ERR(x)`: `pytest.raises(CatalogError)` whose `str(err)` equals `x` exactly.
- "tmp probe `<id>` with `<toml>`": the test creates `tmp_path/probes/<id>/probe.toml` holding the literal `<toml>`, plus empty directories `tmp_path/probes/<id>/fixture/` and `tmp_path/probes/<id>/check/`, then calls with `catalog_dir=tmp_path`.

Message wording comes from the `load_probe` docstring in `interfaces/bench/catalog.py`. Fixture values were read off the files under `docs/blueprint/s1/fixtures/tests/fixtures/` (copied to `tests/fixtures/` by Unit 01).

| Id | Function | Input (literal) | Expected (literal) | Source |
|---|---|---|---|---|
| CAT-01 | `load_probe` | `load_probe(TEST_CATALOG, "edit-ok")` | `ProbeSpec(id="edit-ok", prompt="edit-ok prompt", cap_seconds=600, fixture_dir=TEST_CATALOG.resolve() / "probes" / "edit-ok" / "fixture", check_dir=TEST_CATALOG.resolve() / "probes" / "edit-ok" / "check", check_command="bash check.sh")` | Stories 70, 71; `catalog/probes/edit-ok/probe.toml` (only `id` and `prompt` set, so defaults apply); `catalog` module docstring (defaults 600 and `"bash check.sh"`); `load_probe` docstring |
| CAT-02 | `load_probe` | `load_probe(TEST_CATALOG, "slow")` | `.id == "slow"`, `.prompt == "slow prompt"`, `.cap_seconds == 3`, `.check_command == "bash check.sh"` | Story 71; `catalog/probes/slow/probe.toml` lines 2-4 |
| CAT-03 | `load_probe` | `load_probe(TEST_CATALOG, "edit-ok")` | `.fixture_dir.is_absolute() is True`; `.fixture_dir.is_dir() is True`; `(.fixture_dir / "README.md").read_text() == "edit-ok fixture\n"` | `load_probe` docstring (absolute paths); `catalog/probes/edit-ok/fixture/README.md` |
| CAT-04 | `load_probe` | `load_probe(TEST_CATALOG, "edit-ok")` | `.check_dir.is_absolute() is True`; `(.check_dir / "check.sh").is_file() is True` | `load_probe` docstring; `catalog/probes/edit-ok/check/check.sh` |
| CAT-05 | `load_probe` | `monkeypatch.chdir(TEST_CATALOG.parent)`; `load_probe(Path("catalog"), "edit-ok")` | `.fixture_dir == TEST_CATALOG.resolve() / "probes" / "edit-ok" / "fixture"`; `.check_dir == TEST_CATALOG.resolve() / "probes" / "edit-ok" / "check"` (relative `catalog_dir` still yields absolute paths) | `load_probe` docstring (`catalog_dir.resolve()`) |
| CAT-06 | `load_probe` | tmp probe `p1` with `id = "p1"\nprompt = "p1 prompt"\ncap_seconds = 1\n` | `.cap_seconds == 1` (lower bound accepted) | `catalog` module docstring ("integer 1-600") |
| CAT-07 | `load_probe` | tmp probe `p600` with `id = "p600"\nprompt = "p600 prompt"\ncap_seconds = 600\ncheck = "sh run.sh --strict"\n` | `.cap_seconds == 600`; `.check_command == "sh run.sh --strict"` | Story 71 (10 minutes = 600 s); `catalog` module docstring; `load_probe` docstring (verbatim) |
| CAT-08 | `load_probe` | tmp probe `multi` with `id = "multi"\nprompt = """\nLine one.\n  Line two.\n"""\n` | `.prompt == "Line one.\n  Line two.\n"` (TOML trims the newline after the opening `"""`; the rest is verbatim, not stripped) | Story 70 (direct prompt); `load_probe` docstring ("returned verbatim") |
| CAT-09 | `load_probe` | `load_probe(TEST_CATALOG, "no-such-probe")`; `load_probe(TEST_CATALOG, "café")`; `load_probe(TEST_CATALOG, "../edit-ok")`; `load_probe(TEST_CATALOG, "..")` | `ERR("probe no-such-probe: not found under " + str(TEST_CATALOG / "probes"))`; `ERR("probe café: not found under " + str(TEST_CATALOG / "probes"))`; `ERR("probe ../edit-ok: not found under " + str(TEST_CATALOG / "probes"))`; `ERR("probe ..: not found under " + str(TEST_CATALOG / "probes"))` (id verbatim; a non-component id never escapes `probes/`) | `load_probe` docstring |
| CAT-10 | `load_probe` | `load_probe(BAD_CATALOG, "no-toml")` | `ERR("probe no-toml: missing probe.toml")` | `catalog-bad/probes/no-toml/` (has `fixture/` and `check/`, no `probe.toml`); `load_probe` docstring |
| CAT-11 | `load_probe` | `load_probe(BAD_CATALOG, "bad-toml")` | raises `CatalogError`; `str(err).startswith("probe bad-toml: invalid probe.toml: ") is True` | `catalog-bad/probes/bad-toml/probe.toml` (line 2 is an unterminated string); `load_probe` docstring |
| CAT-12 | `load_probe` | `load_probe(BAD_CATALOG, "id-mismatch")` | `ERR("probe id-mismatch: id must equal the directory name")` | `catalog-bad/probes/id-mismatch/probe.toml` (`id = "other"`); `catalog` module docstring; `load_probe` docstring |
| CAT-13 | `load_probe` | tmp probe `noid` with `prompt = "no id prompt"\n`; and tmp probe `intid` with `id = 7\nprompt = "int id prompt"\n` | `ERR("probe noid: id must equal the directory name")`; `ERR("probe intid: id must equal the directory name")` | `load_probe` docstring (absent or not a string) |
| CAT-14 | `load_probe` | `load_probe(BAD_CATALOG, "unknown-key")` | `ERR("probe unknown-key: unknown key tier")` | `catalog-bad/probes/unknown-key/probe.toml` (`tier = 3`); `catalog` module docstring ("Unknown keys are an error"); `load_probe` docstring |
| CAT-15 | `load_probe` | tmp probe `twokeys` with `id = "wrong"\nprompt = ""\nzeta = 1\nalpha = 2\n` | `ERR("probe twokeys: unknown key alpha")` (unknown key is checked before `id` and `prompt`; first in sorted order) | `load_probe` docstring (order; "first unknown key in sorted order") |
| CAT-16 | `load_probe` | `load_probe(BAD_CATALOG, "empty-prompt")` | `ERR("probe empty-prompt: prompt must be a non-empty string")` | `catalog-bad/probes/empty-prompt/probe.toml` (`prompt = ""`); `catalog` module docstring |
| CAT-17 | `load_probe` | `load_probe(BAD_CATALOG, "no-prompt")` | `ERR("probe no-prompt: prompt must be a non-empty string")` | `catalog-bad/probes/no-prompt/probe.toml` (only `id`); `load_probe` docstring (absent) |
| CAT-18 | `load_probe` | `load_probe(BAD_CATALOG, "cap-zero")` | `ERR("probe cap-zero: cap_seconds must be an integer from 1 to 600")` | `catalog-bad/probes/cap-zero/probe.toml` (`cap_seconds = 0`); `catalog` module docstring |
| CAT-19 | `load_probe` | `load_probe(BAD_CATALOG, "cap-601")` | `ERR("probe cap-601: cap_seconds must be an integer from 1 to 600")` | Story 71; `catalog-bad/probes/cap-601/probe.toml` (`cap_seconds = 601`); `MAX_CAP_SECONDS = 600` |
| CAT-20 | `load_probe` | `load_probe(BAD_CATALOG, "cap-string")` | `ERR("probe cap-string: cap_seconds must be an integer from 1 to 600")` | `catalog-bad/probes/cap-string/probe.toml` (`cap_seconds = "60"`); `load_probe` docstring |
| CAT-21 | `load_probe` | `load_probe(BAD_CATALOG, "cap-bool")`; and tmp probe `capfloat` with `id = "capfloat"\nprompt = "p"\ncap_seconds = 60.0\n` | `ERR("probe cap-bool: cap_seconds must be an integer from 1 to 600")`; `ERR("probe capfloat: cap_seconds must be an integer from 1 to 600")` | `catalog-bad/probes/cap-bool/probe.toml` (`cap_seconds = true`); `load_probe` docstring (boolean and float rejected) |
| CAT-22 | `load_probe` | `load_probe(BAD_CATALOG, "empty-check")`; and tmp probe `intcheck` with `id = "intcheck"\nprompt = "p"\ncheck = 1\n` | `ERR("probe empty-check: check must be a non-empty string")`; `ERR("probe intcheck: check must be a non-empty string")` | `catalog-bad/probes/empty-check/probe.toml` (`check = ""`); `catalog` module docstring; `load_probe` docstring |
| CAT-23 | `load_probe` | `load_probe(BAD_CATALOG, "no-fixture")` | `ERR("probe no-fixture: missing fixture/ directory")` | `catalog-bad/probes/no-fixture/` (valid `probe.toml`, `check/`, no `fixture/`); `load_probe` docstring |
| CAT-24 | `load_probe` | `load_probe(BAD_CATALOG, "no-check")` | `ERR("probe no-check: missing check/ directory")` | `catalog-bad/probes/no-check/` (valid `probe.toml`, `fixture/`, no `check/`); `load_probe` docstring |
| CAT-25 | `list_probes` | `list_probes(TEST_CATALOG)` | `tuple(p.id for p in result) == ("edit-ok", "slow")`; `result[0] == load_probe(TEST_CATALOG, "edit-ok")` | `list_probes` docstring; `tests/fixtures/catalog/probes/` holds exactly `edit-ok` and `slow` |
| CAT-26 | `list_probes` | `shutil.copytree(TEST_CATALOG, tmp_path / "cat")`; write `tmp_path/cat/probes/NOTES.txt` = `"not a probe\n"`; add tmp probe `a-first` under `tmp_path/cat` with `id = "a-first"\nprompt = "a prompt"\n`; `list_probes(tmp_path / "cat")` | ids `("a-first", "edit-ok", "slow")` (sorted; the file is ignored) | `list_probes` docstring |
| CAT-27 | `list_probes` | `list_probes(tmp_path)` (no `probes/`); `list_probes(tmp_path / "absent")` (directory itself absent); `(tmp_path / "e" / "probes").mkdir(parents=True)` then `list_probes(tmp_path / "e")` | `()`; `()`; `()` | `list_probes` docstring ("A missing `probes` directory yields an empty tuple") |
| CAT-28 | `list_probes` | `list_probes(BAD_CATALOG)` | raises `CatalogError`; `str(err).startswith("probe bad-toml: invalid probe.toml: ") is True` (`bad-toml` sorts first of the 14 bad Probes); `isinstance(err, BenchError) is True` | `list_probes` docstring ("first invalid Probe, in that order"); `catalog-bad/probes/` listing; `interfaces/bench/errors.py` |
| CAT-29 | `load_probe` | `load_probe(repo_root() / "catalog", "smoke-edit")` (the real catalog, `bench.config.repo_root`) | `.id == "smoke-edit"`; `.prompt == "In greeting.txt, change the word hello to goodbye. Change nothing else."`; `.cap_seconds == 300`; `.check_command == "bash check.sh"`; `(.fixture_dir / "greeting.txt").read_text() == "hello world\n"`; `(.check_dir / "check.sh").is_file() is True` | Stories 70, 71; `## Smoke Probe` below |
| CAT-30 | `load_probe` | `load_probe(BAD_CATALOG, "not-utf8")` | `ERR("probe not-utf8: probe.toml is not UTF-8")` | `catalog-bad/probes/not-utf8/probe.toml` (bytes `id = "not-utf8"\nprompt = "\xff"\n`); `conventions.md` Output, I/O policy; `load_probe` docstring |
| CAT-31 | `load_probe` | skip when `os.geteuid() == 0`; `shutil.copytree(TEST_CATALOG, tmp_path / "cat")`; `(tmp_path / "cat" / "probes" / "edit-ok" / "probe.toml").chmod(0o000)`; `load_probe(tmp_path / "cat", "edit-ok")`; restore mode `0o644` in teardown | `ERR("probe edit-ok: cannot read probe.toml: Permission denied")` | `conventions.md` Output, I/O policy; `load_probe` docstring (`<reason>` is `strerror`) |
| CAT-32 | `load_probe` | tmp probe `wrong-dir` written as bytes `b'id = "other"\nzeta = "\xff"\n'` | `ERR("probe wrong-dir: probe.toml is not UTF-8")` (decoding is checked before TOML, unknown keys, and `id`) | `load_probe` docstring (check order) |
| CAT-33 | `list_probes` | skip when `os.geteuid() == 0`; `shutil.copytree(TEST_CATALOG, tmp_path / "cat")`; `(tmp_path / "cat" / "probes").chmod(0o000)`; `list_probes(tmp_path / "cat")`; restore mode `0o755` in teardown | `ERR(f"{tmp_path / 'cat' / 'probes'}: cannot read: Permission denied")` (listing `probes` fails; it is not reported as empty) | `list_probes` docstring (`<path>: cannot read: <reason>`); `conventions.md` Output, I/O policy |
| CAT-34 | `load_probe`, `list_probes` | skip when `os.geteuid() == 0`; `shutil.copytree(TEST_CATALOG, tmp_path / "cat")`; `(tmp_path / "cat").chmod(0o000)`; (a) `load_probe(tmp_path / "cat", "edit-ok")`; (b) `list_probes(tmp_path / "cat")`; restore mode `0o755` in teardown | (a) `ERR(f"probe edit-ok: {tmp_path / 'cat' / 'probes' / 'edit-ok'}: cannot read: Permission denied")`; (b) `ERR(f"{tmp_path / 'cat' / 'probes'}: cannot read: Permission denied")` (neither reports "not found" or an empty catalog) | `load_probe` docstring (check order; existence decided by `stat`); `list_probes` docstring |

## Smoke Probe

The real-omp Probe for manual row `M01`. Unit 03 writes these three files verbatim (`structure.md` Tree). The prompt changes `hello` to `goodbye` in `greeting.txt`; the Check passes iff `/work/greeting.txt` is exactly `goodbye world\n`. `cap_seconds` is 300; `check` is omitted, so the default `bash check.sh` applies.

### `catalog/probes/smoke-edit/probe.toml`

```toml
id = "smoke-edit"
prompt = "In greeting.txt, change the word hello to goodbye. Change nothing else."
cap_seconds = 300
```

### `catalog/probes/smoke-edit/fixture/greeting.txt`

```text
hello world
```

The file is the 12 bytes `hello world\n`.

### `catalog/probes/smoke-edit/check/check.sh`

```bash
#!/usr/bin/env bash
# Passes iff /work/greeting.txt is exactly "goodbye world" plus a newline.
set -u
if [ ! -f /work/greeting.txt ]; then
  echo "greeting.txt missing"
  exit 1
fi
actual="$(cat /work/greeting.txt; printf x)"
if [ "${actual%x}" != "goodbye world"$'\n' ]; then
  echo "greeting.txt mismatch"
  exit 1
fi
```

On pass it prints nothing and exits 0; on fail it prints one of the two lines shown and exits 1.

## Test-catalog fixtures (for other seams)

- `edit-ok`: `probe.toml` is `id = "edit-ok"` and `prompt = "edit-ok prompt"`. `fixture/README.md` is `edit-ok fixture\n`. `check/check.sh` passes (exit 0, no output) iff `/work/answer.txt` is exactly `edit-ok prompt\n`, which `FakeAdapter("edit")` writes; otherwise it prints `answer.txt missing` or `answer.txt mismatch` and exits 1.
- `slow`: `probe.toml` sets `cap_seconds = 3` and `check = "bash check.sh"`, prompt `slow prompt`. `fixture/README.md` is `slow fixture\n`. Its Check is the same script expecting `slow prompt\n`; on an untouched worktree it prints `answer.txt missing` and exits 1.
- `catalog-bad/probes/`: `bad-toml`, `cap-601`, `cap-bool`, `cap-string`, `cap-zero`, `empty-check`, `empty-prompt`, `id-mismatch`, `no-check`, `no-fixture`, `no-prompt`, `no-toml`, `not-utf8`, `unknown-key`. Each has exactly one defect.
