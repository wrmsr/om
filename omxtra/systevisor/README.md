# Systevisor

A self-contained, single-threaded, POSIX process supervisor targeting CPython 3.8+ with zero external runtime
dependencies. Compiled via `omdev.amalg` into a single deployable script (`_bin/systevisor.py`), Systevisor supports
multi-format configuration (YAML / TOML / JSON), dependency graphs & collections, active health probes, cron
scheduling, Linux cgroups v2 / namespaces / systemd socket activation, an HTTP/1.1 control API over Unix domain and
TCP sockets, and decentralized live self-update across `execve` without restarting managed children.

## Quick start

Validate configuration:

```bash
python3 omxtra/systevisor/_bin/systevisor.py config-check -c /etc/systevisor
```

Run the supervisor:

```bash
python3 omxtra/systevisor/_bin/systevisor.py serve -c /etc/systevisor --state-directory /var/lib/systevisor
```

Run a foreground collection (suitable for PID 1 / containers):

```bash
python3 omxtra/systevisor/_bin/systevisor.py run app-stack -c /etc/systevisor
```

Interact via the built-in CLI client:

```bash
systevisor.py --endpoint unix:/run/systevisor.sock status
systevisor.py --endpoint unix:/run/systevisor.sock units
systevisor.py --endpoint unix:/run/systevisor.sock logs 1 stdout --follow
systevisor.py --endpoint unix:/run/systevisor.sock events --follow
systevisor.py --endpoint unix:/run/systevisor.sock reload
systevisor.py --endpoint unix:/run/systevisor.sock self-update /opt/systevisor-v2.py
```

Generate systemd or launchd unit templates:

```bash
systevisor.py service-template systemd --executable /opt/systevisor.py -c /etc/systevisor
systevisor.py service-template launchd --executable /opt/systevisor.py -c /etc/systevisor
```

## Architecture

Subpackages form a strictly acyclic dependency DAG (enforced by AST source guards in `tests/test_sourceguards.py`),
wired together with `omcore.lite.inject`:

- `utils/` — Leaf primitives: atomic file writes, FD closing, signal parsing, cron expressions, clocks, identities,
  and marshaler installer hooks.
- `handoff/` — Minimal self-update SPI (`HandoffParticipant`, `HandoffEnvelope`, `HandoffFdTable`, narrow subprocess /
  operation / event sinks). Contains zero subsystem knowledge.
- `configs/` — Strict raw-shape checker, multi-format loader (JSON/TOML/YAML), modular validators, snapshot digests,
  and `ConfigParticipant` DI array.
- `core/` — Deterministic pure supervision engine (`engine.py`, `engine_ctx.py`, `collections.py`, `health_machine.py`).
- `platforms/` — POSIX daemon bootstrap (with readiness pipe), pidfile locking, manager logging, sd_notify, and
  systemd/launchd templates.
- `runtime/` — Single-threaded `FdioManager` reactor, owned process lifecycle (`proc_spec.py`, `proc_spawn.py`,
  `processes.py`), log ring buffers & rotating sinks (`log_ring.py`, `log_sinks.py`, `logs.py`), health probe runner,
  event bus, and signal handler.
- `resources/` — Linux cgroups v2, namespaces, systemd socket activation (`LISTEN_FDS`), and `/proc` / Darwin
  resource sampling, attached via the `ChildModifier` and `ConfigParticipant` DI arrays.
- `scheduling/` — Wall-clock cron scheduler with atomic crash-safe state persistence and backward clock-step recovery.
- `selfupdate/` — Decentralized self-update orchestrator (`IDLE -> PROBING -> QUIESCING -> PREPARED -> EXECUTING`)
  with forward-tolerant envelope codec, candidate probing, quiescing of transient work, binary sidecars, and automatic
  rollback on resume failure. Imports zero other subsystems.
- `control/` — Control operations, transactional `ConfigController`, HTTP/1.1 pipeline server (with zero-downtime
  listener FD inheritance across `execve`), and client.
- `app/` — Composition root (`inject.py`), server lifecycle (`server.py`), and CLI (`cli.py`).

## Development & checks

From the repository root:

```bash
make gen-amalg
./python -m ruff check omxtra/systevisor
./python -m mypy omxtra/systevisor
./python -m flake8 omxtra/systevisor/_bin/systevisor.py
./python -m pytest -q omxtra/systevisor/tests
VENV=8 ./python -m unittest discover -s omxtra/systevisor/tests -t .
```

See `_devdocs/operator.md`, `_devdocs/api.md`, and `_devdocs/dev_18_architecture_overhaul.md` for detailed reference.
