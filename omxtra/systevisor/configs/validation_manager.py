# @om-lite
# ruff: noqa: UP006 UP007 UP045
import logging
import os.path
import typing as ta

from ..utils.identities import has_nul
from ..utils.identities import is_valid_name
from .diagnostics import ConfigDiagnostic
from .models import Config
from .validation_common import is_finite_number
from .validation_common import is_loopback_host
from .validation_common import validation_error


##


def validate_manager_and_api(config: Config) -> ta.List[ConfigDiagnostic]:
    errors: ta.List[ConfigDiagnostic] = []

    if config.schema_version != 1:
        errors.append(validation_error(
            'unsupported_schema_version',
            f'unsupported schema version: {config.schema_version}',
            'schema_version',
        ))

    manager = config.manager
    if not is_valid_name(manager.identifier):
        errors.append(validation_error(
            'invalid_identifier',
            f'invalid manager identifier: {manager.identifier!r}',
            'manager',
            'identifier',
        ))

    if manager.umask < 0 or manager.umask > 0o777:
        errors.append(validation_error(
            'invalid_umask',
            f'invalid manager umask: {manager.umask!r}',
            'manager',
            'umask',
        ))

    if manager.retained_child_log_runs < 0:
        errors.append(validation_error(
            'invalid_child_log_retention',
            'manager retained_child_log_runs must be non-negative',
            'manager',
            'retained_child_log_runs',
        ))

    if manager.min_fds < 0 or manager.min_procs < 0:
        errors.append(validation_error(
            'invalid_resource_minimum',
            'manager min_fds and min_procs must be non-negative',
            'manager',
        ))

    if (
            not is_finite_number(manager.observation.interval_secs) or
            manager.observation.interval_secs <= 0 or
            manager.observation.retained_runs < 0
    ):
        errors.append(validation_error(
            'invalid_observation_policy',
            'observation interval_secs must be positive and retained_runs must be non-negative',
            'manager',
            'observation',
        ))

    self_update = manager.self_update
    if (
            not is_finite_number(self_update.probe_timeout_secs) or
            not is_finite_number(self_update.quiesce_timeout_secs) or
            not is_finite_number(self_update.response_grace_secs) or
            self_update.probe_timeout_secs <= 0 or
            self_update.quiesce_timeout_secs < 0 or
            self_update.response_grace_secs < 0
    ):
        errors.append(validation_error(
            'invalid_self_update_policy',
            'self-update probe timeout must be positive and quiesce/response grace timeouts must be non-negative',
            'manager',
            'self_update',
        ))

    cgroup_root = manager.cgroups.root
    if cgroup_root is not None and (not cgroup_root or has_nul(cgroup_root) or not cgroup_root.startswith('/')):
        errors.append(validation_error(
            'invalid_cgroup_root',
            'manager cgroup root must be a NUL-free absolute path',
            'manager',
            'cgroups',
            'root',
        ))

    if manager.process_title is not None and has_nul(manager.process_title):
        errors.append(validation_error(
            'invalid_process_title',
            'manager process title may not contain NUL',
            'manager',
            'process_title',
        ))

    if manager.pid_file is not None and (not manager.pid_file or has_nul(manager.pid_file)):
        errors.append(validation_error(
            'invalid_pid_file',
            'manager pid_file must be non-empty and NUL-free',
            'manager',
            'pid_file',
        ))

    if manager.state_directory is not None and (not manager.state_directory or has_nul(manager.state_directory)):
        errors.append(validation_error(
            'invalid_state_directory',
            'manager state_directory must be non-empty and NUL-free',
            'manager',
            'state_directory',
        ))

    if manager.working_directory is not None and (not manager.working_directory or has_nul(manager.working_directory)):
        errors.append(validation_error(
            'invalid_working_directory',
            'manager working_directory must be non-empty and NUL-free',
            'manager',
            'working_directory',
        ))

    if manager.user is not None and (not manager.user or has_nul(manager.user)):
        errors.append(validation_error(
            'invalid_manager_user',
            'manager user must be non-empty and NUL-free',
            'manager',
            'user',
        ))

    if manager.group is not None and (not manager.group or has_nul(manager.group)):
        errors.append(validation_error(
            'invalid_manager_group',
            'manager group must be non-empty and NUL-free',
            'manager',
            'group',
        ))

    if (
            manager.child_log_directory is not None and
            (has_nul(manager.child_log_directory) or not os.path.isabs(manager.child_log_directory))
    ):
        errors.append(validation_error(
            'invalid_child_log_directory',
            'manager child_log_directory must be a NUL-free absolute path',
            'manager',
            'child_log_directory',
        ))

    manager_log_level = logging.getLevelName(manager.log.level.upper())
    if not isinstance(manager_log_level, int):
        errors.append(validation_error(
            'invalid_log_level',
            f'invalid manager log level: {manager.log.level!r}',
            'manager',
            'log',
            'level',
        ))
    if manager.log.file is not None and (not manager.log.file or has_nul(manager.log.file)):
        errors.append(validation_error(
            'invalid_log_file',
            'manager log file must be non-empty and NUL-free',
            'manager',
            'log',
            'file',
        ))
    if manager.log.max_bytes < 0 or manager.log.backups < 0:
        errors.append(validation_error(
            'invalid_manager_log_limit',
            'manager log max_bytes and backups must be non-negative',
            'manager',
            'log',
        ))

    api = config.api
    if api.unix_socket is not None and (not api.unix_socket or has_nul(api.unix_socket)):
        errors.append(validation_error(
            'invalid_unix_socket',
            'api unix_socket must be non-empty and NUL-free',
            'api',
            'unix_socket',
        ))
    if (api.tcp_host is None) != (api.tcp_port is None):
        errors.append(validation_error(
            'incomplete_tcp_listener',
            'api tcp_host and tcp_port must be set together',
            'api',
        ))
    if (
            api.tcp_host is not None and
            not api.allow_remote and
            not is_loopback_host(api.tcp_host)
    ):
        errors.append(validation_error(
            'remote_api_not_allowed',
            (
                f'api tcp_host {api.tcp_host!r} is reachable beyond loopback and the control API has no '
                f'authentication: anyone who can connect can stop every unit or replace the manager. Set api '
                f'allow_remote to accept that'
            ),
            'api',
            'tcp_host',
        ))
    elif api.tcp_host is not None and has_nul(api.tcp_host):
        errors.append(validation_error(
            'invalid_tcp_host',
            'api tcp_host must be NUL-free',
            'api',
            'tcp_host',
        ))
    if api.tcp_port is not None and not 0 < api.tcp_port < 65536:
        errors.append(validation_error(
            'invalid_tcp_port',
            f'invalid api tcp port: {api.tcp_port}',
            'api',
            'tcp_port',
        ))
    if not 0 <= api.unix_socket_mode <= 0o777:
        errors.append(validation_error(
            'invalid_unix_socket_mode',
            f'invalid api unix socket mode: {api.unix_socket_mode!r}',
            'api',
            'unix_socket_mode',
        ))
    if api.event_backlog < 1 or api.stream_queue_bytes < 1:
        errors.append(validation_error(
            'invalid_api_buffer_limit',
            'api event_backlog and stream_queue_bytes must be positive',
            'api',
        ))

    return errors
