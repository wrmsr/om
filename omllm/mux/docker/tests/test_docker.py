import asyncio

import pytest

from ...types.errors import DockerError
from ...types.specs import ContainerLifecycleMode
from ...types.specs import DockerExecutionTarget
from ...types.specs import DockerMount
from ..commands import build_docker_create_argv
from ..commands import build_docker_exec_argv
from ..commands import build_docker_list_files_argv
from ..commands import build_docker_read_file_argv
from ..pathmap import ContainerPathMapper
from ..runner import ContainerManager
from ..runner import DockerCli
from ..runner import DockerCommandResult


##


class _RecordingDockerCli(DockerCli):
    def __init__(self, responses=None) -> None:
        super().__init__()

        self.calls: list[tuple[str, ...]] = []
        self._responses = list(responses or [])

    async def run(self, argv, *, timeout_s: float = 30.) -> DockerCommandResult:
        self.calls.append(tuple(argv))
        if self._responses:
            rc, out, err = self._responses.pop(0)
            return DockerCommandResult(argv=tuple(argv), returncode=rc, stdout=out, stderr=err)
        return DockerCommandResult(argv=tuple(argv), returncode=0, stdout=b'', stderr=b'')


def test_docker_command_builders():
    target = DockerExecutionTarget(
        container='dev-box-1',
        image='om-dockerdev:latest',
        lifecycle_mode=ContainerLifecycleMode.EPHEMERAL_SESSION,
        user='agent',
        workdir='/work/repo',
        mounts=(
            DockerMount(source='/host/repo', target='/work/repo'),
            DockerMount(source='/host/claude', target='/home/agent/.claude', read_only=True),
        ),
        env_passthrough=('ANTHROPIC_API_KEY', 'OPENAI_API_KEY'),
        env={'TERM': 'xterm-256color'},
        network='bridge',
    )

    create = build_docker_create_argv(target, label_session_id='sess-1')
    assert create[:4] == ['docker', 'create', '--init', '--name']
    assert 'dev-box-1' in create
    assert '-v' in create
    assert '/host/claude:/home/agent/.claude:ro' in create
    # Env passthrough passes NAME only, never NAME=VALUE
    idx = create.index('ANTHROPIC_API_KEY')
    assert create[idx - 1] == '-e'
    assert create[-3:] == ['sleep', 'om-dockerdev:latest', 'infinity']

    ex = build_docker_exec_argv(target, ['claude', '--version'], tty=True, env={'FOO': 'bar'})
    assert ex[:4] == ['docker', 'exec', '-i', '-t']
    assert '--' not in ex
    assert ex[-3:] == ['dev-box-1', 'claude', '--version']
    assert 'FOO=bar' in ex

    rd = build_docker_read_file_argv(target, '/home/agent/.claude/sess.jsonl', offset=128)
    assert rd[-4:] == ['tail', '-c', '+129', '/home/agent/.claude/sess.jsonl']

    ls = build_docker_list_files_argv(target, '/home/agent/.claude/projects', pattern='*.jsonl')
    assert ls[-2:] == ['/home/agent/.claude/projects', '*.jsonl']


def test_container_path_mapper():
    mapper = ContainerPathMapper([
        DockerMount(source='/home/user/code', target='/work'),
        DockerMount(source='/home/user/.claude-box', target='/home/agent/.claude'),
        DockerMount(source='/home/user/special', target='/work/special'),
    ])

    assert mapper.container_to_host('/home/agent/.claude/projects/a/s.jsonl') == (
        '/home/user/.claude-box/projects/a/s.jsonl'
    )
    # Longest prefix wins
    assert mapper.container_to_host('/work/special/foo.py') == '/home/user/special/foo.py'
    assert mapper.container_to_host('/work/other.py') == '/home/user/code/other.py'
    assert mapper.container_to_host('/var/unmounted.jsonl') is None

    assert mapper.host_to_container('/home/user/special/foo.py') == '/work/special/foo.py'
    assert mapper.host_to_container('/etc/hosts') is None


def test_container_manager_attach_and_ephemeral():
    async def run():
        # Attach existing: running
        cli = _RecordingDockerCli([(0, b'true\n', b'')])
        mgr = ContainerManager(cli)
        t_attach = DockerExecutionTarget(container='dev1')
        prep = await mgr.prepare('s1', t_attach)
        assert not prep.owned
        await mgr.teardown(prep)
        assert len(cli.calls) == 1  # Does not stop or rm attached container

        # Attach existing: stopped raises DockerError
        cli_stopped = _RecordingDockerCli([(0, b'false\n', b'')])
        mgr_stopped = ContainerManager(cli_stopped)
        with pytest.raises(DockerError):
            await mgr_stopped.prepare('s1', t_attach)

        # Ephemeral session: create -> start -> stop -> rm
        cli_eph = _RecordingDockerCli([
            (0, b'cid123\n', b''),
            (0, b'dev-eph\n', b''),
            (0, b'dev-eph\n', b''),
            (0, b'dev-eph\n', b''),
        ])
        mgr_eph = ContainerManager(cli_eph)
        t_eph = DockerExecutionTarget(
            container='dev-eph',
            image='om-dockerdev:latest',
            lifecycle_mode=ContainerLifecycleMode.EPHEMERAL_SESSION,
        )
        prep_eph = await mgr_eph.prepare('s2', t_eph)
        assert prep_eph.owned
        await mgr_eph.teardown(prep_eph)
        assert [c[1] for c in cli_eph.calls] == ['create', 'start', 'stop', 'rm']

    asyncio.run(run())
