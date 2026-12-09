"""
CLI entrypoint for `omllm.mux` (`om mux`).

Subcommands:
 - `web`: Run the Web-UI-first multiplexer server (+ optional Telegram bridge & initial/demo sessions)
 - `tui`: Run the peer fullscreen `minitui` TUI (standalone or `--attach`ed to a running daemon)
 - `daemon`: Run headless HTTP/SSE control plane (+ optional Telegram bridge)
 - `presets`: List built-in real & fake harness presets
"""
import argparse
import asyncio
import contextlib
import logging
import os
import shutil
import signal
import sys
import typing as ta

from omcore import inject as inj
from omcore.logs import all as logs

from .hub.hub import MuxHub
from .hub.inject import HubConfig
from .hub.presets import PresetRegistry
from .inject import MuxAppConfig
from .inject import bind_mux
from .server.inject import ServerConfig
from .server.security import MuxAuthToken
from .server.serving import MuxHttpServer
from .server.serving import MuxServerAddress
from .telegram.bridge import TelegramBridgeConfig
from .telegram.bridge import TelegramMuxBridge
from .telegram.inject import TelegramConfig
from .tui.backend import TuiBackend
from .tui.inject import TuiConfig
from .tui.runner import run_tui
from .types.specs import ContainerLifecycleMode
from .types.specs import DockerExecutionTarget
from .types.specs import DockerMount
from .types.specs import ExecutionTarget
from .types.specs import LocalExecutionTarget


log = logs.get_module_logger(globals())


##


