"""
Which chat protocol a checkpoint speaks: default table for hand-assembled code (DI uses `ChatProtocolRegistry` in
protocols.py with family bindings).

Families are tried in priority order, the first that recognizes the tokenizer, ChatML -- whose formats tell themselves
apart by the chat template (models/qwen/serve/chat.py) -- for the rest. An explicit chat format goes to whichever
family claims it.
"""
import typing as ta

from ..models.inkling.serve.protocols import INKLING2_CHAT_FAMILY
from ..models.mistral.serve.protocols import MISTRAL_CHAT_FAMILY
from ..models.muse.serve.protocols import MUSE_CHAT_FAMILY
from ..models.qwen.serve.chatml import CHATML_FAMILY
from ..models.qwen.serve.qwen4 import QWEN4_CHAT_FAMILY
from ..tokenizer import Tokenizer
from .protocols import ChatOptions
from .protocols import ChatProtocol
from .protocols import ChatProtocolFamily
from .protocols import ChatProtocolRegistry


##


DEFAULT_CHAT_PROTOCOL_REGISTRY = ChatProtocolRegistry((
    INKLING2_CHAT_FAMILY,
    MISTRAL_CHAT_FAMILY,
    MUSE_CHAT_FAMILY,
    QWEN4_CHAT_FAMILY,
    CHATML_FAMILY,
))

# the chat formats a server can be told to use in place of the checkpoint's own
CHAT_FORMAT_NAMES: ta.Sequence[str] = DEFAULT_CHAT_PROTOCOL_REGISTRY.format_names()

CHAT_PROTOCOL_FAMILIES: ta.Sequence[ChatProtocolFamily] = DEFAULT_CHAT_PROTOCOL_REGISTRY.families


def chat_protocol_for(tok: Tokenizer, options: ChatOptions | None = None) -> ChatProtocol:
    return DEFAULT_CHAT_PROTOCOL_REGISTRY.for_tokenizer(tok, options)
