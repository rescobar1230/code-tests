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

from pathlib import Path

from bench.model import ProbeSpec

DEFAULT_CAP_SECONDS = 600
MAX_CAP_SECONDS = 600
DEFAULT_CHECK = "bash check.sh"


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
      (``<path>`` is ``<catalog_dir>/probes/<probe_id>``) raised an
      ``OSError`` other than ``FileNotFoundError`` or ``NotADirectoryError``
      (for example ``Permission denied`` when a parent directory is not
      searchable); the same message, with ``<path>`` being
      ``<catalog_dir>/probes/<probe_id>/fixture`` or ``.../check``, replaces
      the ``missing fixture/ directory`` and ``missing check/ directory``
      checks below when their ``stat`` raises such an error;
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
    raise NotImplementedError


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
    raise NotImplementedError
