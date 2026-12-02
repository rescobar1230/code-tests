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

import tomllib
from pathlib import Path

from bench.errors import CatalogError
from bench.model import ProbeSpec

DEFAULT_CAP_SECONDS = 600
MAX_CAP_SECONDS = 600
DEFAULT_CHECK = "bash check.sh"

_KNOWN_KEYS = frozenset({"id", "prompt", "cap_seconds", "check"})
_NON_COMPONENT_IDS = frozenset({"", ".", ".."})


def load_probe(catalog_dir: Path, probe_id: str) -> ProbeSpec:
    """Load one Probe, raising ``CatalogError`` naming the Probe and the problem.

    ``fixture_dir`` and ``check_dir`` are absolute: ``catalog_dir.resolve()``
    joined with ``probes/<probe_id>/fixture`` and ``probes/<probe_id>/check``.
    ``prompt`` and ``check_command`` are returned verbatim.

    Every ``CatalogError`` message starts ``probe <probe_id>: `` with the id
    inserted verbatim (plain ``str``, never ``repr``), and the problem is one
    of (first failing check wins, in this order):

    - ``not found under <catalog_dir / "probes">``: the Probe directory is
      absent, or ``probe_id`` is not a single path component (``""``, ``"."``,
      ``".."``, or containing ``/`` or NUL); the path is rendered with ``str()``;
    - ``missing probe.toml``;
    - ``cannot read probe.toml: <reason>``: opening or reading the file raised
      ``OSError``; ``<reason>`` is the error's ``strerror`` (for example
      ``Permission denied``);
    - ``probe.toml is not UTF-8``: the bytes do not decode as UTF-8;
    - ``invalid probe.toml: <tomllib detail>``: the file is not valid TOML;
    - ``unknown key <key>``: the first unknown key in sorted order;
    - ``id must equal the directory name``: ``id`` is absent, not a string, or
      differs from ``probe_id``;
    - ``prompt must be a non-empty string``: absent, not a string, or ``""``;
    - ``cap_seconds must be an integer from 1 to 600``: not an integer (a TOML
      boolean, float, or string is rejected) or outside 1 to 600;
    - ``check must be a non-empty string``: not a string, or ``""``;
    - ``missing fixture/ directory``;
    - ``missing check/ directory``.
    """
    prefix = f"probe {probe_id}: "
    probes_root = catalog_dir / "probes"
    if (
        probe_id in _NON_COMPONENT_IDS
        or "/" in probe_id
        or "\x00" in probe_id
        or not (probes_root / probe_id).is_dir()
    ):
        raise CatalogError(f"{prefix}not found under {probes_root}")

    toml_path = probes_root / probe_id / "probe.toml"
    if not toml_path.exists():
        raise CatalogError(f"{prefix}missing probe.toml")

    try:
        raw = toml_path.read_bytes()
    except OSError as exc:
        raise CatalogError(f"{prefix}cannot read probe.toml: {exc.strerror}") from exc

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
    if not fixture_dir.is_dir():
        raise CatalogError(f"{prefix}missing fixture/ directory")

    check_dir = resolved_probe / "check"
    if not check_dir.is_dir():
        raise CatalogError(f"{prefix}missing check/ directory")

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
    missing ``probes`` directory yields an empty tuple. The first invalid
    Probe, in that order, raises its ``CatalogError``.
    """
    probes_root = catalog_dir / "probes"
    if not probes_root.is_dir():
        return ()
    probe_ids = sorted(entry.name for entry in probes_root.iterdir() if entry.is_dir())
    return tuple(load_probe(catalog_dir, probe_id) for probe_id in probe_ids)
