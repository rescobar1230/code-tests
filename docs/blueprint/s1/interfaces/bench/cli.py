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

    The parser's ``prog`` is ``bench``; its help goes to ``out`` and its usage
    errors to ``err``. ``main`` never raises ``SystemExit``: it returns the
    parser's exit status (0 after ``--help``, 2 on a usage error). ``--probe``
    may repeat; ids keep command-line order and a repeated id runs once.
    ``bench run`` then does, in this order, so the first failing step decides
    the message and nothing is created on disk before step 5:

    1. Pick ``adapters[--harness]``; an unknown name raises ``ConfigError``
       ``unknown harness <name> (available: <names sorted, joined by ", ">)``.
    2. Load the Probes from ``catalog_root(environ)``: ``--probes`` uses
       ``list_probes`` and raises ``CatalogError``
       ``no probes in <catalog_dir>/probes`` when it is empty; ``--probe``
       uses ``load_probe`` per id.
    3. ``check_secrets(adapter.required_secrets, environ)``.
    4. ``suite_id = new_suite_id(now())``, the first call of ``now``; then
       ``plan_suite(suite_id, probes, runs_root(environ))``.
    5. For each RunSpec in order: write ``bench: <run_id> started`` to ``err``,
       call ``run_suite(suite_id, (spec,), adapter, environ, repo_root(), now)``,
       write ``bench: <run_id> <verdict>`` to ``err``. Then
       ``write_suite_report(SuiteResult(suite_id, <all records>),
       runs_root(environ) / suite_id)``.
    6. Write ``render_suite(result)``, then ``report: <path>`` and a newline,
       to ``out``, where ``<path>`` is ``str()`` of the written report path.

    ``out`` is flushed before returning. An ``OSError`` writing or flushing
    ``out`` becomes ``BenchError`` ``cannot write to stdout: <strerror>`` and
    exits 1, overriding any other exit code. This holds whatever ``out``'s
    buffering, including help and usage text the parser writes to ``out``
    (``argparse`` drops an ``OSError`` raised while it prints, so ``main``
    records the first one itself). A write failure on ``err`` is out of scope
    for Slice 1: no exit code or output is fixed for it.
    """
    raise NotImplementedError


def entry() -> None:
    """Console-script entry.

    Calls ``sys.exit(main(sys.argv[1:], os.environ, sys.stdout, sys.stderr))``.

    First reconfigures ``sys.stdout`` and ``sys.stderr`` to
    ``encoding="utf-8", errors="surrogateescape"``, so output is UTF-8 under any
    locale and undecodable argv bytes are written back unchanged. When ``main``
    returns 1 after a stdout write failure, ``os.devnull`` is ``dup2``-ed over
    stdout's descriptor so the interpreter's shutdown flush prints nothing.
    """
    raise NotImplementedError
