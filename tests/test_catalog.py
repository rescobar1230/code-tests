"""Rows CAT-01 to CAT-34: Probe catalog loading."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from bench.catalog import list_probes, load_probe
from bench.config import repo_root
from bench.errors import BenchError, CatalogError

FIXTURES = Path(__file__).parent / "fixtures"
TEST_CATALOG = FIXTURES / "catalog"
BAD_CATALOG = FIXTURES / "catalog-bad"


def _make_probe(catalog_dir: Path, probe_id: str, toml: str) -> Path:
    probe = catalog_dir / "probes" / probe_id
    (probe / "fixture").mkdir(parents=True)
    (probe / "check").mkdir()
    (probe / "probe.toml").write_text(toml, encoding="utf-8")
    return probe


def _expect(message: str, catalog_dir: Path, probe_id: str) -> None:
    with pytest.raises(CatalogError) as excinfo:
        load_probe(catalog_dir, probe_id)
    assert str(excinfo.value) == message


def test_cat_01_load_probe_applies_defaults() -> None:
    probe = load_probe(TEST_CATALOG, "edit-ok")
    assert probe.id == "edit-ok"
    assert probe.prompt == "edit-ok prompt"
    assert probe.cap_seconds == 600
    assert probe.fixture_dir == TEST_CATALOG.resolve() / "probes" / "edit-ok" / "fixture"
    assert probe.check_dir == TEST_CATALOG.resolve() / "probes" / "edit-ok" / "check"
    assert probe.check_command == "bash check.sh"


def test_cat_02_load_probe_reads_slow_cap() -> None:
    probe = load_probe(TEST_CATALOG, "slow")
    assert probe.id == "slow"
    assert probe.prompt == "slow prompt"
    assert probe.cap_seconds == 3
    assert probe.check_command == "bash check.sh"


def test_cat_03_load_probe_fixture_dir_is_absolute_and_populated() -> None:
    probe = load_probe(TEST_CATALOG, "edit-ok")
    assert probe.fixture_dir.is_absolute() is True
    assert probe.fixture_dir.is_dir() is True
    assert (probe.fixture_dir / "README.md").read_text(encoding="utf-8") == "edit-ok fixture\n"


def test_cat_04_load_probe_check_dir_is_absolute_and_populated() -> None:
    probe = load_probe(TEST_CATALOG, "edit-ok")
    assert probe.check_dir.is_absolute() is True
    assert (probe.check_dir / "check.sh").is_file() is True


def test_cat_05_load_probe_resolves_relative_catalog_dir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(TEST_CATALOG.parent)
    probe = load_probe(Path("catalog"), "edit-ok")
    assert probe.fixture_dir == TEST_CATALOG.resolve() / "probes" / "edit-ok" / "fixture"
    assert probe.check_dir == TEST_CATALOG.resolve() / "probes" / "edit-ok" / "check"


def test_cat_06_load_probe_accepts_cap_lower_bound(tmp_path: Path) -> None:
    _make_probe(tmp_path, "p1", 'id = "p1"\nprompt = "p1 prompt"\ncap_seconds = 1\n')
    assert load_probe(tmp_path, "p1").cap_seconds == 1


def test_cat_07_load_probe_accepts_cap_upper_bound_and_check(tmp_path: Path) -> None:
    _make_probe(
        tmp_path,
        "p600",
        'id = "p600"\nprompt = "p600 prompt"\ncap_seconds = 600\ncheck = "sh run.sh --strict"\n',
    )
    probe = load_probe(tmp_path, "p600")
    assert probe.cap_seconds == 600
    assert probe.check_command == "sh run.sh --strict"


def test_cat_08_load_probe_returns_multiline_prompt_verbatim(tmp_path: Path) -> None:
    _make_probe(
        tmp_path,
        "multi",
        'id = "multi"\nprompt = """\nLine one.\n  Line two.\n"""\n',
    )
    assert load_probe(tmp_path, "multi").prompt == "Line one.\n  Line two.\n"


def test_cat_09_load_probe_rejects_missing_and_non_component_ids() -> None:
    expected = "not found under " + str(TEST_CATALOG / "probes")
    _expect(f"probe no-such-probe: {expected}", TEST_CATALOG, "no-such-probe")
    _expect(f"probe café: {expected}", TEST_CATALOG, "café")
    _expect(f"probe ../edit-ok: {expected}", TEST_CATALOG, "../edit-ok")
    _expect(f"probe ..: {expected}", TEST_CATALOG, "..")


def test_cat_10_load_probe_rejects_missing_toml() -> None:
    _expect("probe no-toml: missing probe.toml", BAD_CATALOG, "no-toml")


def test_cat_11_load_probe_rejects_invalid_toml() -> None:
    with pytest.raises(CatalogError) as excinfo:
        load_probe(BAD_CATALOG, "bad-toml")
    assert str(excinfo.value).startswith("probe bad-toml: invalid probe.toml: ") is True


def test_cat_12_load_probe_rejects_id_mismatch() -> None:
    _expect(
        "probe id-mismatch: id must equal the directory name",
        BAD_CATALOG,
        "id-mismatch",
    )


def test_cat_13_load_probe_rejects_absent_and_non_string_id(tmp_path: Path) -> None:
    _make_probe(tmp_path, "noid", 'prompt = "no id prompt"\n')
    _make_probe(tmp_path, "intid", 'id = 7\nprompt = "int id prompt"\n')
    _expect("probe noid: id must equal the directory name", tmp_path, "noid")
    _expect("probe intid: id must equal the directory name", tmp_path, "intid")


def test_cat_14_load_probe_rejects_unknown_key() -> None:
    _expect("probe unknown-key: unknown key tier", BAD_CATALOG, "unknown-key")


def test_cat_15_load_probe_rejects_first_unknown_key_in_sorted_order(
    tmp_path: Path,
) -> None:
    _make_probe(
        tmp_path,
        "twokeys",
        'id = "wrong"\nprompt = ""\nzeta = 1\nalpha = 2\n',
    )
    _expect("probe twokeys: unknown key alpha", tmp_path, "twokeys")


def test_cat_16_load_probe_rejects_empty_prompt() -> None:
    _expect("probe empty-prompt: prompt must be a non-empty string", BAD_CATALOG, "empty-prompt")


def test_cat_17_load_probe_rejects_missing_prompt() -> None:
    _expect("probe no-prompt: prompt must be a non-empty string", BAD_CATALOG, "no-prompt")


def test_cat_18_load_probe_rejects_zero_cap() -> None:
    _expect(
        "probe cap-zero: cap_seconds must be an integer from 1 to 600",
        BAD_CATALOG,
        "cap-zero",
    )


def test_cat_19_load_probe_rejects_cap_above_maximum() -> None:
    _expect(
        "probe cap-601: cap_seconds must be an integer from 1 to 600",
        BAD_CATALOG,
        "cap-601",
    )


def test_cat_20_load_probe_rejects_string_cap() -> None:
    _expect(
        "probe cap-string: cap_seconds must be an integer from 1 to 600",
        BAD_CATALOG,
        "cap-string",
    )


def test_cat_21_load_probe_rejects_boolean_and_float_cap(tmp_path: Path) -> None:
    _make_probe(
        tmp_path,
        "capfloat",
        'id = "capfloat"\nprompt = "p"\ncap_seconds = 60.0\n',
    )
    _expect(
        "probe cap-bool: cap_seconds must be an integer from 1 to 600",
        BAD_CATALOG,
        "cap-bool",
    )
    _expect(
        "probe capfloat: cap_seconds must be an integer from 1 to 600",
        tmp_path,
        "capfloat",
    )


def test_cat_22_load_probe_rejects_empty_and_non_string_check(tmp_path: Path) -> None:
    _make_probe(tmp_path, "intcheck", 'id = "intcheck"\nprompt = "p"\ncheck = 1\n')
    _expect(
        "probe empty-check: check must be a non-empty string",
        BAD_CATALOG,
        "empty-check",
    )
    _expect(
        "probe intcheck: check must be a non-empty string",
        tmp_path,
        "intcheck",
    )


def test_cat_23_load_probe_rejects_missing_fixture() -> None:
    _expect("probe no-fixture: missing fixture/ directory", BAD_CATALOG, "no-fixture")


def test_cat_24_load_probe_rejects_missing_check() -> None:
    _expect("probe no-check: missing check/ directory", BAD_CATALOG, "no-check")


def test_cat_25_list_probes_returns_sorted_specs() -> None:
    result = list_probes(TEST_CATALOG)
    assert tuple(probe.id for probe in result) == ("edit-ok", "slow")
    assert result[0] == load_probe(TEST_CATALOG, "edit-ok")


def test_cat_26_list_probes_ignores_files_and_sorts(tmp_path: Path) -> None:
    shutil.copytree(TEST_CATALOG, tmp_path / "cat")
    (tmp_path / "cat" / "probes" / "NOTES.txt").write_text("not a probe\n", encoding="utf-8")
    _make_probe(tmp_path / "cat", "a-first", 'id = "a-first"\nprompt = "a prompt"\n')
    assert tuple(probe.id for probe in list_probes(tmp_path / "cat")) == (
        "a-first",
        "edit-ok",
        "slow",
    )


def test_cat_27_list_probes_returns_empty_for_missing_probes_dir(tmp_path: Path) -> None:
    assert list_probes(tmp_path) == ()
    assert list_probes(tmp_path / "absent") == ()
    (tmp_path / "e" / "probes").mkdir(parents=True)
    assert list_probes(tmp_path / "e") == ()


def test_cat_28_list_probes_reports_first_invalid_probe() -> None:
    with pytest.raises(CatalogError) as excinfo:
        list_probes(BAD_CATALOG)
    err = excinfo.value
    assert str(err).startswith("probe bad-toml: invalid probe.toml: ") is True
    assert isinstance(err, BenchError) is True


def test_cat_29_load_probe_reads_real_smoke_probe() -> None:
    probe = load_probe(repo_root() / "catalog", "smoke-edit")
    assert probe.id == "smoke-edit"
    assert probe.prompt == (
        "In greeting.txt, change the word hello to goodbye. Change nothing else."
    )
    assert probe.cap_seconds == 300
    assert probe.check_command == "bash check.sh"
    assert (probe.fixture_dir / "greeting.txt").read_text(encoding="utf-8") == "hello world\n"
    assert (probe.check_dir / "check.sh").is_file() is True


def test_cat_30_load_probe_rejects_non_utf8_toml() -> None:
    _expect("probe not-utf8: probe.toml is not UTF-8", BAD_CATALOG, "not-utf8")


def test_cat_31_load_probe_reports_unreadable_toml(tmp_path: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root can read a 0o000 file")
    shutil.copytree(TEST_CATALOG, tmp_path / "cat")
    toml = tmp_path / "cat" / "probes" / "edit-ok" / "probe.toml"
    toml.chmod(0o000)
    try:
        _expect(
            "probe edit-ok: cannot read probe.toml: Permission denied",
            tmp_path / "cat",
            "edit-ok",
        )
    finally:
        toml.chmod(0o644)


def test_cat_32_load_probe_checks_utf8_before_toml(tmp_path: Path) -> None:
    probe = _make_probe(tmp_path, "wrong-dir", "")
    (probe / "probe.toml").write_bytes(b'id = "other"\nzeta = "\xff"\n')
    _expect("probe wrong-dir: probe.toml is not UTF-8", tmp_path, "wrong-dir")


def test_cat_33_list_probes_reports_unreadable_probes_dir(tmp_path: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root can list a 0o000 directory")
    shutil.copytree(TEST_CATALOG, tmp_path / "cat")
    probes = tmp_path / "cat" / "probes"
    probes.chmod(0o000)
    try:
        with pytest.raises(CatalogError) as excinfo:
            list_probes(tmp_path / "cat")
    finally:
        probes.chmod(0o755)
    assert str(excinfo.value) == f"{probes}: cannot read: Permission denied"


def test_cat_34_unsearchable_catalog_is_not_reported_missing(tmp_path: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root can search a 0o000 directory")
    shutil.copytree(TEST_CATALOG, tmp_path / "cat")
    catalog = tmp_path / "cat"
    catalog.chmod(0o000)
    try:
        _expect(
            f"probe edit-ok: {catalog / 'probes' / 'edit-ok'}: cannot read: Permission denied",
            catalog,
            "edit-ok",
        )
        with pytest.raises(CatalogError) as excinfo:
            list_probes(catalog)
    finally:
        catalog.chmod(0o755)
    assert str(excinfo.value) == f"{catalog / 'probes'}: cannot read: Permission denied"
