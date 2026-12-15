import os.path
import sys
import typing as ta

from omcore import check

from ..types.errors import PresetNotFoundError
from ..types.specs import AcpDriverConfig
from ..types.specs import DriverConfig
from ..types.specs import ExecutionTarget
from ..types.specs import HarnessPreset
from ..types.specs import LocalExecutionTarget
from ..types.specs import SessionSpec
from ..types.specs import TuiDriverConfig


##


def build_default_presets(*, python_exe: str | None = None) -> list[HarnessPreset]:
    py = python_exe or sys.executable

    return [
        # Real harness presets (ACP & TUI/tmux/PTY)
        HarnessPreset(
            name='claude-acp',
            title='Claude Code (ACP)',
            description='Claude Code driven via Agent Client Protocol (@agentclientprotocol/claude-agent-acp).',
            harness='claude',
            driver_kind='acp',
            default_argv=('claude-agent-acp',),
        ),
        HarnessPreset(
            name='codex-acp',
            title='Codex CLI (ACP)',
            description='OpenAI Codex driven via Agent Client Protocol (codex-acp).',
            harness='codex',
            driver_kind='acp',
            default_argv=('codex-acp',),
        ),
        HarnessPreset(
            name='claude-tmux',
            title='Claude Code (tmux + JSONL)',
            description='Unmodified Claude Code interactive CLI in tmux with VT100 screen analysis & JSONL tailing.',
            harness='claude',
            driver_kind='tmux',
            default_argv=('claude',),
            analyzer='claude',
            log_parser='claude',
            default_log_root='~/.claude/projects',
        ),
        HarnessPreset(
            name='codex-tmux',
            title='Codex CLI (tmux + JSONL)',
            description='Unmodified Codex interactive CLI in tmux with VT100 screen analysis & rollout JSONL tailing.',
            harness='codex',
            driver_kind='tmux',
            default_argv=('codex',),
            analyzer='codex',
            log_parser='codex',
            default_log_root='~/.codex/sessions',
        ),
        HarnessPreset(
            name='claude-pty',
            title='Claude Code (PTY + JSONL)',
            description='Unmodified Claude Code interactive CLI in a direct PTY with screen analysis & JSONL tailing.',
            harness='claude',
            driver_kind='pty',
            default_argv=('claude',),
            analyzer='claude',
            log_parser='claude',
            default_log_root='~/.claude/projects',
        ),
        HarnessPreset(
            name='codex-pty',
            title='Codex CLI (PTY + JSONL)',
            description='Unmodified Codex interactive CLI in a direct PTY with screen analysis & JSONL tailing.',
            harness='codex',
            driver_kind='pty',
            default_argv=('codex',),
            analyzer='codex',
            log_parser='codex',
            default_log_root='~/.codex/sessions',
        ),
        HarnessPreset(
            name='pi-tmux',
            title='Pi Coding Agent (tmux)',
            description='pi-mono interactive CLI driven via tmux with generic VT100 screen analysis.',
            harness='pi',
            driver_kind='tmux',
            default_argv=('pi',),
            analyzer='generic',
        ),
        HarnessPreset(
            name='blackbox-tmux',
            title='Generic TUI Harness (tmux)',
            description='Arbitrary blackbox TUI CLI driven via tmux + VT100 screen diffing (no ACP/JSONL needed).',
            harness='generic',
            driver_kind='tmux',
            default_argv=('bash',),
            analyzer='generic',
        ),

        # Built-in fake harnesses for local dev, demos, and testing without external CLIs or API keys
        HarnessPreset(
            name='fake-claude-acp',
            title='Fake Claude (ACP)',
            description='Built-in realistic Claude ACP server with streaming, thinking, tool calls, diffs & approvals.',
            harness='claude',
            driver_kind='acp',
            default_argv=(py, '-m', 'omllm.mux.fakes.claude', '--acp'),
            is_fake=True,
        ),
        HarnessPreset(
            name='fake-codex-acp',
            title='Fake Codex (ACP)',
            description='Built-in realistic Codex ACP server with streaming, plans, tools & approvals.',
            harness='codex',
            driver_kind='acp',
            default_argv=(py, '-m', 'omllm.mux.fakes.codex', '--acp'),
            is_fake=True,
        ),
        HarnessPreset(
            name='fake-claude-tmux',
            title='Fake Claude (tmux + JSONL)',
            description='Built-in interactive Claude TUI running in tmux and writing real Claude JSONL session logs.',
            harness='claude',
            driver_kind='tmux',
            default_argv=(py, '-m', 'omllm.mux.fakes.claude'),
            analyzer='claude',
            log_parser='claude',
            is_fake=True,
        ),
        HarnessPreset(
            name='fake-codex-tmux',
            title='Fake Codex (tmux + JSONL)',
            description='Built-in interactive Codex TUI running in tmux and writing real Codex rollout JSONL logs.',
            harness='codex',
            driver_kind='tmux',
            default_argv=(py, '-m', 'omllm.mux.fakes.codex'),
            analyzer='codex',
            log_parser='codex',
            is_fake=True,
        ),
        HarnessPreset(
            name='fake-claude-pty',
            title='Fake Claude (PTY + JSONL)',
            description='Built-in interactive Claude TUI running in a direct PTY and writing real Claude JSONL logs.',
            harness='claude',
            driver_kind='pty',
            default_argv=(py, '-m', 'omllm.mux.fakes.claude'),
            analyzer='claude',
            log_parser='claude',
            is_fake=True,
        ),
        HarnessPreset(
            name='fake-codex-pty',
            title='Fake Codex (PTY + JSONL)',
            description='Built-in interactive Codex TUI in a direct PTY writing real Codex rollout JSONL logs.',
            harness='codex',
            driver_kind='pty',
            default_argv=(py, '-m', 'omllm.mux.fakes.codex'),
            analyzer='codex',
            log_parser='codex',
            is_fake=True,
        ),
        HarnessPreset(
            name='fake-blackbox-tmux',
            title='Fake Blackbox TUI (tmux)',
            description='Built-in arbitrary blackbox TUI harness (no ACP, no JSONL) driven purely via tmux + VT100.',
            harness='generic',
            driver_kind='tmux',
            default_argv=(py, '-m', 'omllm.mux.fakes.blackbox'),
            analyzer='generic',
            is_fake=True,
        ),
        HarnessPreset(
            name='fake-blackbox-pty',
            title='Fake Blackbox TUI (PTY)',
            description='Built-in arbitrary blackbox TUI harness (no ACP, no JSONL) driven purely via PTY + VT100.',
            harness='generic',
            driver_kind='pty',
            default_argv=(py, '-m', 'omllm.mux.fakes.blackbox'),
            analyzer='generic',
            is_fake=True,
        ),
    ]


