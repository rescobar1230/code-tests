"""Probe catalog loader.

A Probe lives at ``<catalog>/probes/<id>/`` and holds ``probe.toml``, a
``fixture/`` directory (the repository the Harness edits), and a ``check/``
directory (the Check, run with the worktree mounted read-only at ``/work``).

``probe.toml`` keys: ``id`` (string, must equal the directory name),
``prompt`` (non-empty string), ``cap_seconds`` (integer 1-600, default 600),
``check`` (non-empty string, default ``"bash check.sh"``). Unknown keys are an
error.
"""

from __future__ import annotations

import stat
import tomllib
from pathlib import Path

from bench.errors import CatalogError
from bench.model import ProbeSpec

DEFAULT_CAP_SECONDS = 600
MAX_CAP_SECONDS = 600
DEFAULT_CHECK = "bash check.sh"

_KNOWN_KEYS = frozenset({"id", "prompt", "cap_seconds", "check"})
_NON_COMPONENT_IDS = frozenset({"", ".", ".."})


def _reason(exc: OSError) -> str:
    """Return the operating-system message for ``exc``."""
    return exc.strerror or str(exc)


def _require_directory(path: Path, prefix: str, missing: str) -> None:
    """Raise ``CatalogError`` unless ``stat`` of ``path`` reports a directory."""
    try:
        mode = path.stat().st_mode
    except FileNotFoundError, NotADirectoryError:
        raise CatalogError(missing) from None
    except OSError as exc:
        raise CatalogError(f"{prefix}{path}: cannot read: {_reason(exc)}") from exc
    if not stat.S_ISDIR(mode):
        raise CatalogError(missing)


def load_probe(catalog_dir: Path, probe_id: str) -> ProbeSpec:
    """Load one Probe, raising ``CatalogError`` naming the Probe and the problem.

    ``fixture_dir`` and ``check_dir`` are absolute: ``catalog_dir.resolve()``
    joined with ``probes/<probe_id>/fixture`` and ``probes/<probe_id>/check``.
    ``prompt`` and ``check_command`` are returned verbatim.

    Every ``CatalogError`` message starts ``probe <probe_id>: `` with the id
    inserted verbatim (plain ``str``, never ``repr``), and the problem is one
    of (first failing check wins, in this order):

    - ``not found under <catalog_dir / "probes">``: the Probe directory is
      absent or not a directory, or ``probe_id`` is not a single path
      component (``""``, ``"."``, ``".."``, or containing ``/`` or NUL); the
      path is rendered with ``str()``;
    - ``<path>: cannot read: <reason>``: ``stat`` of the Probe directory
      (``<path>`` is ``<catalog_dir>/probes/<probe_id>``), ``fixture/``, or
      ``check/`` raised an ``OSError`` other than ``FileNotFoundError`` or
      ``NotADirectoryError`` (for example ``Permission denied`` when a parent
      directory is not searchable); each is checked at its place in this list;
    - ``missing probe.toml``: ``stat`` of ``probe.toml`` raised
      ``FileNotFoundError`` or ``NotADirectoryError``;
    - ``cannot read probe.toml: <reason>``: ``stat``, opening, or reading the
      file raised any other ``OSError``; ``<reason>`` is the error's
      ``strerror`` (for example ``Permission denied``);
    - ``probe.toml is not UTF-8``: the bytes do not decode as UTF-8;
    - ``invalid probe.toml: <tomllib detail>``: the file is not valid TOML;
    - ``unknown key <key>``: the first unknown key in sorted order;
    - ``id must equal the directory name``: ``id`` is absent, not a string, or
      differs from ``probe_id``;
    - ``prompt must be a non-empty string``: absent, not a string, or ``""``;
    - ``cap_seconds must be an integer from 1 to 600``: not an integer (a TOML
      boolean, float, or string is rejected) or outside 1 to 600;
    - ``check must be a non-empty string``: not a string, or ``""``;
    - ``missing fixture/ directory``: absent or not a directory;
    - ``missing check/ directory``: absent or not a directory.

    Existence is decided by ``stat``, never by ``Path.is_dir`` or
    ``Path.exists`` (which report an unreadable path as absent).
    """
    prefix = f"probe {probe_id}: "
    probes_root = catalog_dir / "probes"
    if probe_id in _NON_COMPONENT_IDS or "/" in probe_id or "\x00" in probe_id:
        raise CatalogError(f"{prefix}not found under {probes_root}")
    probe_dir = probes_root / probe_id
    try:
        probe_mode = probe_dir.stat().st_mode
    except FileNotFoundError, NotADirectoryError:
        raise CatalogError(f"{prefix}not found under {probes_root}") from None
    except OSError as exc:
        raise CatalogError(f"{prefix}{probe_dir}: cannot read: {_reason(exc)}") from exc
    if not stat.S_ISDIR(probe_mode):
        raise CatalogError(f"{prefix}not found under {probes_root}")

    toml_path = probe_dir / "probe.toml"
    try:
        toml_path.stat()
    except FileNotFoundError, NotADirectoryError:
        raise CatalogError(f"{prefix}missing probe.toml") from None
    except OSError as exc:
        raise CatalogError(f"{prefix}cannot read probe.toml: {_reason(exc)}") from exc

    try:
        raw = toml_path.read_bytes()
    except OSError as exc:
        raise CatalogError(f"{prefix}cannot read probe.toml: {_reason(exc)}") from exc

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CatalogError(f"{prefix}probe.toml is not UTF-8") from exc

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise CatalogError(f"{prefix}invalid probe.toml: {exc}") from exc

    unknown = sorted(set(data) - _KNOWN_KEYS)
    if unknown:
        raise CatalogError(f"{prefix}unknown key {unknown[0]}")

    raw_id = data.get("id")
    if not isinstance(raw_id, str) or raw_id != probe_id:
        raise CatalogError(f"{prefix}id must equal the directory name")

    prompt = data.get("prompt")
    if not isinstance(prompt, str) or not prompt:
        raise CatalogError(f"{prefix}prompt must be a non-empty string")

    cap_seconds = data.get("cap_seconds", DEFAULT_CAP_SECONDS)
    if (
        isinstance(cap_seconds, bool)
        or not isinstance(cap_seconds, int)
        or not 1 <= cap_seconds <= MAX_CAP_SECONDS
    ):
        raise CatalogError(f"{prefix}cap_seconds must be an integer from 1 to {MAX_CAP_SECONDS}")

    check_command = data.get("check", DEFAULT_CHECK)
    if not isinstance(check_command, str) or not check_command:
        raise CatalogError(f"{prefix}check must be a non-empty string")

    resolved_probe = catalog_dir.resolve() / "probes" / probe_id
    fixture_dir = resolved_probe / "fixture"
    _require_directory(fixture_dir, prefix, f"{prefix}missing fixture/ directory")
    check_dir = resolved_probe / "check"
    _require_directory(check_dir, prefix, f"{prefix}missing check/ directory")

    return ProbeSpec(
        id=probe_id,
        prompt=prompt,
        cap_seconds=cap_seconds,
        fixture_dir=fixture_dir,
        check_dir=check_dir,
        check_command=check_command,
    )


