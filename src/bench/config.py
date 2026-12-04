"""Host configuration: required secrets and repository asset paths."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from bench.errors import ConfigError, MissingSecretError


def repo_root() -> Path:
    """Return the repository root: the nearest ancestor of this file holding ``pyproject.toml``.

    The result is absolute (this file's path is resolved first). When no
    ancestor holds ``pyproject.toml``, raises ``ConfigError``
    ``no pyproject.toml above <path>``, where ``<path>`` is the resolved path
    of this file.
    """
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    raise ConfigError(f"no pyproject.toml above {here}")


def runs_root(environ: Mapping[str, str]) -> Path:
    """Return where Suites write their Runs.

    ``BENCH_RUNS_DIR`` when set and non-empty, otherwise ``repo_root() / "runs"``.
    An override is returned as ``Path(value)``, unresolved; nothing is created.
    """
    override = environ.get("BENCH_RUNS_DIR")
    if override:
        return Path(override)
    return repo_root() / "runs"


def catalog_root(environ: Mapping[str, str]) -> Path:
    """Return the catalog directory.

    ``BENCH_CATALOG_DIR`` when set and non-empty, otherwise ``repo_root() / "catalog"``.
    An override is returned as ``Path(value)``, unresolved; nothing is checked.
    """
    override = environ.get("BENCH_CATALOG_DIR")
    if override:
        return Path(override)
    return repo_root() / "catalog"


def check_secrets(names: Sequence[str], environ: Mapping[str, str]) -> None:
    """Raise ``MissingSecretError`` for the first name in ``names`` that is unset or empty.

    Never reads, returns, or logs a value.
    """
    for name in names:
        if not environ.get(name):
            raise MissingSecretError(name)
