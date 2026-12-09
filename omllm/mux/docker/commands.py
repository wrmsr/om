"""
Pure argv builders for Docker CLI operations used by `omllm.mux`.

Secrets listed in `target.env_passthrough` are forwarded by name only (`-e NAME`) so their values never appear in
constructed argv or logs (matching `x/mini_agent_eval`). `docker exec` omits `--` before the container name because
docker stops flag parsing at the first positional argument.
"""
import typing as ta

from omcore import check

from ..types.specs import DockerExecutionTarget


##


def build_docker_create_argv(
        target: DockerExecutionTarget,
        *,
        label_session_id: str | None = None,
) -> list[str]:
    check.non_empty_str(target.container)
    image = check.non_empty_str(target.image, 'DockerExecutionTarget.image is required for EPHEMERAL_SESSION')

    argv: list[str] = [
        target.docker_bin,
        'create',
        '--init',
        '--name',
        target.container,
        '--label',
        'omllm.mux=true',
    ]

    if label_session_id is not None:
        argv.extend(['--label', f'omllm.mux.session_id={label_session_id}'])

    if target.workdir is not None:
        argv.extend(['--workdir', target.workdir])

    if target.user is not None:
        argv.extend(['--user', target.user])

    if target.network is not None:
        argv.extend(['--network', target.network])

    for mount in target.mounts:
        spec = f'{mount.source}:{mount.target}'
        if mount.read_only:
            spec += ':ro'
        argv.extend(['-v', spec])

    for name in target.env_passthrough:
        argv.extend(['-e', name])

    for k, v in target.env.items():
        argv.extend(['-e', f'{k}={v}'])

    argv.extend(target.extra_create_flags)

    argv.extend([
        '--entrypoint',
        'sleep',
        image,
        'infinity',
    ])
    return argv


def build_docker_start_argv(target: DockerExecutionTarget) -> list[str]:
    return [target.docker_bin, 'start', target.container]


def build_docker_stop_argv(
        target: DockerExecutionTarget,
        *,
        timeout_s: int = 5,
) -> list[str]:
    return [target.docker_bin, 'stop', '-t', str(timeout_s), target.container]


def build_docker_rm_argv(
        target: DockerExecutionTarget,
        *,
        force: bool = True,
) -> list[str]:
    argv = [target.docker_bin, 'rm']
    if force:
        argv.append('-f')
    argv.append(target.container)
    return argv


def build_docker_inspect_running_argv(target: DockerExecutionTarget) -> list[str]:
    return [
        target.docker_bin,
        'inspect',
        '-f',
        '{{.State.Running}}',
        target.container,
    ]


def build_docker_exec_argv(
        target: DockerExecutionTarget,
        cmd: ta.Sequence[str],
        *,
        interactive: bool = True,
        tty: bool = False,
        cwd: str | None = None,
        env: ta.Mapping[str, str] | None = None,
        include_target_env: bool = True,
) -> list[str]:
    check.not_empty(cmd)
    argv: list[str] = [target.docker_bin, 'exec']

    if interactive:
        argv.append('-i')
    if tty:
        argv.append('-t')

    argv.extend(target.extra_exec_flags)

    effective_cwd = cwd if cwd is not None else target.workdir
    if effective_cwd is not None:
        argv.extend(['-w', effective_cwd])

    if target.user is not None:
        argv.extend(['-u', target.user])

    if include_target_env:
        for name in target.env_passthrough:
            argv.extend(['-e', name])

        for k, v in target.env.items():
            argv.extend(['-e', f'{k}={v}'])

    if env:
        for k, v in env.items():
            argv.extend(['-e', f'{k}={v}'])

    argv.extend([target.container, *cmd])
    return argv


def build_docker_read_file_argv(
        target: DockerExecutionTarget,
        container_path: str,
        *,
        offset: int = 0,
) -> list[str]:
    """Read bytes from `container_path` starting at 0-based byte `offset`."""

    check.arg(offset >= 0)
    # `tail -c +N` uses 1-based byte offsets.
    cmd = ['tail', '-c', f'+{offset + 1}', container_path]
    return build_docker_exec_argv(
        target,
        cmd,
        interactive=False,
        tty=False,
        include_target_env=False,
    )


def build_docker_list_files_argv(
        target: DockerExecutionTarget,
        container_dir: str,
        *,
        pattern: str = '*.jsonl',
) -> list[str]:
    """List matching files with mtime and size as `<mtime> <size> <path>` lines inside the container."""

    py_or_sh = (
        'if [ -d "$1" ]; then '
        'find "$1" -type f -name "$2" -printf "%T@ %s %p\\n" 2>/dev/null || '
        'find "$1" -type f -name "$2" -exec stat -c "%Y %s %n" {} + 2>/dev/null; '
        'fi'
    )
    cmd = ['sh', '-c', py_or_sh, '_', container_dir, pattern]
    return build_docker_exec_argv(
        target,
        cmd,
        interactive=False,
        tty=False,
        include_target_env=False,
    )
