# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from ..utils.identities import has_nul
from ..utils.identities import is_valid_name
from ..utils.signals import SignalNameError
from ..utils.signals import normalize_signal_name
from ..utils.signals import signal_is_catchable
from .diagnostics import ConfigDiagnostic
from .models import Config
from .models import OutputMode
from .models import StdinMode
from .models import UnitConfig
from .validation_common import is_finite_number
from .validation_common import validation_error
from .validation_health import validate_unit_health


##


_VALIDATION_UNITS_MAX_REPLICAS = 10_000


def _validate_unit_resources(
        unit_path: ta.Tuple[str, ...],
        unit: UnitConfig,
        cgroup_root: ta.Optional[str],
        errors: ta.List[ConfigDiagnostic],
) -> None:
    cgroup = unit.resources.cgroup
    if cgroup.enabled and cgroup_root is None:
        errors.append(validation_error(
            'missing_cgroup_root',
            'cgroup-enabled units require manager.cgroups.root',
            *unit_path,
            'resources',
            'cgroup',
        ))
    if not cgroup.enabled and any(value is not None for value in (
            cgroup.cpu_weight,
            cgroup.cpu_quota_usec,
            cgroup.memory_low_bytes,
            cgroup.memory_high_bytes,
            cgroup.memory_max_bytes,
            cgroup.pids_max,
    )):
        errors.append(validation_error(
            'disabled_cgroup_policy',
            'cgroup resource controls require enabled=true',
            *unit_path,
            'resources',
            'cgroup',
        ))
    if cgroup.cpu_weight is not None and not 1 <= cgroup.cpu_weight <= 10_000:
        errors.append(validation_error(
            'invalid_cgroup_cpu_weight',
            'cgroup cpu_weight must be between 1 and 10000',
            *unit_path,
            'resources',
            'cgroup',
            'cpu_weight',
        ))
    if cgroup.cpu_quota_usec is not None and cgroup.cpu_quota_usec <= 0:
        errors.append(validation_error(
            'invalid_cgroup_cpu_quota',
            'cgroup cpu_quota_usec must be positive',
            *unit_path,
            'resources',
            'cgroup',
            'cpu_quota_usec',
        ))
    if not 1_000 <= cgroup.cpu_period_usec <= 1_000_000:
        errors.append(validation_error(
            'invalid_cgroup_cpu_period',
            'cgroup cpu_period_usec must be between 1000 and 1000000',
            *unit_path,
            'resources',
            'cgroup',
            'cpu_period_usec',
        ))
    if any(value is not None and value < 0 for value in (
            cgroup.memory_low_bytes,
            cgroup.memory_high_bytes,
            cgroup.memory_max_bytes,
    )):
        errors.append(validation_error(
            'invalid_cgroup_memory_limit',
            'cgroup memory limits must be non-negative',
            *unit_path,
            'resources',
            'cgroup',
        ))
    if cgroup.pids_max is not None and cgroup.pids_max < 1:
        errors.append(validation_error(
            'invalid_cgroup_pids_limit',
            'cgroup pids_max must be positive',
            *unit_path,
            'resources',
            'cgroup',
            'pids_max',
        ))

    namespaces = unit.resources.namespaces
    if namespaces.hostname is not None and not namespaces.uts:
        errors.append(validation_error(
            'namespace_hostname_without_uts',
            'namespace hostname requires uts=true',
            *unit_path,
            'resources',
            'namespaces',
            'hostname',
        ))
    if namespaces.hostname is not None and (
            not namespaces.hostname or
            has_nul(namespaces.hostname) or
            len(namespaces.hostname.encode('utf-8')) > 64
    ):
        errors.append(validation_error(
            'invalid_namespace_hostname',
            'namespace hostname must be non-empty, NUL-free, and at most 64 UTF-8 bytes',
            *unit_path,
            'resources',
            'namespaces',
            'hostname',
        ))
    if len(set(unit.resources.inherited_sockets)) != len(unit.resources.inherited_sockets):
        errors.append(validation_error(
            'duplicate_inherited_socket',
            'inherited socket names must be unique within a unit',
            *unit_path,
            'resources',
            'inherited_sockets',
        ))
    for socket_name in unit.resources.inherited_sockets:
        if not is_valid_name(socket_name):
            errors.append(validation_error(
                'invalid_inherited_socket_name',
                f'invalid inherited socket name: {socket_name!r}',
                *unit_path,
                'resources',
                'inherited_sockets',
            ))


