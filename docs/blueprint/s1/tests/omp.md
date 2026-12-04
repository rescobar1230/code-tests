# Test table: omp (`OMP-*`)

Seam: `bench.adapters.default_adapters` and `bench.adapters.omp.OmpAdapter` (`interfaces/bench/adapters/__init__.py`, `interfaces/bench/adapters/omp.py`). Story 36. Tests live in `tests/test_adapter_omp.py`. No row needs Docker, a model, a credential, or the real `~/.omp`.

## Shared setup

- `F` is `tests/fixtures/omp/`; `SUCCESS`, `API_ERROR`, `NO_KEY` are the text of `F/success.jsonl`, `F/api-error.jsonl`, `F/no-api-key.jsonl` read as UTF-8.
- `CTX = HarnessContext(workdir="/work", home="/home/bench", proxy_url="http://proxy:8080", otlp_endpoint="http://collector:4318", ca_cert_path="/etc/bench/ca.pem", no_proxy=("127.0.0.1", "localhost", "collector"))`.
- `HOST` is a fake host built in `tmp_path`:
  - `tmp_path/"store"/"omp-19.4.0"` and `tmp_path/"store"/"claude-2.1.312"`: regular files;
  - `H = tmp_path/"home"`; `H/".omp"/"bin"/"omp"` symlink to `tmp_path/"store"/"omp-19.4.0"`; `H/".local"/"bin"/"claude"` symlink to `tmp_path/"store"/"claude-2.1.312"`; `H/".omp"/"agent"/"extensions"/"claude-code"` a directory;
  - `A = tmp_path/"repo"`; `A/"docker"/"harness"/"omp-config.yml"` a regular file.
- `ADAPTER = OmpAdapter(H, A)`.
- `PROMPT = "Create a.txt containing x"`.

Fixture values were read with these jq commands, run from `docs/blueprint/s1/fixtures/tests/fixtures/omp/`:

- **last agent_end**: `jq -c 'select(.type=="agent_end") | [.isTerminal, .messages[-1].role, .messages[-1].stopReason, .messages[-1].errorMessage, (.messages[-1].content | map(select(.type=="text").text) | join("\n"))]' <file> | tail -1`
- **event types**: `jq -r .type <file> | sort | uniq -c`

Results:

- `success.jsonl`: one `agent_end`; `[true, "assistant", "stop", null, "Created \`a.txt\` containing \`x\` and a trailing newline (2 bytes). The write tool confirmed the write. I ran no separate check."]`. Its `messages` roles are `user, assistant, toolResult, assistant`.
- `api-error.jsonl`: 11 `agent_end` events; the first ten have `isTerminal` false; the last is `[true, "assistant", "error", "Claude Code API error: API Error: 502 Bad Gateway. This is a server-side issue, usually temporary — try again in a moment. If it persists, check your inference gateway (127.0.0.1:36381).", ""]`. Its last line is `auto_retry_end`, after the last `agent_end`.
- `no-api-key.jsonl`: one `session` event; no `agent_end`.

`SUCCESS_TEXT` below is the success string above, `API_ERROR_MSG` the api-error string above.

## Rows

