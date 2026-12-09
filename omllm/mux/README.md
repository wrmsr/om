# `omllm.mux`

An agent coding harness multiplexer and multi-frontend UI for driving multiple unmodified coding harnesses
(Claude Code, Codex CLI, pi-mono, ACP servers, or arbitrary blackbox TUI harnesses) simultaneously across local
workspaces and Docker containers.

## Architecture

`omllm.mux` is structured around a UI-agnostic multi-session hub (`MuxHub`) with strict dependency injection
quarantine (`inject.py` modules only):

- **`types/`**: Pure frozen dataclasses and `omcore.marshal`-tagged `MuxEvent` wire protocol.
- **`hub/`**: Multi-session state machine (`MuxSession`), append-only sequence-numbered `MuxEventLog`, durable JSONL
  `FsMuxStore`, `PresetRegistry`, and `TurnSummarizer` (`HeuristicTurnSummarizer` + optional `omllm.llm`-backed
  `LlmTurnSummarizer`).
- **`docker/`**: Docker-first execution engineering supporting both attaching to long-lived `dockerdev` containers
  (`ATTACH_EXISTING`) and creating per-session containers (`EPHEMERAL_SESSION`), with `ContainerPathMapper` (bind-mount
  fast path) and `docker exec` fallback for container log polling.
- **`term/`**: Modern VT100/xterm `TerminalEmulator` (scroll regions, wide chars, alt screen, bracketed paste `?2004`,
  synchronized output `?2026`, OSC titles, SGR truecolor, resize), harness `ScreenAnalyzer`s (`ClaudeScreenAnalyzer`,
  `CodexScreenAnalyzer`, `GenericTuiScreenAnalyzer`), and blackbox `extract_turn_output` screen diffing.
- **`logs/`**: Incremental `JsonlTailer`, `LocalLogFileReader`, `DockerExecLogFileReader`, `ClaudeJsonlParser` (with
  `message.id` usage deduplication), and `CodexJsonlParser` (rollout envelope format).
- **`drivers/`**:
  - **`acp/`**: Persistent Agent Client Protocol JSON-RPC 2.0 driver over `omcore.specs.jsonrpc.pipelines` and
    `omllm.specs.acp.protocol` (local or `docker exec -i`).
  - **`tui/`**: Hybrid external driver fusing `TmuxTuiTransport` (attachable via `tmux attach`) or `PtyTuiTransport`
    with `TerminalEmulator`, `ScreenAnalyzer`, optional `SessionLogWatcher`, and blackbox screen-diff extraction.
- **`fakes/`**: Realistic built-in fake CLIs (`claude`, `codex`, `blackbox`) supporting both interactive ANSI TUI +
  authentic JSONL session file writing and `--acp` JSON-RPC 2.0 server mode.
- **`server/`**: Zero-dependency `omcore.http` ASGI control plane (REST + SSE + token/Host/Origin security guard) and
  async `MuxHttpClient`.
- **`web/`**: Web-UI-first multi-session workbench (zero build step, ES modules, JSDoc + `tsc`, `marked` vendored via
  `omdev.js.vendor`) featuring sidebar session rail, attention banners, tool/diff cards, plan bar, live split terminal
  viewer with raw key controls, Docker session creation modal, and `Ctrl+K` quick switcher.
- **`tui/`**: Peer fullscreen TUI built on `omdev.minitui` (`AltSurface`) with independent layout, session rail,
  live terminal peek (`Ctrl+T`), approval hotkeys (`F10`/`F2`), preset modal (`Ctrl+N`), and `--attach` remote mode.
- **`telegram/`**: Zero-dependency Telegram Bot API bridge (`omcore.http.AsyncHttpClient`) with strict chat/user
  allowlists, summarized turn notifications, inline-keyboard approval buttons, reply-to-message session routing,
  `@session` targeting, and full remote commands (`/sessions`, `/use`, `/new`, `/status`, `/tail`, `/cancel`, `/stop`).

## Quickstart

Launch the Web UI with 4 simultaneous built-in fake harnesses (Claude ACP, Codex tmux/PTY, Claude PTY, Blackbox PTY):

```bash
om mux web --demo
```

Attach the peer TUI to the running server (driving the exact same sessions concurrently):

```bash
om mux tui --attach http://127.0.0.1:8089 --token <TOKEN>
```

Or run standalone TUI directly:

```bash
om mux tui --demo
```

Enable Telegram remote control alongside the Web UI:

```bash
om mux web --demo \
  --telegram-token "$TELEGRAM_BOT_TOKEN" \
  --telegram-chat-id 123456789 \
  --telegram-user-id 123456789
```

List all built-in real and fake harness presets:

```bash
om mux presets
```
