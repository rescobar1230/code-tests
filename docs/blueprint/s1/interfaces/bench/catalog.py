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
    """Load one Probe, raising ``CatalogError`` naming the Probe and the problem."""
    raise NotImplementedError


def list_probes(catalog_dir: Path) -> tuple[ProbeSpec, ...]:
    """Load every Probe under ``<catalog_dir>/probes``, sorted by id.

    A missing ``probes`` directory yields an empty tuple. Any invalid Probe
    raises ``CatalogError``.
    """
    raise NotImplementedError
