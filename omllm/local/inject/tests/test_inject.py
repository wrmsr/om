"""
The injector assembles the same engine `api.generate` assembles by hand: same tokens, plain and speculative; requests
get their own generation scope; the prefix store is shared across requests; an injector-built Engine serves.
"""
import json
import os
import tempfile

import numpy as np
import pytest

from omcore import inject as inj

from ...api import generate
from ...arch.loading import load_qwen35
from ...backends.backends import compile_cache_path
from ...backends.inject import BackendConfig
from ...backends.inject import OpsExtensionEntry
from ...backends.inject import ops_extensions_binder
from ...backends.torch import TorchOps
from ...decode.inject import DecodeConfig
from ...decode.runners import GenerationParams
from ...decode.runners import GenerationRunner
from ...decode.sampling import Sampler
from ...load.inject import LoadConfig
from ...load.inject import policies_binder
from ...load.policies import PolicyEntry
from ...load.recipe import LoadRecipe
from ...load.weights import TensorSource
from ...models.inkling.arch.tests.checkpoints import write_inkling2_checkpoint
from ...models.qwen.inject import bind_qwen_family
from ...models.qwen.serve.chatml import ChatmlProtocol
from ...ops.base import Ops
from ...ops.base import OpsExtension
from ...prefix.cache import PrefixCache
from ...prefix.inject import PrefixConfig
from ...serve.inject import ServeConfig
from ...serve.protocols import ChatProtocol
from ...serve.serving import Engine
from ...serve.serving import Request
from ...serve.serving import SamplingDefaults
from ...spec.inject import LookupConfig
from ...spec.inject import SpecConfig
from ...tests.test_parity import synthetic_source
from ..inject import bind_local
from ..inject import bind_qwen
from ..inject import create_engine


##


SPEC_CONFIDENCE = 9.5e-3  # (a random head's probability of a draft: some rounds stop at the first length, some go on)


def _configs(src, spec, lookup=0):
    if isinstance(spec, tuple):  # several draft lengths
        spec_config = SpecConfig(k=max(spec), lengths=spec, confidence=SPEC_CONFIDENCE)
    else:
        spec_config = SpecConfig(k=spec)
    return dict(
        backend=BackendConfig(backend='torch', device='cpu'),
        load=LoadConfig(model=str(src.path), dtype='f32', mtp=True),
        decode=DecodeConfig(capacity=256),
        spec=spec_config,
        prefix=PrefixConfig(enabled=True, device_mib=1024, host_mib=0),
        lookup=LookupConfig(ngram=lookup) if lookup else None,
    )


def test_injected_generation_equals_hand_assembled():
    cfg, hf, src = synthetic_source()
    prompt = np.random.default_rng(4).integers(0, cfg.vocab_size, 9).tolist()

    ops = TorchOps('cpu')
    ref_model = load_qwen35(src, ops, dtype='f32', verbose=False, mtp=True)

    # (unigram lookup: any repeated token is a match; the two draft lengths are ones no other case's steps have, so
    # the hand-assembled model's head has as much to build for them as the injector's new one)
    for spec, lookup in ((0, 0), (3, 0), (0, 1), (3, 1), ((2, 5), 0)):
        injector = inj.create_injector(bind_qwen(**_configs(src, spec, lookup)))
        runner = injector[GenerationRunner]
        kw: dict = dict(spec_confidence=SPEC_CONFIDENCE) if isinstance(spec, tuple) else {}

        res = runner.run(GenerationParams(prompt=prompt, max_new_tokens=12))
        ref = generate(ref_model, prompt, max_new_tokens=12, spec=spec, lookup_ngram=lookup, capacity=256, **kw)
        assert list(res.tokens) == list(ref.tokens), (spec, lookup, res.tokens, ref.tokens)
        assert (res.rounds, res.drafted, res.accepted) == (ref.rounds, ref.drafted, ref.accepted), (spec, lookup)
        assert res.reused == 0 and (res.drafted > 0) == bool(spec or lookup), (spec, lookup, res)

        # a follow-up in a new request scope resumes from the singleton store
        res2 = runner.run(GenerationParams(prompt=[*prompt, *res.tokens, 5], max_new_tokens=4))
        assert res2.reused == len(prompt) + len(res.tokens), (spec, res2.reused)

        # sampled with penalties: same seed, same tokens as the hand-assembled path
        params = GenerationParams(
            prompt=prompt,
            max_new_tokens=10,
            temperature=1.0,
            top_k=20,
            seed=7,
            presence_penalty=1.5,
        )
        got = runner.run(params)
        ref_s = generate(
            ref_model,
            prompt,
            max_new_tokens=10,
            spec=spec,
            lookup_ngram=lookup,
            capacity=256,
            sampler=Sampler(temperature=1.0, top_k=20, seed=7),
            presence_penalty=1.5,
            **kw,
        )
        assert list(got.tokens) == list(ref_s.tokens), (spec, lookup, got.tokens, ref_s.tokens)

        # the model and the store are singletons; the store is the prefix cache
        assert injector[PrefixCache] is injector[PrefixCache]