def list_probes(catalog_dir: Path) -> tuple[ProbeSpec, ...]:
    """Load every Probe under ``<catalog_dir>/probes``, sorted by id.

    Each subdirectory of ``probes`` is one Probe, loaded with ``load_probe``
    in sorted name order; entries that are not directories are ignored. A
    missing ``probes`` directory, or a ``probes`` that is not a directory,
    yields an empty tuple. The first invalid Probe, in that order, raises its
    ``CatalogError``.

    When ``stat`` of ``probes`` or of an entry, or listing ``probes``, raises
    an ``OSError`` other than ``FileNotFoundError`` or ``NotADirectoryError``,
    raises ``CatalogError`` ``<path>: cannot read: <reason>``, where
    ``<path>`` is the path that failed and ``<reason>`` the error's
    ``strerror``.
    """
    probes_root = catalog_dir / "probes"
    try:
        probes_mode = probes_root.stat().st_mode
    except FileNotFoundError, NotADirectoryError:
        return ()
    except OSError as exc:
        raise CatalogError(f"{probes_root}: cannot read: {_reason(exc)}") from exc
    if not stat.S_ISDIR(probes_mode):
        return ()
    try:
        entries = list(probes_root.iterdir())
    except OSError as exc:
        raise CatalogError(f"{probes_root}: cannot read: {_reason(exc)}") from exc
    probe_ids: list[str] = []
    for entry in entries:
        try:
            entry_mode = entry.stat().st_mode
        except FileNotFoundError, NotADirectoryError:
            continue
        except OSError as exc:
            raise CatalogError(f"{entry}: cannot read: {_reason(exc)}") from exc
        if stat.S_ISDIR(entry_mode):
            probe_ids.append(entry.name)
    return tuple(load_probe(catalog_dir, probe_id) for probe_id in sorted(probe_ids))
