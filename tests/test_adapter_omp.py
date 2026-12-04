"""Rows OMP-01 to OMP-29: the omp Adapter and the Adapter registry."""

from __future__ import annotations

from pathlib import Path

import pytest

from bench.adapters import default_adapters
from bench.adapters.omp import OmpAdapter
from bench.errors import AdapterError
from bench.model import HarnessContext, HarnessOutcome, Mount

F = Path(__file__).parent / "fixtures" / "omp"
SUCCESS = (F / "success.jsonl").read_text(encoding="utf-8")
API_ERROR = (F / "api-error.jsonl").read_text(encoding="utf-8")
NO_KEY = (F / "no-api-key.jsonl").read_text(encoding="utf-8")

SUCCESS_TEXT = (
    "Created `a.txt` containing `x` and a trailing newline (2 bytes). "
    "The write tool confirmed the write. I ran no separate check."
)
API_ERROR_MSG = (
    "Claude Code API error: API Error: 502 Bad Gateway. This is a server-side issue, "
    "usually temporary — try again in a moment. If it persists, check your inference "
    "gateway (127.0.0.1:36381)."
)
API_ERROR_FIRST_MSG = (
    "Claude Code API error: API Error: 502 Bad Gateway. This is a server-side issue, "
    "usually temporary — try again in a moment. If it persists, check your inference "
    "gateway (127.0.0.1:38429)."
)

CTX = HarnessContext(
    workdir="/work",
    home="/home/bench",
    proxy_url="http://proxy:8080",
    otlp_endpoint="http://collector:4318",
    ca_cert_path="/etc/bench/ca.pem",
    no_proxy=("127.0.0.1", "localhost", "collector"),
)
PROMPT = "Create a.txt containing x"


@pytest.fixture
def host(tmp_path: Path) -> tuple[Path, Path, Path]:
    store = tmp_path / "store"
    store.mkdir()
    (store / "omp-19.4.0").write_text("omp\n", encoding="utf-8")
    (store / "claude-2.1.312").write_text("claude\n", encoding="utf-8")
    home = tmp_path / "home"
    (home / ".omp" / "bin").mkdir(parents=True)
    (home / ".local" / "bin").mkdir(parents=True)
    (home / ".omp" / "agent" / "extensions" / "claude-code").mkdir(parents=True)
    (home / ".omp" / "bin" / "omp").symlink_to(store / "omp-19.4.0")
    (home / ".local" / "bin" / "claude").symlink_to(store / "claude-2.1.312")
    assets = tmp_path / "repo"
    (assets / "docker" / "harness").mkdir(parents=True)
    (assets / "docker" / "harness" / "omp-config.yml").write_text(
        "modelRoles: {}\n", encoding="utf-8"
    )
    return home, assets, store


def _adapter(home: Path, assets: Path) -> OmpAdapter:
    return OmpAdapter(home, assets)


def test_omp_01_default_adapters_lists_only_omp(tmp_path: Path) -> None:
    home, _assets, _store = tmp_path / "home", tmp_path / "repo", tmp_path / "store"
    assert sorted(default_adapters(home, _assets)) == ["omp"]


def test_omp_02_default_adapters_does_not_touch_filesystem(tmp_path: Path) -> None:
    result = default_adapters(tmp_path / "nohome", tmp_path / "norepo")["omp"]
    assert isinstance(result, OmpAdapter)
    assert result.name == "omp"


def test_omp_03_adapter_name(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).name == "omp"


def test_omp_04_adapter_required_secrets(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).required_secrets == ("CLAUDE_CODE_OAUTH_TOKEN",)


def test_omp_05_adapter_construction_touches_no_filesystem(tmp_path: Path) -> None:
    assert isinstance(OmpAdapter(tmp_path / "nohome", tmp_path / "norepo"), OmpAdapter)


def test_omp_06_invocation_builds_argv(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).invocation(PROMPT, CTX).argv == (
        "omp",
        "-p",
        "--mode",
        "json",
        "--no-session",
        "--no-title",
        "--approval-mode",
        "yolo",
        "--no-lsp",
        "Create a.txt containing x",
    )