def test_injected_engine_serves_json_mode():
    cfg, hf, src = synthetic_source()
    engine = create_engine(
        serve=ServeConfig(
            defaults=SamplingDefaults(temperature=1.0, top_k=0, top_p=1.0, max_tokens=200),
            model_name='tiny',
        ),
        **_configs(src, 2),
    )
    engine.log = None
    assert engine.prefix_cache is not None  # bound (prefix caching is on), so /health reports it
    engine.start()

    res = engine.run_sync(Request.from_json({
        'messages': [{'role': 'user', 'content': 'json please'}],
        'response_format': {'type': 'json_object'},
        'chat_template_kwargs': {'enable_thinking': False},
        # a fixed seed: the grammar makes every output a valid JSON prefix, but an unlucky draw from the clock-seeded
        # default can still run into max_tokens mid-string (this one is an 82-token document)
        'seed': 0,
    }, engine.defaults, engine.enable_thinking))
    json.loads(res.content)  # grammar-constrained: valid JSON when it stops
    assert res.finish_reason == 'stop', res.finish_reason


class _TestExt(OpsExtension):
    tag = 'base'


class _CustomTestExt(_TestExt):
    tag = 'custom'


def test_family_isolation_and_custom_multibindings():
    _, _, src = synthetic_source()

    def custom_policy(name: str, cfg: object) -> int | None:
        return 8 if name == 'lm_head.weight' else None

    injector = inj.create_injector(inj.as_elements(
        bind_local(
            backend=BackendConfig(backend='torch', device='cpu', capture_mode='static'),
            load=LoadConfig(model=str(src.path), dtype='f32', policy='custom-8'),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(),
            prefix=PrefixConfig(enabled=False),
            serve=ServeConfig(model_name='isolated'),
            families=(bind_qwen_family(),),
        ),
        policies_binder().bind_item_consts(PolicyEntry('custom-8', custom_policy)),
        ops_extensions_binder().bind_item_consts(OpsExtensionEntry(_TestExt, _CustomTestExt)),
    ))

    # custom policy resolved by name and keeps its name for cache keys
    recipe = injector[LoadRecipe]
    assert recipe.policy_name == 'custom-8'
    assert recipe.policy_fn is custom_policy

    # custom OpsExtension registered through DI overrides the base extension
    ops = injector[Ops]
    assert isinstance(ops, TorchOps)
    assert ops.capture_mode == 'static'
    assert ops.extension(_TestExt).tag == 'custom'
    assert ops.save_compile_cache() is None

    # ChatProtocol is bound as its own singleton and injected into Engine
    protocol = injector[ChatProtocol]
    assert isinstance(protocol, ChatmlProtocol)
    assert injector[Engine].protocol is protocol

    # without Inkling's family bindings, opening an Inkling checkpoint fails rather than falling through a global table
    with tempfile.TemporaryDirectory() as tmp:
        write_inkling2_checkpoint(tmp)
        qwen_only = inj.create_injector(bind_local(
            backend=BackendConfig(backend='torch', device='cpu'),
            load=LoadConfig(model=tmp, dtype='f32'),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(),
            prefix=PrefixConfig(enabled=False),
            families=(bind_qwen_family(),),
        ))
        with pytest.raises((KeyError, ValueError, TypeError)):
            qwen_only[TensorSource]  # noqa: B018

    # and without Qwen's family bindings, opening a Qwen GGUF fails with no qwen35 source registered
    inkling_only = inj.create_injector(bind_local(
        backend=BackendConfig(backend='torch', device='cpu'),
        load=LoadConfig(model=str(src.path), dtype='f32'),
        decode=DecodeConfig(capacity=64),
        spec=SpecConfig(),
        prefix=PrefixConfig(enabled=False),
        families=(),
    ))
    with pytest.raises(ValueError, match='unsupported GGUF architecture'):
        inkling_only[TensorSource]  # noqa: B018


