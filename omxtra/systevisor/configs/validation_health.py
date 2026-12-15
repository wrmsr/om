# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta
import urllib.parse

from ..utils.identities import has_nul
from ..utils.identities import is_valid_name
from .diagnostics import ConfigDiagnostic
from .models import HealthProbeKind
from .models import HealthRole
from .models import OutputMode
from .models import UnitConfig
from .models import UnitKind
from .validation_common import CONFIG_VALIDATION_HEALTH_HOST_MESSAGE
from .validation_common import is_finite_number
from .validation_common import is_numeric_host
from .validation_common import validation_error


##


_HEALTH_MANAGED_OUTPUT_MODES = frozenset({OutputMode.CAPTURE, OutputMode.FILE})


def _health_channel_is_managed(unit: UnitConfig, channel: str) -> bool:
    if channel == 'stdout':
        return unit.stdio.stdout.mode in _HEALTH_MANAGED_OUTPUT_MODES
    if channel == 'stderr':
        if unit.stdio.redirect_stderr or unit.stdio.stderr.mode is OutputMode.STDOUT:
            return unit.stdio.stdout.mode in _HEALTH_MANAGED_OUTPUT_MODES
        return unit.stdio.stderr.mode in _HEALTH_MANAGED_OUTPUT_MODES
    return False


def validate_unit_health(unit_name: str, unit: UnitConfig) -> ta.List[ConfigDiagnostic]:
    errors: ta.List[ConfigDiagnostic] = []
    unit_path = ('units', unit_name)
    health_names: ta.Set[str] = set()
    health_roles: ta.Set[HealthRole] = set()

    for index, probe in enumerate(unit.health):
        probe_path = (*unit_path, 'health', str(index))
        if not is_valid_name(probe.name):
            errors.append(validation_error(
                'invalid_health_name',
                f'invalid health probe name: {probe.name!r}',
                *probe_path,
                'name',
            ))
        if probe.name in health_names:
            errors.append(validation_error(
                'duplicate_health_name',
                f'duplicate health probe name: {probe.name!r}',
                *probe_path,
                'name',
            ))
        health_names.add(probe.name)
        health_roles.add(probe.role)
        if (
                not is_finite_number(probe.initial_delay_secs) or
                not is_finite_number(probe.interval_secs) or
                not is_finite_number(probe.timeout_secs) or
                probe.initial_delay_secs < 0 or
                probe.interval_secs <= 0 or
                probe.timeout_secs <= 0 or
                probe.success_threshold < 1 or
                probe.failure_threshold < 1
        ):
            errors.append(validation_error(
                'invalid_health_timing',
                'health initial delay must be non-negative; interval, timeout, and thresholds must be positive',
                *probe_path,
            ))

        if probe.kind is HealthProbeKind.COMMAND:
            if not probe.argv:
                errors.append(validation_error(
                    'missing_health_argv',
                    'command health probes require argv',
                    *probe_path,
                    'argv',
                ))
            elif any(not isinstance(argument, str) or not argument or has_nul(argument) for argument in probe.argv[:1]):
                errors.append(validation_error(
                    'invalid_health_argv',
                    'command health probe argv[0] must be a non-empty NUL-free string',
                    *probe_path,
                    'argv',
                ))
            elif any(not isinstance(argument, str) or has_nul(argument) for argument in probe.argv):
                errors.append(validation_error(
                    'invalid_health_argv',
                    'command health probe argv items must be NUL-free strings',
                    *probe_path,
                    'argv',
                ))

        if probe.kind is HealthProbeKind.HTTP:
            if probe.url is None:
                errors.append(validation_error(
                    'missing_health_url',
                    'http health probes require a url',
                    *probe_path,
                    'url',
                ))
            elif not probe.url.startswith('http://') or has_nul(probe.url):
                errors.append(validation_error(
                    'unsupported_health_url',
                    'http health probe urls must use the http scheme',
                    *probe_path,
                    'url',
                ))
            else:
                try:
                    parsed = urllib.parse.urlsplit(probe.url)
                    host = parsed.hostname
                    port = parsed.port
                except ValueError as exc:
                    errors.append(validation_error(
                        'invalid_health_url',
                        f'malformed http health probe url: {exc}',
                        *probe_path,
                        'url',
                    ))
                else:
                    if not is_numeric_host(host):
                        errors.append(validation_error(
                            'unresolved_health_host',
                            CONFIG_VALIDATION_HEALTH_HOST_MESSAGE,
                            *probe_path,
                            'url',
                        ))
                    elif port is not None and not 0 < port < 65536:
                        errors.append(validation_error(
                            'invalid_health_port',
                            f'http health probe port must be between 1 and 65535, got {port}',
                            *probe_path,
                            'url',
                        ))
            if not probe.method or any(character.isspace() for character in probe.method) or has_nul(probe.method):
                errors.append(validation_error(
                    'invalid_health_method',
                    'http health probe methods must be non-empty and contain no whitespace',
                    *probe_path,
                    'method',
                ))
            if not probe.expected_statuses or any(
                    status < 100 or status > 599
                    for status in probe.expected_statuses
            ):
                errors.append(validation_error(
                    'invalid_health_statuses',
                    'http health probe expected statuses must contain valid HTTP status codes',
                    *probe_path,
                    'expected_statuses',
                ))

        if probe.kind is HealthProbeKind.TCP:
            if probe.host is None or probe.port is None:
                errors.append(validation_error(
                    'missing_health_address',
                    'tcp health probes require host and port',
                    *probe_path,
                ))
            elif not 0 < probe.port < 65536:
                errors.append(validation_error(
                    'invalid_health_port',
                    'tcp health probe ports must be between 1 and 65535',
                    *probe_path,
                    'port',
                ))
            elif not is_numeric_host(probe.host):
                errors.append(validation_error(
                    'unresolved_health_host',
                    CONFIG_VALIDATION_HEALTH_HOST_MESSAGE,
                    *probe_path,
                    'host',
                ))

        if probe.kind is HealthProbeKind.LOG_ACTIVITY:
            if probe.channel is None or probe.max_quiet_secs is None:
                errors.append(validation_error(
                    'missing_health_log_policy',
                    'log activity health probes require a stdout/stderr channel and max_quiet_secs',
                    *probe_path,
                ))
            elif (
                    probe.channel not in {'stdout', 'stderr'} or
                    not is_finite_number(probe.max_quiet_secs) or
                    probe.max_quiet_secs < 0
            ):
                errors.append(validation_error(
                    'invalid_health_log_policy',
                    'log activity channel must be stdout/stderr and max_quiet_secs must be non-negative',
                    *probe_path,
                ))
            elif not _health_channel_is_managed(unit, probe.channel):
                errors.append(validation_error(
                    'unmanaged_health_log_channel',
                    f'log activity probe requires {probe.channel} to use capture or file output mode',
                    *probe_path,
                    'channel',
                ))

    if HealthRole.STARTUP in health_roles and unit.kind is UnitKind.ONESHOT:
        errors.append(validation_error(
            'oneshot_startup_probe',
            'oneshot units may not have startup probes',
            *unit_path,
            'health',
        ))

    return errors
