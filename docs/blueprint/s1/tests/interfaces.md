# Test table: interfaces (`INT-01`..`INT-01`)

Seam: `scripts/check_interfaces.py` (see `materials.md`, Commands). Tests live in `tests/test_interfaces.py`. No row needs Docker. No story; it guards the Sheets themselves.

## Literals

- `ROOT` is `bench.config.repo_root()`.
- `COPY`: a copy under `tmp_path / "repo"` of `ROOT`'s `scripts/check_interfaces.py`, `docs/blueprint/s1/interfaces/`, `src/bench/`, `tests/conftest.py`, and `tests/fakes/` (`shutil.copy2` for files, `shutil.copytree` for directories). The script resolves its repository from its own path, so it compares the copy.
- `RUN` = `subprocess.run([sys.executable, str(tmp_path / "repo" / "scripts" / "check_interfaces.py")], check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)`.
- `IMPL` = `tmp_path / "repo" / "src" / "bench" / "config.py"`; `IFACE` = `tmp_path / "repo" / "docs" / "blueprint" / "s1" / "interfaces" / "bench" / "config.py"`.

## Rows

| Id | Function | Input (literal) | Expected (literal) | Source |
|---|---|---|---|---|
| INT-01 | `check_interfaces.main` | build `COPY`; `RUN`; then append `'\n\ndef drift() -> None:\n    """D."""\n'` to `IMPL`; `RUN` again | First run: `returncode == 0`, `stdout == ""`. Second run: `returncode == 1`; `stdout == f"{IMPL}: unexpected docstring drift not declared in {IFACE}\n{IMPL}: unexpected function drift not declared in {IFACE}\n"` (keys in sorted order) | `materials.md` (exits 1 listing drift); `scripts/check_interfaces.py`; Drafter probe 2026-12-03; answer to #33 |