| Id | Function | Input (literal) | Expected (literal) | Source |
|---|---|---|---|---|
| OMP-01 | `default_adapters` | `sorted(default_adapters(H, A))` | `["omp"]` | `adapters/__init__.py` docstring "Slice 1 has only `omp`"; Story 36 |
| OMP-02 | `default_adapters` | `default_adapters(tmp_path / "nohome", tmp_path / "norepo")["omp"]` | no exception; `isinstance(result, OmpAdapter)`; `result.name == "omp"` | `adapters/__init__.py` docstring "Touches no filesystem, so it never raises for missing host assets" |
| OMP-03 | `OmpAdapter.name` | `ADAPTER.name` | `"omp"` | `omp.py` docstring "Return `\"omp\"`" |
| OMP-04 | `OmpAdapter.required_secrets` | `ADAPTER.required_secrets` | `("CLAUDE_CODE_OAUTH_TOKEN",)` | `omp.py` docstring "Return `(OAUTH_SECRET,)`"; `OAUTH_SECRET` constant; materials credentials manifest |
| OMP-05 | `OmpAdapter.__init__` | `OmpAdapter(tmp_path / "nohome", tmp_path / "norepo")` | no exception | `omp.py` `__init__` docstring "Touches no filesystem" |
| OMP-06 | `OmpAdapter.invocation` | `ADAPTER.invocation(PROMPT, CTX).argv` | `("omp", "-p", "--mode", "json", "--no-session", "--no-title", "--approval-mode", "yolo", "--no-lsp", "Create a.txt containing x")` | `invocation` docstring "`argv` is `(\"omp\", *OMP_FLAGS, prompt)`"; `OMP_FLAGS` constant |
| OMP-07 | `OmpAdapter.invocation` | `ADAPTER.invocation("say \"hi\"; echo $HOME\nthen  stop", CTX).argv[-1]` and `len(...argv)` | `"say \"hi\"; echo $HOME\nthen  stop"`; `10` | `invocation` docstring "the prompt is one element, never split or quoted" |
| OMP-08 | `OmpAdapter.invocation` | `dict(ADAPTER.invocation(PROMPT, CTX).env)` | `{"HTTPS_PROXY": "http://proxy:8080", "HTTP_PROXY": "http://proxy:8080", "NO_PROXY": "127.0.0.1,localhost,collector", "SSL_CERT_FILE": "/etc/bench/ca.pem", "NODE_EXTRA_CA_CERTS": "/etc/bench/ca.pem", "HOME": "/home/bench", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4318", "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf", "OTEL_SERVICE_NAME": "omp"}` | `invocation` docstring env list ("exactly these nine entries"); `OTEL_PROTOCOL`, `OTEL_SERVICE_NAME` constants |
| OMP-09 | `OmpAdapter.invocation` | `ADAPTER.invocation(PROMPT, HarnessContext(workdir="/w", home="/home/other", proxy_url="http://p:3128", otlp_endpoint="http://c:4318", ca_cert_path="/ca.pem", no_proxy=("127.0.0.1", "localhost")))` | `env["NO_PROXY"] == "127.0.0.1,localhost"`; `env["HTTPS_PROXY"] == env["HTTP_PROXY"] == "http://p:3128"`; `env["HOME"] == "/home/other"`; `env["SSL_CERT_FILE"] == env["NODE_EXTRA_CA_CERTS"] == "/ca.pem"`; `env["OTEL_EXPORTER_OTLP_ENDPOINT"] == "http://c:4318"`; `mounts[2].target == "/home/other/.omp/agent/extensions/claude-code"`; `mounts[3].target == "/home/other/.omp/agent/config.yml"` | `invocation` docstring: every value taken from `context`; `NO_PROXY` is `",".join(context.no_proxy)` |
| OMP-10 | `OmpAdapter.invocation` | `inv = ADAPTER.invocation(PROMPT, CTX)` | `inv.secret_names == ("CLAUDE_CODE_OAUTH_TOKEN",)`; `"CLAUDE_CODE_OAUTH_TOKEN" not in inv.env`; `"PI_CLAUDE_CODE_COMMAND" not in inv.env` | `invocation` docstring "`secret_names` is `(OAUTH_SECRET,)`", "`PI_CLAUDE_CODE_COMMAND` is not set"; `HarnessInvocation` docstring "`env` holds non-secret variables only" |
| OMP-11 | `OmpAdapter.invocation` | `ADAPTER.invocation(PROMPT, CTX).mounts` | `(Mount(source=(tmp_path/"store"/"omp-19.4.0").resolve(), target="/usr/local/bin/omp", read_only=True), Mount(source=(tmp_path/"store"/"claude-2.1.312").resolve(), target="/usr/local/bin/claude", read_only=True), Mount(source=H/".omp"/"agent"/"extensions"/"claude-code", target="/home/bench/.omp/agent/extensions/claude-code", read_only=True), Mount(source=A/"docker"/"harness"/"omp-config.yml", target="/home/bench/.omp/agent/config.yml", read_only=True))` | `invocation` docstring "`mounts` is exactly these four, in this order, all read-only"; `__init__` docstring "symlinks resolved"; materials "Harness binaries" table |
| OMP-12 | `OmpAdapter.invocation` | `HOST` with `H/".omp"/"bin"/"omp"` removed; `ADAPTER.invocation(PROMPT, CTX)` | raises `AdapterError`; `str(exc) == f"omp: missing host asset {H/'.omp'/'bin'/'omp'}"` | `invocation` docstring "Raises `AdapterError` naming the first host asset ... `omp: missing host asset {path}`"; materials "A missing path raises `AdapterError` naming it" |
| OMP-13 | `OmpAdapter.invocation` | `HOST` with `H/".local"/"bin"/"claude"` removed | raises `AdapterError`; `str(exc) == f"omp: missing host asset {H/'.local'/'bin'/'claude'}"` | as OMP-12 |
| OMP-14 | `OmpAdapter.invocation` | `HOST` with directory `H/".omp"/"agent"/"extensions"/"claude-code"` removed | raises `AdapterError`; `str(exc) == f"omp: missing host asset {H/'.omp'/'agent'/'extensions'/'claude-code'}"` | as OMP-12 |
| OMP-15 | `OmpAdapter.invocation` | `HOST` with `A/"docker"/"harness"/"omp-config.yml"` removed | raises `AdapterError`; `str(exc) == f"omp: missing host asset {A/'docker'/'harness'/'omp-config.yml'}"` | as OMP-12 |
| OMP-16 | `OmpAdapter.invocation` | `HOST` with `tmp_path/"store"/"omp-19.4.0"` removed (symlink `H/".omp"/"bin"/"omp"` left dangling) | raises `AdapterError`; `str(exc) == f"omp: missing host asset {H/'.omp'/'bin'/'omp'}"` | `invocation` docstring "a dangling symlink counts as missing ... `path` is the located path before symlink resolution" |
| OMP-17 | `OmpAdapter.invocation` | `OmpAdapter(tmp_path/"nohome", tmp_path/"norepo").invocation(PROMPT, CTX)` (all four missing) | raises `AdapterError`; `str(exc) == f"omp: missing host asset {tmp_path/'nohome'/'.omp'/'bin'/'omp'}"` | `invocation` docstring "the first host asset, in mount order" |
| OMP-18 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, SUCCESS)` | `HarnessOutcome(exit_code=0, completed=True, final_text=SUCCESS_TEXT, error=None)` | fixture `success.jsonl`, **last agent_end** jq; `outcome` docstring |
| OMP-19 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, API_ERROR)` | `HarnessOutcome(exit_code=0, completed=False, final_text="", error=API_ERROR_MSG)` | fixture `api-error.jsonl`, **last agent_end** jq (`stopReason` `"error"`, no text parts); `outcome` docstring "`stopReason` is not `\"error\"`" |
| OMP-20 | `OmpAdapter.outcome` | `ADAPTER.outcome(1, NO_KEY)` | `HarnessOutcome(exit_code=1, completed=False, final_text="", error="no agent_end event")` | fixture `no-api-key.jsonl`, **event types** jq (only `session`); `outcome` docstring "With no `agent_end` event"; `NO_AGENT_END` constant |
| OMP-21 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, "")` | `HarnessOutcome(exit_code=0, completed=False, final_text="", error="no agent_end event")` | `outcome` docstring "(empty stdout included)" |
| OMP-22 | `OmpAdapter.outcome` | `ADAPTER.outcome(2, "Error: boom\nnot json either\n")` | `HarnessOutcome(exit_code=2, completed=False, final_text="", error="no agent_end event")`; no exception | `outcome` docstring "Lines that are ... not valid JSON ... are skipped" plus "With no `agent_end` event" |
| OMP-23 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, "warning: noise\n[1, 2]\n\"str\"\n\n" + SUCCESS + "trailing garbage\n")` | equal to OMP-18's result | fixture `success.jsonl`; `outcome` docstring "Lines that are blank, not valid JSON, or not a JSON object are skipped" |
| OMP-24 | `OmpAdapter.outcome` | `ADAPTER.outcome(1, SUCCESS)` | `HarnessOutcome(exit_code=1, completed=False, final_text=SUCCESS_TEXT, error=None)` | fixture `success.jsonl`; `outcome` docstring "`completed`: true only when `exit_code` is 0" |
| OMP-25 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, SUCCESS + API_ERROR)` and `ADAPTER.outcome(0, API_ERROR + SUCCESS)` | first equals OMP-19's result; second equals OMP-18's result | both fixtures, **last agent_end** jq; `outcome` docstring "Only the last event whose `type` is `\"agent_end\"` is read" |
| OMP-26 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, "".join(API_ERROR.splitlines(keepends=True)[:12]))` (lines 1–12; line 12 is the first `agent_end`) | `HarnessOutcome(exit_code=0, completed=False, final_text="", error="Claude Code API error: API Error: 502 Bad Gateway. This is a server-side issue, usually temporary — try again in a moment. If it persists, check your inference gateway (127.0.0.1:38429).")` | fixture `api-error.jsonl`: `grep -n '"type":"agent_end"' api-error.jsonl \| head -1` gives line 12; `jq -c 'select(.type=="agent_end") \| [.isTerminal, .messages[-1].errorMessage]' api-error.jsonl \| head -1` gives `[false, "…(127.0.0.1:38429)."]`; `outcome` docstring "that event's `isTerminal` is `true`" |
| OMP-27 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, '{"type":"agent_end","isTerminal":false,"messages":[{"role":"assistant","stopReason":"stop","content":[{"type":"text","text":"partial"}]}]}\n')` | `HarnessOutcome(exit_code=0, completed=False, final_text="partial", error=None)` | `outcome` docstring "`completed`: true only when ... `isTerminal` is `true`" |
| OMP-28 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, '{"type":"agent_end","isTerminal":true,"messages":[{"role":"user","content":[{"type":"text","text":"q"}]},{"role":"assistant","stopReason":"stop","content":[{"type":"text","text":"a"},{"type":"toolCall","id":"t1","name":"write","arguments":{}},{"type":"text","text":"b"}]},{"role":"toolResult","content":[{"type":"text","text":"ok"}]}]}\n')` | `HarnessOutcome(exit_code=0, completed=True, final_text="a\nb", error=None)` | `outcome` docstring: last element whose `role` is `"assistant"`; text parts "in order, joined with one newline character" |
| OMP-29 | `OmpAdapter.outcome` | `ADAPTER.outcome(0, '{"type":"agent_end","isTerminal":true,"messages":[]}\n')` | `HarnessOutcome(exit_code=0, completed=False, final_text="", error=None)` | `outcome` docstring "An `agent_end` whose `messages` holds no assistant message gives `completed` false, `final_text` `\"\"`, and `error` `None`" |

## omp-config.yml

Unit 06 writes `docker/harness/omp-config.yml` with exactly this content (UTF-8, trailing newline). The omp Adapter mounts it read-only at `<HOME>/.omp/agent/config.yml`.

```yaml
modelRoles:
  default: claude-code/claude-opus-5-5:medium
update:
  auto: false
setupVersion: 3
dev:
  autoqaConsent: denied
```
