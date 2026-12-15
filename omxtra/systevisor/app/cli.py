# @om-lite
# ruff: noqa: UP006 UP007 UP045
import argparse
import base64
import json
import os
import os.path
import typing as ta
import urllib.parse

from ..configs.compiling import DefaultConfigCompiler
from ..control.client import ApiClient
from ..control.client import ApiEndpoint
from ..control.jsoncodec import JsonCodec
from ..platforms.services import ServiceTemplateConfig
from ..platforms.services import render_launchd_plist
from ..platforms.services import render_systemd_service
from .server import app_print_json
from .server import app_write_fd
from .server import run_collection
from .server import run_probe
from .server import run_resume
from .server import run_serve


##


_APP_CLI_DEFAULT_ENDPOINT = 'unix:/tmp/systevisor.sock'


class NdjsonConsumer:
    def __init__(self, callback: ta.Callable[[bytes], None]) -> None:
        super().__init__()

        self._callback = callback
        self._buffer = bytearray()

    def feed(self, data: bytes) -> None:
        self._buffer.extend(data)
        while True:
            newline = self._buffer.find(b'\n')
            if newline < 0:
                return
            line = bytes(self._buffer[:newline])
            del self._buffer[:newline + 1]
            if line:
                self._callback(line)

    def finish(self) -> None:
        if self._buffer:
            self._callback(bytes(self._buffer))
            self._buffer.clear()


def _app_cli_consume_log_line(line: bytes) -> None:
    item = json.loads(line.decode('utf-8'))
    if isinstance(item, dict) and item.get('type') == 'log':
        app_write_fd(1, base64.b64decode(item['data_base64']))
    else:
        app_write_fd(2, line + b'\n')


def run_config_check(args: argparse.Namespace) -> int:
    codec = JsonCodec()
    result = DefaultConfigCompiler().compile(args.config, recursive=args.recursive)
    app_print_json(result, codec, 1 if result.is_valid else 2)
    return 0 if result.is_valid else 2


def run_service_template(args: argparse.Namespace) -> int:
    config = ServiceTemplateConfig(
        executable=args.executable,
        config_paths=tuple(args.config),
        identifier=args.identifier,
        recursive=args.recursive,
        state_directory=args.state_directory,
        stop_timeout_secs=args.stop_timeout,
    )
    rendered = (
        render_systemd_service(config)
        if args.platform == 'systemd' else
        render_launchd_plist(config)
    )
    app_write_fd(1, rendered.encode('utf-8'))
    return 0


