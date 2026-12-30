"""
The composition root: every role's bindings, the registered model families, and the one place the draft-source chain's
order is spelled out. A new model family contributes its architecture, sources, precision policies, chat protocol,
draft head and ops extensions via multibindings (`families`); a prompt-lookup draft source, a logit bias, a request log
-- each is one more binder called here.
"""
import typing as ta

from omcore import inject as inj

from ..arch.inject import bind_arch
from ..backends.inject import BackendConfig
from ..backends.inject import bind_backend
from ..constrain.inject import bind_constrain
from ..decode.drafts import DraftSource
from ..decode.inject import DecodeConfig
from ..decode.inject import bind_decode
from ..load.inject import LoadConfig
from ..load.inject import bind_load
from ..models.inkling.inject import bind_inkling_family
from ..models.mistral.inject import bind_mistral_family
from ..models.muse.inject import bind_muse_family
from ..models.qwen.inject import bind_qwen_family
from ..prefix.inject import PrefixConfig
from ..prefix.inject import bind_prefix
from ..serve.inject import ServeConfig
from ..serve.inject import bind_chat_protocols
from ..serve.inject import bind_serve
from ..serve.serving import Engine
from ..spec.inject import LookupConfig
from ..spec.inject import SpecConfig
from ..spec.inject import bind_lookup
from ..spec.inject import bind_spec


##


def default_families() -> tuple[inj.Elements, ...]:
    """The built-in model families contributed when `families` is omitted."""

    return (
        bind_qwen_family(),
        bind_inkling_family(),
        bind_muse_family(),
        bind_mistral_family(),
    )


def bind_local(
        *,
        backend: BackendConfig,
        load: LoadConfig,
        decode: DecodeConfig,
        spec: SpecConfig,
        prefix: PrefixConfig,
        lookup: LookupConfig | None = None,
        serve: ServeConfig | None = None,
        families: ta.Sequence[inj.Elemental] | None = None,
) -> inj.Elements:
    drafts = inj.wrapper_binder_helper(DraftSource)

    lst: list[inj.Elemental] = [
        bind_backend(backend),
        bind_load(load),
        bind_arch(),
        bind_decode(decode),
        bind_constrain(),
        bind_prefix(prefix),
        bind_chat_protocols(),

        # the draft-source chain, innermost first: the model's draft head (or none), then what falls back to it
        bind_spec(spec, drafts),
        *([bind_lookup(lookup, drafts)] if lookup is not None else []),
        inj.bind(DraftSource, to_key=drafts.top),

        *(families if families is not None else default_families()),
    ]

    if serve is not None:
        lst.append(bind_serve(serve))

    return inj.as_elements(*lst)


bind_qwen = bind_local


def create_engine(
        *,
        backend: BackendConfig,
        load: LoadConfig,
        decode: DecodeConfig,
        spec: SpecConfig,
        prefix: PrefixConfig,
        serve: ServeConfig,
        lookup: LookupConfig | None = None,
        families: ta.Sequence[inj.Elemental] | None = None,
) -> Engine:
    """A serving engine assembled by the injector (not started)."""

    injector = inj.create_injector(bind_local(
        backend=backend,
        load=load,
        decode=decode,
        spec=spec,
        prefix=prefix,
        lookup=lookup,
        serve=serve,
        families=families,
    ))
    return injector[Engine]
