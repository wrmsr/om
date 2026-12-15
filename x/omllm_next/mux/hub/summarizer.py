import abc
import typing as ta

from omcore import check
from omcore import lang
from omcore.logs import all as logs
from omllm import llm

from ..types.messages import TranscriptItem


log = logs.get_module_logger(globals())


##


class TurnSummarizer(lang.Abstract):
    """Produces a concise summary of a completed turn (for Telegram notifications or overview badges)."""

    @abc.abstractmethod
    def summarize(
            self,
            *,
            session_name: str,
            items: ta.Sequence[TranscriptItem],
            max_chars: int = 500,
    ) -> ta.Awaitable[str]:
        raise NotImplementedError


class HeuristicTurnSummarizer(TurnSummarizer):
    """Zero-latency deterministic summarizer requiring no LLM call."""

    async def summarize(
            self,
            *,
            session_name: str,
            items: ta.Sequence[TranscriptItem],
            max_chars: int = 500,
    ) -> str:
        tool_names: list[str] = []
        assistant_chunks: list[str] = []

        for item in items:
            if item.kind == 'tool' and item.tool is not None:
                tool_names.append(f'{item.tool.name} ({item.tool.status})')
            elif item.kind == 'assistant' and item.text.strip():
                assistant_chunks.append(item.text.strip())

        parts: list[str] = []
        if tool_names:
            shown = ', '.join(tool_names[:5])
            if len(tool_names) > 5:
                shown += f' +{len(tool_names) - 5} more'
            parts.append(f'Tools: {shown}')

        if assistant_chunks:
            body = '\n\n'.join(assistant_chunks)
            parts.append(body)

        if not parts:
            return f'[{session_name}] Turn finished (no text output).'

        combined = '\n'.join(parts)
        if len(combined) > max_chars:
            combined = combined[:max(0, max_chars - 3)].rstrip() + '...'
        return combined


class LlmTurnSummarizer(TurnSummarizer):
    """Optional LLM-backed summarizer using `omllm.llm.ImmediateBackend`, with heuristic fallback on error."""

    def __init__(
            self,
            backend: llm.ImmediateBackend,
            *,
            fallback: TurnSummarizer | None = None,
            max_tokens: int = 256,
    ) -> None:
        super().__init__()

        self._backend = backend
        self._fallback = fallback if fallback is not None else HeuristicTurnSummarizer()
        self._max_tokens = max_tokens

    async def summarize(
            self,
            *,
            session_name: str,
            items: ta.Sequence[TranscriptItem],
            max_chars: int = 500,
    ) -> str:
        lines: list[str] = []
        for item in items:
            if item.kind == 'user':
                lines.append(f'User: {item.text[:400]}')
            elif item.kind == 'tool' and item.tool is not None:
                lines.append(f'Tool {item.tool.name} [{item.tool.status}]: {item.tool.title}')
            elif item.kind == 'assistant':
                lines.append(f'Assistant: {item.text[:1500]}')

        if not lines:
            return await self._fallback.summarize(
                session_name=session_name,
                items=items,
                max_chars=max_chars,
            )

        prompt = (
            f'Summarize this coding agent turn for session "{session_name}" in 1-3 short sentences '
            f'(under {max_chars} chars) for a mobile notification. Highlight concrete file changes, '
            f'commands/tests run, and any blockers or questions.\n\n'
            + '\n'.join(lines)
        )

        try:
            resp = await self._backend.immediate(
                llm.Context(messages=[llm.UserMessage(prompt)]),
                options=llm.Options(max_tokens=self._max_tokens),
            )
            texts = [
                check.isinstance(part, llm.TextContent).text
                for part in resp.content
                if isinstance(part, llm.TextContent)
            ]
            out = ''.join(texts).strip()
            if out:
                if len(out) > max_chars:
                    out = out[:max(0, max_chars - 3)].rstrip() + '...'
                return out
        except Exception as e:  # noqa: BLE001
            log.debug('LlmTurnSummarizer failed, falling back to heuristic: %r', e)

        return await self._fallback.summarize(
            session_name=session_name,
            items=items,
            max_chars=max_chars,
        )