def _validate_unit_signals(
        unit_path: ta.Tuple[str, ...],
        unit: UnitConfig,
        errors: ta.List[ConfigDiagnostic],
) -> None:
    for field_name, signal_name in (
            ('signal', unit.stop.signal),
            ('kill_signal', unit.stop.kill_signal),
    ):
        try:
            normalize_signal_name(signal_name)
        except (SignalNameError, ValueError):
            errors.append(validation_error(
                'invalid_stop_signal',
                f'invalid stop signal: {signal_name!r}',
                *unit_path,
                'stop',
                field_name,
            ))

    forwarded_inputs: ta.Set[str] = set()
    for incoming, outgoing in unit.signals.forward.items():
        incoming_valid = True
        try:
            normalized_incoming = normalize_signal_name(incoming)
            incoming_catchable = signal_is_catchable(incoming)
        except (SignalNameError, ValueError):
            incoming_valid = False
            normalized_incoming = incoming.upper()
            incoming_catchable = False
            errors.append(validation_error(
                'invalid_forward_signal',
                f'invalid incoming signal: {incoming!r}',
                *unit_path,
                'signals',
                'forward',
                incoming,
            ))
        try:
            normalize_signal_name(outgoing)
        except (SignalNameError, ValueError):
            errors.append(validation_error(
                'invalid_forward_signal',
                f'invalid outgoing signal: {outgoing!r}',
                *unit_path,
                'signals',
                'forward',
                incoming,
            ))
        if incoming_valid and (
                normalized_incoming in {'CHLD', 'TERM', 'INT', 'HUP', 'QUIT'} or
                not incoming_catchable
        ):
            errors.append(validation_error(
                'reserved_forward_signal',
                f'incoming signal is reserved by the manager: {incoming!r}',
                *unit_path,
                'signals',
                'forward',
                incoming,
            ))
        if normalized_incoming in forwarded_inputs:
            errors.append(validation_error(
                'duplicate_forward_signal',
                f'incoming signal is configured more than once: {normalized_incoming}',
                *unit_path,
                'signals',
                'forward',
                incoming,
            ))
        forwarded_inputs.add(normalized_incoming)