class _PeerDisconnectLogFilter(logging.Filter):
    """Suppress expected BrokenPipeError tracebacks from `omcore` pipeline drivers when SSE clients close tabs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.exc_info is not None:
            exc = record.exc_info[1]
            if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                return False
        return True


def _configure_logging(*, verbose: bool = False) -> None:
    logs.configure_standard_logging('DEBUG' if verbose else 'INFO')
    logging.getLogger('omcore.io.pipelines.drivers.asyncio.streams').addFilter(_PeerDisconnectLogFilter())


def _parse_session_arg(raw: str) -> tuple[str, str | None]:
    if ':' in raw:
        preset, name = raw.split(':', 1)
        return (preset.strip(), name.strip() or None)
    return (raw.strip(), None)


def _parse_docker_args(args: argparse.Namespace) -> ExecutionTarget:
    container = getattr(args, 'docker_container', None)
    if not container:
        return LocalExecutionTarget()

    mounts: list[DockerMount] = []
    for raw_m in getattr(args, 'docker_mount', None) or ():
        parts = raw_m.split(':')
        if len(parts) >= 2:
            mounts.append(DockerMount(
                source=parts[0],
                target=parts[1],
                read_only=(len(parts) >= 3 and parts[2] == 'ro'),
            ))

    lifecycle = (
        ContainerLifecycleMode.EPHEMERAL_SESSION
        if getattr(args, 'docker_image', None)
        else ContainerLifecycleMode.ATTACH_EXISTING
    )

    return DockerExecutionTarget(
        container=container,
        image=getattr(args, 'docker_image', None),
        lifecycle_mode=lifecycle,
        user=getattr(args, 'docker_user', None),
        workdir=getattr(args, 'docker_workdir', None),
        mounts=tuple(mounts),
        env_passthrough=tuple(getattr(args, 'docker_env', None) or ()),
    )


async def _bootstrap_sessions(
        hub: MuxHub,
        *,
        cwd: str,
        session_specs: ta.Sequence[str],
        demo: bool,
        target: ExecutionTarget,
) -> None:
    if demo:
        has_tmux = shutil.which('tmux') is not None
        demo_items = [
            ('fake-claude-acp', 'claude-acp'),
            ('fake-codex-tmux' if has_tmux else 'fake-codex-pty', 'codex-cli'),
            ('fake-claude-pty', 'claude-tui'),
            ('fake-blackbox-pty', 'blackbox-exp'),
        ]
        for preset, name in demo_items:
            await hub.create_from_preset(preset, name=name, cwd=cwd)

    for raw in session_specs:
        req_preset, req_name = _parse_session_arg(raw)
        await hub.create_from_preset(req_preset, name=req_name, cwd=cwd, target=target)


def _build_telegram_config(args: argparse.Namespace, cwd: str) -> TelegramConfig | None:
    tok = getattr(args, 'telegram_token', None)
    if not tok:
        return None
    chat_ids = tuple(int(x) for x in (getattr(args, 'telegram_chat_id', None) or ()))
    user_ids = tuple(int(x) for x in (getattr(args, 'telegram_user_id', None) or ()))
    return TelegramConfig(
        bot_token=tok,
        bridge=TelegramBridgeConfig(
            allowed_chat_ids=chat_ids,
            allowed_user_ids=user_ids,
            notify_chat_id=chat_ids[0] if chat_ids else None,
            default_cwd=cwd,
        ),
    )


async def _run_server_mode(args: argparse.Namespace, *, enable_web: bool) -> None:
    _configure_logging(verbose=args.verbose)
    cwd = os.path.abspath(args.cwd or os.getcwd())
    tg_cfg = _build_telegram_config(args, cwd)

    cfg = MuxAppConfig(
        hub=HubConfig(store_dir=args.store_dir),
        server=ServerConfig(
            host=args.host,
            port=args.port,
            no_auth=args.no_auth,
            token=args.token,
            default_cwd=cwd,
        ),
        enable_web=enable_web,
        telegram=tg_cfg,
        summarize_model=args.summarize_model,
    )

    async with inj.create_asyncio_managed_injector(bind_mux(cfg)) as injector:
        hub = await injector[MuxHub]
        srv = await injector[MuxHttpServer]
        addr = await injector[MuxServerAddress]
        tok = await injector[MuxAuthToken]
        tg_bridge: TelegramMuxBridge | None = await injector[TelegramMuxBridge] if tg_cfg is not None else None

        await _bootstrap_sessions(
            hub,
            cwd=cwd,
            session_specs=args.session or (),
            demo=args.demo,
            target=_parse_docker_args(args),
        )

        await srv.start()
        if tg_bridge is not None:
            await tg_bridge.start()

        url = addr.url if args.no_auth else f'{addr.url}/?token={tok.value}'
        mode_name = 'Web UI' if enable_web else 'Daemon API'
        print(f'omllm.mux {mode_name} listening at: {url}', flush=True)
        if not args.no_auth:
            print(f'TUI attach: om mux tui --attach {addr.url} --token {tok.value}', flush=True)
        else:
            print(f'TUI attach: om mux tui --attach {addr.url}', flush=True)

        stop_ev = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):
                loop.add_signal_handler(sig, stop_ev.set)

        try:
            await stop_ev.wait()
        finally:
            if tg_bridge is not None:
                await tg_bridge.stop()
            await srv.stop()
            await hub.aclose()


async def _run_tui_mode(args: argparse.Namespace) -> None:
    cwd = os.path.abspath(args.cwd or os.getcwd())
    attach_url = args.attach
    serve_port = args.serve_port

    srv_cfg: ServerConfig | None = None
    if attach_url is None and serve_port is not None:
        srv_cfg = ServerConfig(
            host=args.host,
            port=serve_port,
            no_auth=args.no_auth,
            token=args.token,
            default_cwd=cwd,
        )

    tg_cfg = _build_telegram_config(args, cwd) if attach_url is None else None
    cfg = MuxAppConfig(
        hub=HubConfig(store_dir=args.store_dir),
        server=srv_cfg,
        enable_web=srv_cfg is not None,
        tui=TuiConfig(
            attach_url=attach_url,
            attach_token=args.token or '',
            default_cwd=cwd,
        ),
        telegram=tg_cfg,
        summarize_model=args.summarize_model,
    )

    async with inj.create_asyncio_managed_injector(bind_mux(cfg)) as injector:
        hub: MuxHub | None = await injector[MuxHub] if attach_url is None else None
        srv: MuxHttpServer | None = await injector[MuxHttpServer] if srv_cfg is not None else None
        tg_bridge: TelegramMuxBridge | None = await injector[TelegramMuxBridge] if tg_cfg is not None else None
        backend = await injector[TuiBackend]

        if hub is not None:
            await _bootstrap_sessions(
                hub,
                cwd=cwd,
                session_specs=args.session or (),
                demo=args.demo,
                target=_parse_docker_args(args),
            )
        if srv is not None:
            await srv.start()
        if tg_bridge is not None:
            await tg_bridge.start()

        try:
            await run_tui(backend)
        finally:
            if tg_bridge is not None:
                await tg_bridge.stop()
            if srv is not None:
                await srv.stop()
            if hub is not None:
                await hub.aclose()


def _add_common_session_args(p: argparse.ArgumentParser) -> None:
    p.add_argument('--cwd', default=None, help='Default workspace directory.')
    p.add_argument('--store-dir', default=None, help='Directory for persistent JSONL mux event store.')
    p.add_argument(
        '-s',
        '--session',
        action='append',
        default=[],
        help='Initial session to spawn as PRESET or PRESET:NAME (repeatable).',
    )
    p.add_argument('--demo', action='store_true', help='Spawn built-in fake Claude/Codex/Blackbox demo sessions.')
    p.add_argument('--docker-container', default=None, help='Run initial sessions inside this Docker container.')
    p.add_argument('--docker-image', default=None, help='Create ephemeral session container from this image.')
    p.add_argument('--docker-user', default=None, help='User inside container.')
    p.add_argument('--docker-workdir', default=None, help='Working directory inside container.')
    p.add_argument('--docker-mount', action='append', default=[], help='Bind mount SRC:DST[:ro] (repeatable).')
    p.add_argument('--docker-env', action='append', default=[], help='Host env var name to forward by name.')
    p.add_argument('--telegram-token', default=None, help='Telegram Bot API token to enable remote control.')
    p.add_argument('--telegram-chat-id', action='append', default=[], help='Allowed Telegram chat ID (repeatable).')
    p.add_argument('--telegram-user-id', action='append', default=[], help='Allowed Telegram user ID (repeatable).')
    p.add_argument('--summarize-model', default=None, help='Optional omllm.llm model ID for Telegram turn summaries.')
    p.add_argument('-v', '--verbose', action='store_true', help='Enable verbose debug logging.')


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='om mux',
        description='Agent coding harness multiplexer (Web UI, peer TUI, Telegram, ACP, tmux/PTY, Docker).',
    )
    sub = parser.add_subparsers(dest='command')

    # web (default)
    p_web = sub.add_parser('web', help='Run the Web-UI-first multiplexer server.')
    p_web.add_argument('--host', default='127.0.0.1')
    p_web.add_argument('-p', '--port', type=int, default=8089)
    p_web.add_argument('--no-auth', action='store_true', help='Disable URL token auth on /.')
    p_web.add_argument('--token', default=None, help='Explicit auth token instead of random per-run token.')
    _add_common_session_args(p_web)

    # daemon
    p_daemon = sub.add_parser('daemon', help='Run headless HTTP/SSE + optional Telegram daemon.')
    p_daemon.add_argument('--host', default='127.0.0.1')
    p_daemon.add_argument('-p', '--port', type=int, default=8089)
    p_daemon.add_argument('--no-auth', action='store_true')
    p_daemon.add_argument('--token', default=None)
    _add_common_session_args(p_daemon)

    # tui
    p_tui = sub.add_parser('tui', help='Run the peer fullscreen minitui TUI.')
    p_tui.add_argument(
        '--attach',
        default=None,
        help='Attach to a running mux daemon URL (e.g. http://127.0.0.1:8089).',
    )
    p_tui.add_argument('--token', default=None, help='Auth token for --attach or --serve-port.')
    p_tui.add_argument('--host', default='127.0.0.1')
    p_tui.add_argument('--serve-port', type=int, default=None, help='Also serve Web UI/API on this port.')
    p_tui.add_argument('--no-auth', action='store_true')
    _add_common_session_args(p_tui)

    # presets
    sub.add_parser('presets', help='List all built-in real and fake harness presets.')

    return parser


def main(argv: ta.Sequence[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    # Default to `web` if no subcommand is given.
    if not raw_argv or raw_argv[0].startswith('-'):
        if not any(a in ('-h', '--help') for a in raw_argv):
            raw_argv = ['web', *raw_argv]

    parser = build_arg_parser()
    args = parser.parse_args(raw_argv)

    if args.command == 'presets':
        reg = PresetRegistry()
        for p in reg.list():
            tag = ' [fake]' if p.is_fake else ''
            print(f'{p.name:<20} {p.harness:<8} {p.driver_kind:<5}{tag}  {p.description}')
        return 0

    if args.command == 'web':
        asyncio.run(_run_server_mode(args, enable_web=True))
        return 0

    if args.command == 'daemon':
        asyncio.run(_run_server_mode(args, enable_web=False))
        return 0

    if args.command == 'tui':
        asyncio.run(_run_tui_mode(args))
        return 0

    parser.print_help()
    return 0


def _main() -> None:
    raise SystemExit(main())


if __name__ == '__main__':
    _main()
