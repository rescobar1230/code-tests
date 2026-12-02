"""Shared pytest fixtures and the Docker gate.

Unit 01 writes this file in full; it is a test helper, not a stub.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from bench.config import repo_root
from bench.sandbox import ensure_harness_image

FIXTURES = Path(__file__).parent / "fixtures"
TEST_CATALOG = FIXTURES / "catalog"
BAD_CATALOG = FIXTURES / "catalog-bad"
FIXED_START = datetime(2026, 12, 1, 18, 0, 0, tzinfo=UTC)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip ``docker``-marked tests unless ``BENCH_DOCKER_TESTS=1``."""
    if os.environ.get("BENCH_DOCKER_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="set BENCH_DOCKER_TESTS=1 to run Docker tests")
    for item in items:
        if "docker" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def harness_image() -> None:
    """Build ``bench-harness:s1`` once per session when absent."""
    ensure_harness_image(repo_root())


@pytest.fixture
def runs_dir(tmp_path: Path) -> Path:
    """Return an empty directory for Suite output."""
    path = tmp_path / "runs"
    path.mkdir()
    return path


@pytest.fixture
def clock() -> Iterator[Callable[[], datetime]]:
    """Return a clock starting at ``FIXED_START`` and advancing one second per call."""
    state = {"now": FIXED_START}

    def tick() -> datetime:
        current = state["now"]
        state["now"] = current + timedelta(seconds=1)
        return current

    yield tick
