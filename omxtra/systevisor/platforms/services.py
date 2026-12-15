# @om-lite
# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import math
import typing as ta
import xml.sax.saxutils

from ..utils.identities import has_nul


##


@dc.dataclass(frozen=True)
class ServiceTemplateConfig:
    executable: str
    config_paths: ta.Sequence[str]
    identifier: str = 'systevisor'
    recursive: bool = False
    state_directory: ta.Optional[str] = None
    stop_timeout_secs: ta.Optional[float] = None

    def argv(self) -> ta.Sequence[str]:
        argv = [self.executable, 'serve']
        for path in self.config_paths:
            argv.extend(('-c', path))
        if self.recursive:
            argv.append('--recursive')
        if self.state_directory is not None:
            argv.extend(('--state-directory', self.state_directory))
        return tuple(argv)


def _services_validate_config(config: ServiceTemplateConfig) -> None:
    if not config.executable or not config.config_paths:
        raise ValueError('service template requires an executable and at least one config path')
    if not config.identifier or has_nul(config.identifier) or any(ch in config.identifier for ch in ('\n', '\r')):
        raise ValueError(f'invalid service identifier: {config.identifier!r}')
    if config.stop_timeout_secs is not None:
        if not math.isfinite(config.stop_timeout_secs) or config.stop_timeout_secs < 0:
            raise ValueError(f'invalid stop timeout: {config.stop_timeout_secs!r}')
    for arg in config.argv():
        if has_nul(arg):
            raise ValueError('service template arguments may not contain NUL')


def _services_systemd_quote(value: str) -> str:
    """
    Quote a single ExecStart argument according to systemd.syntax(7).

    Escapes backslashes, double quotes, control characters, systemd specifiers ('%' -> '%%'), and environment
    variable expansions ('$' -> '$$') without emitting UTF-16 surrogates for non-BMP Unicode.
    """

    out: ta.List[str] = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == '"':
            out.append('\\"')
        elif ch == '%':
            out.append('%%')
        elif ch == '$':
            out.append('$$')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        elif code < 0x20 or code == 0x7f:
            out.append(f'\\x{code:02x}')
        else:
            out.append(ch)
    out.append('"')
    return ''.join(out)


def _services_format_seconds(value: float) -> str:
    formatted = f'{value:.6f}'.rstrip('0').rstrip('.')
    return formatted or '0'


def render_systemd_service(config: ServiceTemplateConfig) -> str:
    _services_validate_config(config)
    exec_start = ' '.join(_services_systemd_quote(argument) for argument in config.argv())
    safe_description = config.identifier.replace('%', '%%')
    return '\n'.join((
        '[Unit]',
        f'Description={safe_description} process manager',
        'After=network.target',
        '',
        '[Service]',
        'Type=notify',
        'NotifyAccess=main',
        f'ExecStart={exec_start}',
        'Restart=on-failure',
        'KillMode=mixed',
        *(
            [f'TimeoutStopSec={_services_format_seconds(config.stop_timeout_secs)}']
            if config.stop_timeout_secs is not None else
            []
        ),
        '',
        '[Install]',
        'WantedBy=multi-user.target',
        '',
    ))


def _services_launchd_string(value: str) -> str:
    return f'    <string>{xml.sax.saxutils.escape(value)}</string>'


def render_launchd_plist(config: ServiceTemplateConfig) -> str:
    _services_validate_config(config)
    arguments = '\n'.join(_services_launchd_string(argument) for argument in config.argv())
    exit_timeout_lines: ta.List[str] = []
    if config.stop_timeout_secs is not None:
        exit_timeout_lines = [
            '  <key>ExitTimeOut</key>',
            f'  <integer>{math.ceil(config.stop_timeout_secs)}</integer>',
        ]
    return '\n'.join((
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"',
        '  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">',
        '<plist version="1.0">',
        '<dict>',
        '  <key>Label</key>',
        _services_launchd_string(config.identifier),
        '  <key>ProgramArguments</key>',
        '  <array>',
        arguments,
        '  </array>',
        '  <key>RunAtLoad</key>',
        '  <true/>',
        '  <key>KeepAlive</key>',
        '  <dict>',
        '    <key>SuccessfulExit</key>',
        '    <false/>',
        '  </dict>',
        *exit_timeout_lines,
        '  <key>ProcessType</key>',
        '  <string>Background</string>',
        '</dict>',
        '</plist>',
        '',
    ))