def validate_units(config: Config) -> ta.List[ConfigDiagnostic]:
    errors: ta.List[ConfigDiagnostic] = []
    cgroup_root = config.manager.cgroups.root

    for unit_name, unit in config.units.items():
        unit_path = ('units', unit_name)
        if not is_valid_name(unit_name):
            errors.append(validation_error(
                'invalid_unit_name',
                f'invalid unit name: {unit_name!r}',
                *unit_path,
            ))

        if not unit.exec.argv:
            errors.append(validation_error(
                'empty_argv',
                'exec argv must contain at least one item',
                *unit_path,
                'exec',
                'argv',
            ))
        elif any(not isinstance(argument, str) or has_nul(argument) for argument in unit.exec.argv):
            errors.append(validation_error(
                'invalid_argv',
                'exec argv items must be NUL-free strings',
                *unit_path,
                'exec',
                'argv',
            ))
        elif not unit.exec.argv[0]:
            errors.append(validation_error(
                'invalid_argv',
                'exec argv[0] must be non-empty',
                *unit_path,
                'exec',
                'argv',
            ))

        if unit.exec.executable is not None and (not unit.exec.executable or has_nul(unit.exec.executable)):
            errors.append(validation_error(
                'invalid_executable',
                'exec executable must be non-empty and NUL-free',
                *unit_path,
                'exec',
                'executable',
            ))
        if (
                unit.exec.working_directory is not None and
                (not unit.exec.working_directory or has_nul(unit.exec.working_directory))
        ):
            errors.append(validation_error(
                'invalid_working_directory',
                'exec working_directory must be non-empty and NUL-free',
                *unit_path,
                'exec',
                'working_directory',
            ))
        for env_key, env_val in unit.exec.environment.items():
            if not env_key or '=' in env_key or has_nul(env_key) or has_nul(env_val):
                errors.append(validation_error(
                    'invalid_environment',
                    f'invalid environment variable entry: {env_key!r}',
                    *unit_path,
                    'exec',
                    'environment',
                    env_key,
                ))

        if unit.replicas < 1 or unit.replicas > _VALIDATION_UNITS_MAX_REPLICAS:
            errors.append(validation_error(
                'invalid_replicas',
                f'replicas must be between 1 and {_VALIDATION_UNITS_MAX_REPLICAS}',
                *unit_path,
                'replicas',
            ))
        if unit.replica_start < 0:
            errors.append(validation_error(
                'invalid_replica_start',
                'replica_start must be non-negative',
                *unit_path,
                'replica_start',
            ))
        if unit.exec.umask is not None and not 0 <= unit.exec.umask <= 0o777:
            errors.append(validation_error(
                'invalid_umask',
                f'invalid exec umask: {unit.exec.umask!r}',
                *unit_path,
                'exec',
                'umask',
            ))

        if unit.identity.user is not None and unit.identity.uid is not None:
            errors.append(validation_error(
                'ambiguous_user',
                'identity user and uid are mutually exclusive',
                *unit_path,
                'identity',
            ))
        if unit.identity.user is not None and (not unit.identity.user or has_nul(unit.identity.user)):
            errors.append(validation_error(
                'invalid_identity_user',
                'identity user must be non-empty and NUL-free',
                *unit_path,
                'identity',
                'user',
            ))
        if unit.identity.uid is not None and unit.identity.uid < 0:
            errors.append(validation_error(
                'invalid_identity_uid',
                'identity uid must be non-negative',
                *unit_path,
                'identity',
                'uid',
            ))
        if unit.identity.group is not None and unit.identity.gid is not None:
            errors.append(validation_error(
                'ambiguous_group',
                'identity group and gid are mutually exclusive',
                *unit_path,
                'identity',
            ))
        if unit.identity.group is not None and (not unit.identity.group or has_nul(unit.identity.group)):
            errors.append(validation_error(
                'invalid_identity_group',
                'identity group must be non-empty and NUL-free',
                *unit_path,
                'identity',
                'group',
            ))
        if unit.identity.gid is not None and unit.identity.gid < 0:
            errors.append(validation_error(
                'invalid_identity_gid',
                'identity gid must be non-negative',
                *unit_path,
                'identity',
                'gid',
            ))

        if (
                not is_finite_number(unit.restart.start_secs) or
                unit.restart.start_secs < 0 or
                unit.restart.start_retries < 0
        ):
            errors.append(validation_error(
                'invalid_start_policy',
                'start_secs and start_retries must be non-negative',
                *unit_path,
                'restart',
            ))
        if (
                not is_finite_number(unit.restart.backoff_initial_secs) or
                not is_finite_number(unit.restart.backoff_multiplier) or
                not is_finite_number(unit.restart.backoff_max_secs) or
                unit.restart.backoff_initial_secs < 0 or
                unit.restart.backoff_multiplier < 1 or
                unit.restart.backoff_max_secs < unit.restart.backoff_initial_secs
        ):
            errors.append(validation_error(
                'invalid_backoff_policy',
                'backoff values must be non-negative, non-decreasing, and use a multiplier of at least one',
                *unit_path,
                'restart',
            ))
        if not is_finite_number(unit.stop.timeout_secs) or unit.stop.timeout_secs < 0:
            errors.append(validation_error(
                'invalid_stop_timeout',
                'stop timeout must be non-negative',
                *unit_path,
                'stop',
                'timeout_secs',
            ))

        _validate_unit_resources(unit_path, unit, cgroup_root, errors)

        if unit.stdio.stdin.mode is StdinMode.FILE and (
                not unit.stdio.stdin.file or has_nul(unit.stdio.stdin.file)
        ):
            errors.append(validation_error(
                'missing_input_file',
                'file stdin mode requires a non-empty NUL-free file',
                *unit_path,
                'stdio',
                'stdin',
            ))
        for channel_name, output in (('stdout', unit.stdio.stdout), ('stderr', unit.stdio.stderr)):
            if output.file is not None and (not output.file or has_nul(output.file)):
                errors.append(validation_error(
                    'invalid_output_file',
                    'output file must be non-empty and NUL-free',
                    *unit_path,
                    'stdio',
                    channel_name,
                    'file',
                ))
            if (
                    output.mode is OutputMode.FILE and
                    output.file is None and
                    config.manager.child_log_directory is None
            ):
                errors.append(validation_error(
                    'missing_output_file',
                    'file output mode requires a file or manager child_log_directory',
                    *unit_path,
                    'stdio',
                    channel_name,
                ))
            if min(output.max_bytes, output.backups, output.back_buffer_bytes) < 0:
                errors.append(validation_error(
                    'invalid_output_limit',
                    'output limits must be non-negative',
                    *unit_path,
                    'stdio',
                    channel_name,
                ))

        _validate_unit_signals(unit_path, unit, errors)

        dependency_names = set(unit.dependencies.requires)
        dependency_names.update(unit.dependencies.wants)
        dependency_names.update(unit.dependencies.after)
        dependency_names.update(unit.dependencies.before)
        for dependency_name in sorted(dependency_names):
            if dependency_name not in config.units:
                errors.append(validation_error(
                    'unknown_dependency',
                    f'unknown unit dependency: {dependency_name!r}',
                    *unit_path,
                    'dependencies',
                ))
            elif dependency_name == unit_name:
                errors.append(validation_error(
                    'self_dependency',
                    'a unit may not depend on itself',
                    *unit_path,
                    'dependencies',
                ))

        errors.extend(validate_unit_health(unit_name, unit))

    return errors