def test_omp_07_invocation_keeps_prompt_as_one_element(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    argv = _adapter(home, assets).invocation('say "hi"; echo $HOME\nthen  stop', CTX).argv
    assert argv[-1] == 'say "hi"; echo $HOME\nthen  stop'
    assert len(argv) == 10


def test_omp_08_invocation_sets_exact_environment(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    env = dict(_adapter(home, assets).invocation(PROMPT, CTX).env)
    assert env == {
        "HTTPS_PROXY": "http://proxy:8080",
        "HTTP_PROXY": "http://proxy:8080",
        "NO_PROXY": "127.0.0.1,localhost,collector",
        "SSL_CERT_FILE": "/etc/bench/ca.pem",
        "NODE_EXTRA_CA_CERTS": "/etc/bench/ca.pem",
        "HOME": "/home/bench",
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4318",
        "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
        "OTEL_SERVICE_NAME": "omp",
    }


def test_omp_09_invocation_takes_every_value_from_context(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    context = HarnessContext(
        workdir="/w",
        home="/home/other",
        proxy_url="http://p:3128",
        otlp_endpoint="http://c:4318",
        ca_cert_path="/ca.pem",
        no_proxy=("127.0.0.1", "localhost"),
    )
    invocation = _adapter(home, assets).invocation(PROMPT, context)
    env = dict(invocation.env)
    assert env["NO_PROXY"] == "127.0.0.1,localhost"
    assert env["HTTPS_PROXY"] == env["HTTP_PROXY"] == "http://p:3128"
    assert env["HOME"] == "/home/other"
    assert env["SSL_CERT_FILE"] == env["NODE_EXTRA_CA_CERTS"] == "/ca.pem"
    assert env["OTEL_EXPORTER_OTLP_ENDPOINT"] == "http://c:4318"
    assert invocation.mounts[2].target == "/home/other/.omp/agent/extensions/claude-code"
    assert invocation.mounts[3].target == "/home/other/.omp/agent/config.yml"


def test_omp_10_invocation_passes_secret_by_name_only(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    invocation = _adapter(home, assets).invocation(PROMPT, CTX)
    assert invocation.secret_names == ("CLAUDE_CODE_OAUTH_TOKEN",)
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in invocation.env
    assert "PI_CLAUDE_CODE_COMMAND" not in invocation.env


def test_omp_11_invocation_mounts_four_read_only_assets(
    host: tuple[Path, Path, Path],
    tmp_path: Path,
) -> None:
    home, assets, store = host
    assert _adapter(home, assets).invocation(PROMPT, CTX).mounts == (
        Mount(source=(store / "omp-19.4.0").resolve(), target="/usr/local/bin/omp"),
        Mount(source=(store / "claude-2.1.312").resolve(), target="/usr/local/bin/claude"),
        Mount(
            source=home / ".omp" / "agent" / "extensions" / "claude-code",
            target="/home/bench/.omp/agent/extensions/claude-code",
        ),
        Mount(
            source=assets / "docker" / "harness" / "omp-config.yml",
            target="/home/bench/.omp/agent/config.yml",
        ),
    )


def test_omp_12_invocation_reports_missing_omp_binary(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    (home / ".omp" / "bin" / "omp").unlink()
    with pytest.raises(AdapterError) as excinfo:
        _adapter(home, assets).invocation(PROMPT, CTX)
    assert str(excinfo.value) == f"omp: missing host asset {home / '.omp' / 'bin' / 'omp'}"


def test_omp_13_invocation_reports_missing_claude_binary(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    (home / ".local" / "bin" / "claude").unlink()
    with pytest.raises(AdapterError) as excinfo:
        _adapter(home, assets).invocation(PROMPT, CTX)
    assert str(excinfo.value) == (f"omp: missing host asset {home / '.local' / 'bin' / 'claude'}")


def test_omp_14_invocation_reports_missing_extension(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    (home / ".omp" / "agent" / "extensions" / "claude-code").rmdir()
    with pytest.raises(AdapterError) as excinfo:
        _adapter(home, assets).invocation(PROMPT, CTX)
    assert str(excinfo.value) == (
        f"omp: missing host asset {home / '.omp' / 'agent' / 'extensions' / 'claude-code'}"
    )


def test_omp_15_invocation_reports_missing_config(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    (assets / "docker" / "harness" / "omp-config.yml").unlink()
    with pytest.raises(AdapterError) as excinfo:
        _adapter(home, assets).invocation(PROMPT, CTX)
    assert str(excinfo.value) == (
        f"omp: missing host asset {assets / 'docker' / 'harness' / 'omp-config.yml'}"
    )


def test_omp_16_invocation_reports_dangling_binary_symlink(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, store = host
    (store / "omp-19.4.0").unlink()
    with pytest.raises(AdapterError) as excinfo:
        _adapter(home, assets).invocation(PROMPT, CTX)
    assert str(excinfo.value) == f"omp: missing host asset {home / '.omp' / 'bin' / 'omp'}"


def test_omp_17_invocation_reports_first_missing_asset(tmp_path: Path) -> None:
    with pytest.raises(AdapterError) as excinfo:
        OmpAdapter(tmp_path / "nohome", tmp_path / "norepo").invocation(PROMPT, CTX)
    assert str(excinfo.value) == (
        f"omp: missing host asset {tmp_path / 'nohome' / '.omp' / 'bin' / 'omp'}"
    )


def test_omp_18_outcome_reads_success(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).outcome(0, SUCCESS) == HarnessOutcome(
        exit_code=0,
        completed=True,
        final_text=SUCCESS_TEXT,
        error=None,
    )


def test_omp_19_outcome_reads_api_error(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).outcome(0, API_ERROR) == HarnessOutcome(
        exit_code=0,
        completed=False,
        final_text="",
        error=API_ERROR_MSG,
    )


def test_omp_20_outcome_reports_no_agent_end(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).outcome(1, NO_KEY) == HarnessOutcome(
        exit_code=1,
        completed=False,
        final_text="",
        error="no agent_end event",
    )


def test_omp_21_outcome_reports_no_agent_end_for_empty_stdout(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).outcome(0, "") == HarnessOutcome(
        exit_code=0,
        completed=False,
        final_text="",
        error="no agent_end event",
    )


def test_omp_22_outcome_skips_non_json_lines(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).outcome(2, "Error: boom\nnot json either\n") == HarnessOutcome(
        exit_code=2,
        completed=False,
        final_text="",
        error="no agent_end event",
    )


def test_omp_23_outcome_skips_noise_around_success(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    stdout = 'warning: noise\n[1, 2]\n"str"\n\n' + SUCCESS + "trailing garbage\n"
    assert _adapter(home, assets).outcome(0, stdout) == HarnessOutcome(
        exit_code=0,
        completed=True,
        final_text=SUCCESS_TEXT,
        error=None,
    )


def test_omp_24_outcome_requires_zero_exit_for_completion(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    assert _adapter(home, assets).outcome(1, SUCCESS) == HarnessOutcome(
        exit_code=1,
        completed=False,
        final_text=SUCCESS_TEXT,
        error=None,
    )


def test_omp_25_outcome_reads_only_last_agent_end(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    adapter = _adapter(home, assets)
    assert adapter.outcome(0, SUCCESS + API_ERROR) == HarnessOutcome(
        exit_code=0,
        completed=False,
        final_text="",
        error=API_ERROR_MSG,
    )
    assert adapter.outcome(0, API_ERROR + SUCCESS) == HarnessOutcome(
        exit_code=0,
        completed=True,
        final_text=SUCCESS_TEXT,
        error=None,
    )


def test_omp_26_outcome_reads_first_agent_end_when_last(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    stdout = "".join(API_ERROR.splitlines(keepends=True)[:12])
    assert _adapter(home, assets).outcome(0, stdout) == HarnessOutcome(
        exit_code=0,
        completed=False,
        final_text="",
        error=API_ERROR_FIRST_MSG,
    )


def test_omp_27_outcome_requires_terminal_agent_end(host: tuple[Path, Path, Path]) -> None:
    home, assets, _store = host
    stdout = (
        '{"type":"agent_end","isTerminal":false,"messages":[{"role":"assistant",'
        '"stopReason":"stop","content":[{"type":"text","text":"partial"}]}]}\n'
    )
    assert _adapter(home, assets).outcome(0, stdout) == HarnessOutcome(
        exit_code=0,
        completed=False,
        final_text="partial",
        error=None,
    )


def test_omp_28_outcome_joins_text_parts_of_last_assistant(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    stdout = (
        '{"type":"agent_end","isTerminal":true,"messages":['
        '{"role":"user","content":[{"type":"text","text":"q"}]},'
        '{"role":"assistant","stopReason":"stop","content":['
        '{"type":"text","text":"a"},{"type":"toolCall","id":"t1","name":"write",'
        '"arguments":{}},{"type":"text","text":"b"}]},'
        '{"role":"toolResult","content":[{"type":"text","text":"ok"}]}]}\n'
    )
    assert _adapter(home, assets).outcome(0, stdout) == HarnessOutcome(
        exit_code=0,
        completed=True,
        final_text="a\nb",
        error=None,
    )


def test_omp_29_outcome_handles_agent_end_without_assistant(
    host: tuple[Path, Path, Path],
) -> None:
    home, assets, _store = host
    stdout = '{"type":"agent_end","isTerminal":true,"messages":[]}\n'
    assert _adapter(home, assets).outcome(0, stdout) == HarnessOutcome(
        exit_code=0,
        completed=False,
        final_text="",
        error=None,
    )
