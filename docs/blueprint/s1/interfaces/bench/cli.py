"""The ``bench`` command line; the composition root.

Usage::

    bench run (--probes | --probe ID [--probe ID ...]) [--harness NAME]

``--harness`` defaults to ``omp``. On success ``run`` writes the Suite report,
prints it to stdout followed by a line ``report: <path>``, and exits 0 whatever
the Runs' verdicts. A ``BenchError`` prints ``bench: <message>`` to stderr and
exits 1. Usage errors exit 2 (``argparse``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import TextIO

from bench.model import Adapter


def main(
    argv: Sequence[str],
    environ: Mapping[str, str],
    out: TextIO,
    err: TextIO,
    adapters: Mapping[str, Adapter] | None = None,
    now: Callable[[], datetime] | None = None,
) -> int:
    """Run the CLI and return the exit code.

    ``adapters`` defaults to ``default_adapters(Path.home(), repo_root())``;
    ``now`` defaults to the current UTC time.
    """
    raise NotImplementedError


def entry() -> None:
    """Console-script entry.

    Calls ``sys.exit(main(sys.argv[1:], os.environ, sys.stdout, sys.stderr))``.
    """
    raise NotImplementedError
