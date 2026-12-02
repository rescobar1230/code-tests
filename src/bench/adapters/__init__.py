"""Adapter registry."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from bench.adapters.omp import OmpAdapter
from bench.model import Adapter


def default_adapters(host_home: Path, assets_dir: Path) -> Mapping[str, Adapter]:
    """Return every built-in Adapter keyed by its name; Slice 1 has only ``omp``.

    The mapping is exactly ``{"omp": OmpAdapter(host_home, assets_dir)}``.
    Touches no filesystem, so it never raises for missing host assets.
    """
    return {"omp": OmpAdapter(host_home, assets_dir)}
