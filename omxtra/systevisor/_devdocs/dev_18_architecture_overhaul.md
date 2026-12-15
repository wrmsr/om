# Architecture overhaul and decentralized self-update

## Summary of changes

1. **Redundant prefix removal & AST namespace collision guard**:
   - Stripped redundant `Systevisor` / `SYSTEVISOR_` / `systevisor_` prefixes across the internal package (while keeping
     the single non-colliding `GoyamlConfigLoader` name).
   - Replaced the naive prefix check in `tests/test_sourceguards.py` with a real AST flattened-namespace duplicate
     symbol check spanning `omcore` + `systevisor` amalgamation sources, plus guards for subpackage DAG acyclicity,
     `selfupdate/` subsystem isolation, `super().__init__()` hygiene, docstring blank lines, no `pathlib`, and
     amalgamation freshness.

2. **Acyclic subpackage DAG & decomposition**:
   - Extracted leaf `utils/` (shared atomic writes, smart `/proc/self/fd` closing, signal parsing, cron, clocks,
     identities, marshaler installer registry) and `handoff/` (`HandoffParticipant` SPI and narrow subprocess /
     operation / event sinks), breaking all 5 prior circular subpackage dependency cycles.
   - Decomposed monolithic modules into focused units:
     - `configs/validation.py` → `strict.py`, `validation_common.py`, `validation_manager.py`, `validation_health.py`,
       `validation_units.py`, `validation.py`
     - `core/engine.py` → `engine_ctx.py`, `health_machine.py`, `collections.py`, `engine.py`
     - `runtime/processes.py` → `proc_spec.py`, `proc_spawn.py`, `processes.py`
     - `runtime/logs.py` → `log_ring.py`, `log_sinks.py`, `logs.py`
     - `resources/cgroups.py` → `cgroups_fs.py`, `cgroups.py`
     - `platforms/runtime.py` → `pidfile.py`, `logging.py`, `notify.py`, `daemon.py`, `runtime.py`
     - `main.py` → `app/{inject,server,cli}.py` + thin `main.py` facade
   - Wired `ChildModifier`, `ConfigParticipant`, `HandoffParticipant`, and `ObjMarshalerInstaller` arrays through
     `omcore.lite.inject` with lazy factory providers (`ConfigParticipantsProvider`, `HandoffParticipantsProvider`) to
     prevent construction-time DI cycles without injecting the injector.

3. **Decentralized, forward-tolerant self-update (`selfupdate/`)**:
   - Removed the centralized 1,034-LOC `selfupdate/codec.py` and 731-LOC `selfupdate/runtime.py`; `selfupdate/` no
     longer imports `core`, `runtime`, `resources`, `platforms`, `scheduling`, `control`, or `app`.
   - Every subsystem implements `HandoffParticipant` and owns its minimal forward-tolerant wire representation:
     - `ConfigController` (order 10) exports raw unmarshaled config (`raw_config`) and compiles it fresh on the
       candidate so N → N+1 releases adding optional defaulted fields succeed cleanly.
     - `LogManager` (order 70) and `EventBus` (order 75) spill optional ring/journal state to binary/NDJSON sidecars.
     - `HttpServer` (order 95) pauses accepting during quiesce and passes active Unix/TCP listener FDs across `execve`
       for zero-downtime API continuity.
   - Added a `QUIESCING` phase (`IDLE -> PROBING -> QUIESCING -> PREPARED -> EXECUTING`) with configurable
     `quiesce_timeout_secs` that cancels & reaps transient in-flight health probes and pauses scheduling before freeze,
     unquiescing cleanly on timeout or failure.

4. **Correctness & OS hardening**:
   - Strict raw-value config pre-pass rejecting permissive type coercions (`"false" -> True`, `argv: str`, `"077"`,
     `bool -> int`, `NaN`/`Inf`), duplicate JSON keys, multi-doc YAML, non-signal constants (`SIG_IGN`), and invalid
     IPv6 health URLs/ports.
   - Fixed live reload `stop.scope` / `stop.kill_scope` process-vs-session stranding via `applied_spec`, `ONESHOT` fast
     exit 0 vs `start_secs`, health probe restart infinite tight loops, control `restart_unit('unknown')` / degraded
     collection / never-restart exit hangs, IPv6 HTTP server bind + client `Host` brackets, non-blocking Unix socket
     stale probe + private bind umask, daemonize readiness pipe, relative CLI path canonicalization, non-follow CLI
     `events`/`logs` formatting, `pidfd_send_signal` `ESRCH` no-fallback, `LogManager.update_process` preserving
     `append=False` files, cgroup `EBUSY`/`ENOTEMPTY` handling & post-resume sweep wake, Darwin `mach_timebase_info`
     scaling, and scheduler backward wall-clock recovery under real `FdioManager.poll()`.