def test_backend_config_compile_non_torch():
    # numpy does not support compile; tinygrad accepts compile without touching torch's compile cache
    with pytest.raises(ValueError, match='compile'):
        inj.create_injector(bind_local(
            backend=BackendConfig(backend='numpy', compile=True),
            load=LoadConfig(model='unused'),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(),
            prefix=PrefixConfig(enabled=False),
            families=(),
        ))[Ops]

    _, _, src = synthetic_source()
    with tempfile.TemporaryDirectory() as tmp:
        injector = inj.create_injector(bind_local(
            backend=BackendConfig(backend='numpy', compile_cache_dir=tmp),
            load=LoadConfig(model=str(src.path), dtype='f32'),
            decode=DecodeConfig(capacity=64),
            spec=SpecConfig(),
            prefix=PrefixConfig(enabled=False),
        ))
        assert injector[Ops].save_compile_cache() is None


def test_compile_cache_path_and_quant_native_propagation():
    # Single-device resident keeps legacy torch-compile.bin; offloaded or multi-GPU gets a distinct filename
    base = 'cache_dir'
    assert compile_cache_path(None, 'cuda:0', (), 'bf16', None) is None
    assert compile_cache_path(base, 'cuda:0', (), 'bf16', None) == os.path.join(base, 'torch-compile.bin')
    assert compile_cache_path(base, 'cuda:0', (), 'fp8', None) == os.path.join(base, 'torch-compile.bin')
    p_1g_off = compile_cache_path(base, 'cuda:0', (), 'fp8', -1.0)
    p_2g_off = compile_cache_path(base, 'cuda:0', ('cuda:1',), 'fp8', -1.0)
    p_2g_bf16 = compile_cache_path(base, 'cuda:0', ('cuda:1',), 'bf16', -1.0)
    assert p_1g_off == os.path.join(base, 'torch-compile-cuda0-offload-fp8.bin')
    assert p_2g_off == os.path.join(base, 'torch-compile-cuda0-cuda1-offload-fp8.bin')
    assert len({p_1g_off, p_2g_off, p_2g_bf16, os.path.join(base, 'torch-compile.bin')}) == 4

    # BackendConfig.quant_native wires through DI and propagates to peer TorchOps instances
    injector = inj.create_injector(bind_local(
        backend=BackendConfig(backend='torch', device='cpu', quant_native=True),
        load=LoadConfig(model='unused'),
        decode=DecodeConfig(capacity=64),
        spec=SpecConfig(),
        prefix=PrefixConfig(enabled=False),
        families=(),
    ))
    ops = injector[Ops]
    assert isinstance(ops, TorchOps)
    assert ops.quant_native is True

    ops_multi = TorchOps('cpu', peer_devices=('cpu',), quant_native=True)
    assert ops_multi.quant_native is True and ops_multi._peers[0].quant_native is True  # noqa: SLF001
    ops_multi.quant_native = False
    assert ops_multi.quant_native is False and ops_multi._peers[0].quant_native is False  # noqa: SLF001