def run_client(args: argparse.Namespace) -> int:
    codec = JsonCodec()
    client = ApiClient(
        ApiEndpoint.parse(args.endpoint),
        codec,
        timeout_secs=args.timeout,
    )

    method = 'GET'
    target = '/'
    body: ta.Optional[ta.Any] = None
    if args.command == 'status':
        target = '/'
    elif args.command == 'units':
        target = '/v1/units'
    elif args.command == 'collections':
        target = '/v1/collections'
    elif args.command == 'schedules':
        target = '/v1/schedules'
    elif args.command == 'resources':
        target = (
            '/v1/resources' if args.run_id is None else
            f'/v1/resources/{args.run_id}'
        )
    elif args.command == 'config':
        target = '/v1/config'
    elif args.command == 'operations':
        target = '/v1/operations'
    elif args.command == 'reload':
        method, target = 'POST', '/v1/config/_reload'
    elif args.command == 'check':
        method, target = 'POST', '/v1/config/_check'
    elif args.command in ('start', 'stop'):
        kind = args.kind
        target_name = urllib.parse.quote(args.target, safe='')
        method = 'POST'
        target = f'/v1/{kind}s/{target_name}/_{args.command}'
    elif args.command == 'restart':
        method = 'POST'
        target = f'/v1/instances/{urllib.parse.quote(args.instance, safe="")}/_restart'
    elif args.command == 'shutdown':
        method, target = 'POST', '/v1/_shutdown'
    elif args.command == 'self-update':
        method, target = 'POST', '/v1/_self_update'
        body = {'source': os.path.realpath(args.source)}
    elif args.command == 'events':
        query: ta.List[ta.Tuple[str, ta.Any]] = [('after', args.after)]
        query.extend(('topic', topic) for topic in args.topic)
        if args.follow:
            query.append(('follow', 'true'))
        target = '/v1/events?' + urllib.parse.urlencode(query)
        if args.follow:
            try:
                return 0 if client.stream(target, lambda data: app_write_fd(1, data)) < 400 else 1
            except KeyboardInterrupt:
                return 130
        response = client.request(method, target, body)
        if response.status < 400:
            # Always emit raw NDJSON consistently whether 0, 1, or N events were returned.
            if response.body:
                app_write_fd(1, response.body)
            return 0
        try:
            app_print_json(codec.loads(response.body), codec, 2)
        except (UnicodeDecodeError, json.JSONDecodeError):
            app_write_fd(2, response.body)
        return 1
    elif args.command == 'logs':
        query = [('offset', args.offset), ('limit', args.limit)]
        if args.follow:
            query.append(('follow', 'true'))
        target = (
            f'/v1/logs/{args.run_id}/{args.stream}?' +
            urllib.parse.urlencode(query)
        )
        if args.follow:
            consumer = NdjsonConsumer(_app_cli_consume_log_line)
            try:
                status = client.stream(target, consumer.feed)
                consumer.finish()
                return 0 if status < 400 else 1
            except KeyboardInterrupt:
                return 130
        response = client.request(method, target, body)
        if response.status < 400:
            consumer = NdjsonConsumer(_app_cli_consume_log_line)
            consumer.feed(response.body)
            consumer.finish()
            return 0
        try:
            app_print_json(codec.loads(response.body), codec, 2)
        except (UnicodeDecodeError, json.JSONDecodeError):
            app_write_fd(2, response.body)
        return 1

    response = client.request(method, target, body)
    try:
        value = codec.loads(response.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        app_write_fd(1 if response.status < 400 else 2, response.body)
    else:
        app_print_json(value, codec, 1 if response.status < 400 else 2)
    return 0 if response.status < 400 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='systevisor')
    parser.add_argument(
        '--endpoint',
        default=os.environ.get('SYSTEVISOR_ENDPOINT', _APP_CLI_DEFAULT_ENDPOINT),
        help='Unix socket path/unix:PATH or http://HOST:PORT',
    )
    parser.add_argument('--timeout', type=float, default=10.)
    subparsers = parser.add_subparsers(dest='command', required=True)

    serve = subparsers.add_parser('serve')
    serve.add_argument('-c', '--config', action='append', required=True)
    serve.add_argument('--recursive', action='store_true')
    serve.add_argument('--state-directory')

    run = subparsers.add_parser('run')
    run.add_argument('collection')
    run.add_argument('-c', '--config', action='append', required=True)
    run.add_argument('--recursive', action='store_true')
    run.add_argument('--state-directory')

    config_check = subparsers.add_parser('config-check')
    config_check.add_argument('-c', '--config', action='append', required=True)
    config_check.add_argument('--recursive', action='store_true')

    service_template = subparsers.add_parser('service-template')
    service_template.add_argument('platform', choices=('systemd', 'launchd'))
    service_template.add_argument('--executable', required=True)
    service_template.add_argument('-c', '--config', action='append', required=True)
    service_template.add_argument('--identifier', default='systevisor')
    service_template.add_argument('--recursive', action='store_true')
    service_template.add_argument('--state-directory')
    service_template.add_argument(
        '--stop-timeout',
        type=float,
        help='seconds a stop may take, which should cover the longest chain of unit stop timeouts',
    )

    for command in (
            'status',
            'units',
            'collections',
            'schedules',
            'config',
            'operations',
            'reload',
            'check',
            'shutdown',
    ):
        subparsers.add_parser(command)

    self_update = subparsers.add_parser('self-update')
    self_update.add_argument('source')

    self_update_probe = subparsers.add_parser('_self-update-probe', help=argparse.SUPPRESS)
    self_update_probe.add_argument('--request', required=True)
    self_update_probe.add_argument('--result', required=True)

    self_update_resume = subparsers.add_parser('_self-update-resume', help=argparse.SUPPRESS)
    self_update_resume.add_argument('--manifest', required=True)

    self_update_rollback = subparsers.add_parser('_self-update-rollback', help=argparse.SUPPRESS)
    self_update_rollback.add_argument('--manifest', required=True)
    self_update_rollback.add_argument('--error-file', required=True)

    resources = subparsers.add_parser('resources')
    resources.add_argument('run_id', type=int, nargs='?')

    for command in ('start', 'stop'):
        action = subparsers.add_parser(command)
        action.add_argument('target')
        action.add_argument('--kind', choices=('unit', 'collection', 'instance'), default='unit')

    restart = subparsers.add_parser('restart')
    restart.add_argument('instance')

    events = subparsers.add_parser('events')
    events.add_argument('--after', type=int, default=0)
    events.add_argument('--topic', action='append', default=[])
    events.add_argument('--follow', action='store_true')

    logs = subparsers.add_parser('logs')
    logs.add_argument('run_id', type=int)
    logs.add_argument('stream', choices=('stdout', 'stderr'))
    logs.add_argument('--offset', type=int, default=0)
    logs.add_argument('--limit', type=int, default=64 * 1024)
    logs.add_argument('--follow', action='store_true')

    return parser


def main(argv: ta.Optional[ta.Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == 'config-check':
        return run_config_check(args)
    if args.command == 'service-template':
        return run_service_template(args)
    if args.command == 'serve':
        return run_serve(args)
    if args.command == 'run':
        return run_collection(args)
    if args.command == '_self-update-probe':
        return run_probe(args, parser.parse_args)
    if args.command == '_self-update-resume':
        return run_resume(args)
    if args.command == '_self-update-rollback':
        return run_resume(args, rollback=True)
    return run_client(args)