class PresetRegistry:
    def __init__(self, presets: ta.Sequence[HarnessPreset] | None = None) -> None:
        super().__init__()

        items = build_default_presets() if presets is None else list(presets)
        self._presets: dict[str, HarnessPreset] = {p.name: p for p in items}

    def list(self) -> list[HarnessPreset]:
        return list(self._presets.values())

    def get(self, name: str) -> HarnessPreset:
        if (preset := self._presets.get(name)) is None:
            raise PresetNotFoundError(name)
        return preset

    def register(self, preset: HarnessPreset) -> None:
        self._presets[preset.name] = preset

    def build_spec(
            self,
            preset_name: str,
            *,
            name: str,
            cwd: str,
            argv: ta.Sequence[str] | None = None,
            env: ta.Mapping[str, str] | None = None,
            target: ExecutionTarget | None = None,
            log_root: str | None = None,
            tmux_socket: str | None = None,
            model: str | None = None,
            tags: ta.Sequence[str] = (),
            auto_notify: bool = True,
    ) -> SessionSpec:
        preset = self.get(preset_name)
        check.non_empty_str(name)
        check.non_empty_str(cwd)

        merged_env = dict(preset.default_env)
        if env:
            merged_env.update(env)

        resolved_argv = tuple(argv) if argv else tuple(preset.default_argv)
        resolved_target = target if target is not None else LocalExecutionTarget()

        resolved_log_root = log_root if log_root is not None else preset.default_log_root
        if (
            resolved_log_root is not None and
            isinstance(resolved_target, LocalExecutionTarget) and
            resolved_log_root.startswith('~')
        ):
            resolved_log_root = os.path.expanduser(resolved_log_root)

        driver: DriverConfig
        if preset.driver_kind == 'acp':
            driver = AcpDriverConfig(
                argv=resolved_argv,
                env=merged_env,
            )
        else:
            driver = TuiDriverConfig(
                argv=resolved_argv,
                transport='tmux' if preset.driver_kind == 'tmux' else 'pty',
                env=merged_env,
                analyzer=preset.analyzer or 'generic',
                log_parser=preset.log_parser,
                log_root=resolved_log_root,
                tmux_socket=tmux_socket,
            )

        return SessionSpec(
            name=name,
            harness=preset.harness,
            driver_kind=preset.driver_kind,
            cwd=cwd,
            driver=driver,
            target=resolved_target,
            preset=preset.name,
            model=model,
            tags=tuple(tags),
            auto_notify=auto_notify,
        )
