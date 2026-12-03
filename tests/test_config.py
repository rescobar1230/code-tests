"""Rows CFG-01 to CFG-20: host configuration and secret checking."""

from __future__ import annotations

import types
from pathlib import Path

import pytest

import bench.config
from bench.config import catalog_root, check_secrets, repo_root, runs_root
from bench.errors import ConfigError, MissingSecretError


def test_cfg_01_check_secrets_accepts_present_secret() -> None:
    check_secrets(("CLAUDE_CODE_OAUTH_TOKEN",), {"CLAUDE_CODE_OAUTH_TOKEN": "tok-123"})


def test_cfg_02_check_secrets_accepts_no_names() -> None:
    check_secrets((), {})


def test_cfg_03_check_secrets_rejects_missing_secret() -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(("CLAUDE_CODE_OAUTH_TOKEN",), {})
    err = excinfo.value
    assert str(err) == ("missing secret CLAUDE_CODE_OAUTH_TOKEN: export it from your secret store")
    assert err.name == "CLAUDE_CODE_OAUTH_TOKEN"


def test_cfg_04_check_secrets_rejects_empty_secret() -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(("CLAUDE_CODE_OAUTH_TOKEN",), {"CLAUDE_CODE_OAUTH_TOKEN": ""})
    assert str(excinfo.value) == (
        "missing secret CLAUDE_CODE_OAUTH_TOKEN: export it from your secret store"
    )


def test_cfg_05_check_secrets_names_first_missing_secret() -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(("SECRET_A", "SECRET_B"), {})
    assert excinfo.value.name == "SECRET_A"


def test_cfg_06_check_secrets_names_second_missing_secret() -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(("SECRET_A", "SECRET_B"), {"SECRET_A": "a-val"})
    assert excinfo.value.name == "SECRET_B"


def test_cfg_07_check_secrets_follows_names_order() -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(("SECRET_B", "SECRET_A"), {"SECRET_A": "", "SECRET_B": ""})
    assert excinfo.value.name == "SECRET_B"


def test_cfg_08_check_secrets_never_contains_a_value() -> None:
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(
            ("SECRET_A", "SECRET_B"),
            {"SECRET_A": "s3cr3t-value-0042", "SECRET_B": ""},
        )
    err = excinfo.value
    assert err.name == "SECRET_B"
    assert "s3cr3t-value-0042" not in str(err)
    assert "s3cr3t-value-0042" not in repr(err.args)


def test_cfg_09_check_secrets_accepts_single_space() -> None:
    check_secrets(("SECRET_A",), {"SECRET_A": " "})


def test_cfg_10_check_secrets_reads_environ_argument(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SECRET_A", "from-os")
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(("SECRET_A",), {})
    assert excinfo.value.name == "SECRET_A"


def test_cfg_11_check_secrets_accepts_read_only_mapping() -> None:
    environ = types.MappingProxyType({"SECRET_A": ""})
    with pytest.raises(MissingSecretError) as excinfo:
        check_secrets(("SECRET_A",), environ)
    assert excinfo.value.name == "SECRET_A"


def test_cfg_12_repo_root_is_absolute_repository_root() -> None:
    root = repo_root()
    assert root.is_absolute() is True
    assert (root / "pyproject.toml").is_file() is True
    assert (root / "src" / "bench" / "config.py").is_file() is True


def test_cfg_13_runs_root_uses_absolute_override() -> None:
    assert runs_root({"BENCH_RUNS_DIR": "/tmp/bench-runs-override"}) == Path(  # noqa: S108
        "/tmp/bench-runs-override"  # noqa: S108
    )


def test_cfg_14_runs_root_defaults_to_repository_runs() -> None:
    assert runs_root({}) == repo_root() / "runs"


def test_cfg_15_runs_root_falls_back_on_empty_override() -> None:
    assert runs_root({"BENCH_RUNS_DIR": ""}) == repo_root() / "runs"


def test_cfg_16_runs_root_returns_unresolved_override_without_creating_it(
    tmp_path: Path,
) -> None:
    override = tmp_path / "not-yet"
    assert runs_root({"BENCH_RUNS_DIR": str(override)}) == override
    assert override.exists() is False
    assert runs_root({"BENCH_RUNS_DIR": "rel/runs"}) == Path("rel/runs")


def test_cfg_17_catalog_root_uses_override_verbatim() -> None:
    assert catalog_root({"BENCH_CATALOG_DIR": "/tmp/bench-catalog-override"}) == Path(  # noqa: S108
        "/tmp/bench-catalog-override"  # noqa: S108
    )
    assert catalog_root({"BENCH_CATALOG_DIR": "rel/catalog"}) == Path("rel/catalog")


def test_cfg_18_catalog_root_defaults_to_repository_catalog() -> None:
    assert catalog_root({}) == repo_root() / "catalog"


def test_cfg_19_catalog_root_falls_back_and_ignores_runs_variable() -> None:
    assert catalog_root({"BENCH_CATALOG_DIR": ""}) == repo_root() / "catalog"
    assert catalog_root({"BENCH_RUNS_DIR": "/tmp/other"}) == repo_root() / "catalog"  # noqa: S108


def test_cfg_20_repo_root_raises_without_pyproject(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "pkg").mkdir()
    fake = tmp_path / "pkg" / "config.py"
    fake.write_text("", encoding="utf-8")
    monkeypatch.setattr(bench.config, "__file__", str(fake))
    with pytest.raises(ConfigError) as excinfo:
        repo_root()
    assert str(excinfo.value) == f"no pyproject.toml above {fake.resolve()}"
