# @om-generated
# type: ignore
# ruff: noqa
# flake8: noqa


##


REGISTRY_BY_SPEC_KEY = {}
REGISTRY_BY_CLS_NAME = {}


def _register(**kwargs):
    def inner(fn):
        for key in kwargs['spec_keys']:
            if key in REGISTRY_BY_SPEC_KEY:
                raise RuntimeError('Conflicting dataclass cache key')
            REGISTRY_BY_SPEC_KEY[key] = (kwargs, fn)
        REGISTRY_BY_CLS_NAME.update({cn: (kwargs, fn) for cn in kwargs['cls_names']})
        return fn
    return inner


##


IMPLEMENTATION_KEY = 'b737c9e9784700f75d0a861cde465d33397d28232b0b31eac8c2d80a2eb74101'


@_register(
    installer_sha1='b99ccf73862d53089ea3450a7b262e6f87fd342c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('config_cls', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('factory', True, True, None, True, False, False, None), 'instance', 'mi"
            "ssing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()),"
            " ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.arch.base', 'ArchitectureEntry'),
    ),
)
def _process_dataclass__b99ccf73862d53089ea3450a7b262e6f87fd342c():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                config_cls=self.config_cls,
                factory=self.factory,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.config_cls == other.config_cls and
                self.factory == other.factory
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'config_cls',
            'factory',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.config_cls,
                self.factory,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            config_cls: __dataclass__init__fields__0__annotation,
            factory: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'config_cls', config_cls)
            __dataclass__object_setattr(self, 'factory', factory)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"config_cls={self.config_cls!r}")
            parts.append(f"factory={self.factory!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='c8f853c407f820166366b798d01804bd73db2cec',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('backend', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False), (('device', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False), (('kv_dtype', True, True, None, True, False, False, None), 'instance', 'value'"
            ", None, False, False, False), (('compile', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('compile_cache_dir', True, True, None, True, False, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('triton_tuned', True, True, None, True, False, False, None), '"
            "instance', 'value', None, False, False, False), (('capture_mode', True, True, None, True, False, False, No"
            "ne), 'instance', 'value', None, False, False, False), (('triton', True, True, None, True, False, False, No"
            "ne), 'instance', 'value', None, False, False, False), (('fused', True, True, None, True, False, False, Non"
            "e), 'instance', 'value', None, False, False, False), (('beam', True, True, None, True, False, False, None)"
            ", 'instance', 'value', None, False, False, False), (('expert_cache_gib', True, True, None, True, False, Fa"
            "lse, None), 'instance', 'value', None, False, False, False), (('quant_native', True, True, None, True, Fal"
            "se, False, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), ()"
            ", (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.inject', 'BackendConfig'),
    ),
)
def _process_dataclass__c8f853c407f820166366b798d01804bd73db2cec():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__00__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__01__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__02__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__03__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__04__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__05__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__06__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default = __dataclass__spec.fields[8].default.must()
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default = __dataclass__spec.fields[9].default.must()
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__10__default = __dataclass__spec.fields[10].default.must()
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__11__default = __dataclass__spec.fields[11].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                backend=self.backend,
                device=self.device,
                kv_dtype=self.kv_dtype,
                compile=self.compile,
                compile_cache_dir=self.compile_cache_dir,
                triton_tuned=self.triton_tuned,
                capture_mode=self.capture_mode,
                triton=self.triton,
                fused=self.fused,
                beam=self.beam,
                expert_cache_gib=self.expert_cache_gib,
                quant_native=self.quant_native,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.backend == other.backend and
                self.device == other.device and
                self.kv_dtype == other.kv_dtype and
                self.compile == other.compile and
                self.compile_cache_dir == other.compile_cache_dir and
                self.triton_tuned == other.triton_tuned and
                self.capture_mode == other.capture_mode and
                self.triton == other.triton and
                self.fused == other.fused and
                self.beam == other.beam and
                self.expert_cache_gib == other.expert_cache_gib and
                self.quant_native == other.quant_native
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'backend',
            'device',
            'kv_dtype',
            'compile',
            'compile_cache_dir',
            'triton_tuned',
            'capture_mode',
            'triton',
            'fused',
            'beam',
            'expert_cache_gib',
            'quant_native',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.backend,
                self.device,
                self.kv_dtype,
                self.compile,
                self.compile_cache_dir,
                self.triton_tuned,
                self.capture_mode,
                self.triton,
                self.fused,
                self.beam,
                self.expert_cache_gib,
                self.quant_native,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            backend: __dataclass__init__fields__00__annotation = __dataclass__init__fields__00__default,
            device: __dataclass__init__fields__01__annotation = __dataclass__init__fields__01__default,
            kv_dtype: __dataclass__init__fields__02__annotation = __dataclass__init__fields__02__default,
            compile: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            compile_cache_dir: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            triton_tuned: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            capture_mode: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            triton: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            fused: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            beam: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            expert_cache_gib: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            quant_native: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'backend', backend)
            __dataclass__object_setattr(self, 'device', device)
            __dataclass__object_setattr(self, 'kv_dtype', kv_dtype)
            __dataclass__object_setattr(self, 'compile', compile)
            __dataclass__object_setattr(self, 'compile_cache_dir', compile_cache_dir)
            __dataclass__object_setattr(self, 'triton_tuned', triton_tuned)
            __dataclass__object_setattr(self, 'capture_mode', capture_mode)
            __dataclass__object_setattr(self, 'triton', triton)
            __dataclass__object_setattr(self, 'fused', fused)
            __dataclass__object_setattr(self, 'beam', beam)
            __dataclass__object_setattr(self, 'expert_cache_gib', expert_cache_gib)
            __dataclass__object_setattr(self, 'quant_native', quant_native)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"backend={self.backend!r}")
            parts.append(f"device={self.device!r}")
            parts.append(f"kv_dtype={self.kv_dtype!r}")
            parts.append(f"compile={self.compile!r}")
            parts.append(f"compile_cache_dir={self.compile_cache_dir!r}")
            parts.append(f"triton_tuned={self.triton_tuned!r}")
            parts.append(f"capture_mode={self.capture_mode!r}")
            parts.append(f"triton={self.triton!r}")
            parts.append(f"fused={self.fused!r}")
            parts.append(f"beam={self.beam!r}")
            parts.append(f"expert_cache_gib={self.expert_cache_gib!r}")
            parts.append(f"quant_native={self.quant_native!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='11aa77f2d2be7fb06c204c23f31a63de2b07f2c8',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('base', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('impl', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.inject', 'OpsExtensionEntry'),
    ),
)
def _process_dataclass__11aa77f2d2be7fb06c204c23f31a63de2b07f2c8():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                base=self.base,
                impl=self.impl,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.base == other.base and
                self.impl == other.impl
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'base',
            'impl',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.base,
                self.impl,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            base: __dataclass__init__fields__0__annotation,
            impl: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'base', base)
            __dataclass__object_setattr(self, 'impl', impl)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"base={self.base!r}")
            parts.append(f"impl={self.impl!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='73fa29e6a5ed12e668ab903c3a600466a6071e97',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('w', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('scales', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('biases', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('bits', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('group', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),"
            "), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.mlx', 'MlxQWeight'),
    ),
)
def _process_dataclass__73fa29e6a5ed12e668ab903c3a600466a6071e97():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                w=self.w,
                scales=self.scales,
                biases=self.biases,
                bits=self.bits,
                group=self.group,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.w == other.w and
                self.scales == other.scales and
                self.biases == other.biases and
                self.bits == other.bits and
                self.group == other.group and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            w: __dataclass__init__fields__0__annotation,
            scales: __dataclass__init__fields__1__annotation,
            biases: __dataclass__init__fields__2__annotation,
            bits: __dataclass__init__fields__3__annotation,
            group: __dataclass__init__fields__4__annotation,
            shape: __dataclass__init__fields__5__annotation,
        ) -> __dataclass__None:
            self.w = w
            self.scales = scales
            self.biases = biases
            self.bits = bits
            self.group = group
            self.shape = shape

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"w={self.w!r}")
            parts.append(f"scales={self.scales!r}")
            parts.append(f"biases={self.biases!r}")
            parts.append(f"bits={self.bits!r}")
            parts.append(f"group={self.group!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='276e9f1d13f56065be3311a9c0509039068845d2',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('fmt', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('codes', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('scales', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('outer', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('code_values', True, True, None, True, False, False, None), 'instance', '"
            "missing', None, False, False, False), (('scale_values', True, True, None, True, False, False, None), 'inst"
            "ance', 'missing', None, False, False, False), (('block', True, True, None, True, False, False, None), 'ins"
            "tance', 'missing', None, False, False, False), (('shape', True, True, None, True, False, False, None), 'in"
            "stance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False,"
            " False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.mlx_microscaled', 'MlxMicroscaledExperts'),
    ),
)
def _process_dataclass__276e9f1d13f56065be3311a9c0509039068845d2():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__7__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                fmt=self.fmt,
                codes=self.codes,
                scales=self.scales,
                outer=self.outer,
                code_values=self.code_values,
                scale_values=self.scale_values,
                block=self.block,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.fmt == other.fmt and
                self.codes == other.codes and
                self.scales == other.scales and
                self.outer == other.outer and
                self.code_values == other.code_values and
                self.scale_values == other.scale_values and
                self.block == other.block and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            fmt: __dataclass__init__fields__0__annotation,
            codes: __dataclass__init__fields__1__annotation,
            scales: __dataclass__init__fields__2__annotation,
            outer: __dataclass__init__fields__3__annotation,
            code_values: __dataclass__init__fields__4__annotation,
            scale_values: __dataclass__init__fields__5__annotation,
            block: __dataclass__init__fields__6__annotation,
            shape: __dataclass__init__fields__7__annotation,
        ) -> __dataclass__None:
            self.fmt = fmt
            self.codes = codes
            self.scales = scales
            self.outer = outer
            self.code_values = code_values
            self.scale_values = scale_values
            self.block = block
            self.shape = shape

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"fmt={self.fmt!r}")
            parts.append(f"codes={self.codes!r}")
            parts.append(f"scales={self.scales!r}")
            parts.append(f"outer={self.outer!r}")
            parts.append(f"code_values={self.code_values!r}")
            parts.append(f"scale_values={self.scale_values!r}")
            parts.append(f"block={self.block!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='4756cd56501148aa398adaa1d97aa7357512dc65',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('fmt', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('codes', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('scales', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('outer', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('shifts', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('block', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance', 'mis"
            "sing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), "
            "((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.tinygrad', 'TinyMicroscaledExperts'),
    ),
)
def _process_dataclass__4756cd56501148aa398adaa1d97aa7357512dc65():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                fmt=self.fmt,
                codes=self.codes,
                scales=self.scales,
                outer=self.outer,
                shifts=self.shifts,
                block=self.block,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.fmt == other.fmt and
                self.codes == other.codes and
                self.scales == other.scales and
                self.outer == other.outer and
                self.shifts == other.shifts and
                self.block == other.block and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            fmt: __dataclass__init__fields__0__annotation,
            codes: __dataclass__init__fields__1__annotation,
            scales: __dataclass__init__fields__2__annotation,
            outer: __dataclass__init__fields__3__annotation,
            shifts: __dataclass__init__fields__4__annotation,
            block: __dataclass__init__fields__5__annotation,
            shape: __dataclass__init__fields__6__annotation,
        ) -> __dataclass__None:
            self.fmt = fmt
            self.codes = codes
            self.scales = scales
            self.outer = outer
            self.shifts = shifts
            self.block = block
            self.shape = shape

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"fmt={self.fmt!r}")
            parts.append(f"codes={self.codes!r}")
            parts.append(f"scales={self.scales!r}")
            parts.append(f"outer={self.outer!r}")
            parts.append(f"shifts={self.shifts!r}")
            parts.append(f"block={self.block!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='030e598f2fd59ebe3517822a2ee45e56cbb497ac',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('q', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('scale', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('bias', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('bits', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('group', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('shifts', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('GEMV_MAX_M', True, True, None, True, None, False, None), 'class_var', 'va"
            "lue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ("
            "(),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.tinygrad', 'TinyQWeight'),
    ),
)
def _process_dataclass__030e598f2fd59ebe3517822a2ee45e56cbb497ac():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__7__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__7__default = __dataclass__spec.fields[7].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                q=self.q,
                scale=self.scale,
                bias=self.bias,
                bits=self.bits,
                group=self.group,
                shape=self.shape,
                shifts=self.shifts,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.q == other.q and
                self.scale == other.scale and
                self.bias == other.bias and
                self.bits == other.bits and
                self.group == other.group and
                self.shape == other.shape and
                self.shifts == other.shifts
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            q: __dataclass__init__fields__0__annotation,
            scale: __dataclass__init__fields__1__annotation,
            bias: __dataclass__init__fields__2__annotation,
            bits: __dataclass__init__fields__3__annotation,
            group: __dataclass__init__fields__4__annotation,
            shape: __dataclass__init__fields__5__annotation,
            shifts: __dataclass__init__fields__6__annotation,
        ) -> __dataclass__None:
            self.q = q
            self.scale = scale
            self.bias = bias
            self.bits = bits
            self.group = group
            self.shape = shape
            self.shifts = shifts

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"q={self.q!r}")
            parts.append(f"scale={self.scale!r}")
            parts.append(f"bias={self.bias!r}")
            parts.append(f"bits={self.bits!r}")
            parts.append(f"group={self.group!r}")
            parts.append(f"shape={self.shape!r}")
            parts.append(f"shifts={self.shifts!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='fd8e8e9f80e0604bc247ab2a0b6194d95f4f6d3d',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('codes', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('scale_inv', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('block_n', True, True, None, True, False, False, None), 'instance', 'm"
            "issing', None, False, False, False), (('block_k', True, True, None, True, False, False, None), 'instance',"
            " 'missing', None, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False,"
            " ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.torch', 'TorchBlockFp8Experts'),
    ),
)
def _process_dataclass__fd8e8e9f80e0604bc247ab2a0b6194d95f4f6d3d():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                codes=self.codes,
                scale_inv=self.scale_inv,
                block_n=self.block_n,
                block_k=self.block_k,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.codes == other.codes and
                self.scale_inv == other.scale_inv and
                self.block_n == other.block_n and
                self.block_k == other.block_k and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            codes: __dataclass__init__fields__0__annotation,
            scale_inv: __dataclass__init__fields__1__annotation,
            block_n: __dataclass__init__fields__2__annotation,
            block_k: __dataclass__init__fields__3__annotation,
            shape: __dataclass__init__fields__4__annotation,
        ) -> __dataclass__None:
            self.codes = codes
            self.scale_inv = scale_inv
            self.block_n = block_n
            self.block_k = block_k
            self.shape = shape

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"codes={self.codes!r}")
            parts.append(f"scale_inv={self.scale_inv!r}")
            parts.append(f"block_n={self.block_n!r}")
            parts.append(f"block_k={self.block_k!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='3a24a97f8525a8add2e34aff03268d390332f1b6',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('fmt', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('codes', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('scales', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('outer', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('code_values', True, True, None, True, False, False, None), 'instance', '"
            "missing', None, False, False, False), (('scale_values', True, True, None, True, False, False, None), 'inst"
            "ance', 'missing', None, False, False, False), (('code_table', True, True, None, True, False, False, None),"
            " 'instance', 'missing', None, False, False, False), (('scale_table', True, True, None, True, False, False,"
            " None), 'instance', 'missing', None, False, False, False), (('block', True, True, None, True, False, False"
            ", None), 'instance', 'missing', None, False, False, False), (('shape', True, True, None, True, False, Fals"
            "e, None), 'instance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (Fal"
            "se,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.torch', 'TorchMicroscaledExperts'),
    ),
)
def _process_dataclass__3a24a97f8525a8add2e34aff03268d390332f1b6():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                fmt=self.fmt,
                codes=self.codes,
                scales=self.scales,
                outer=self.outer,
                code_values=self.code_values,
                scale_values=self.scale_values,
                code_table=self.code_table,
                scale_table=self.scale_table,
                block=self.block,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.fmt == other.fmt and
                self.codes == other.codes and
                self.scales == other.scales and
                self.outer == other.outer and
                self.code_values == other.code_values and
                self.scale_values == other.scale_values and
                self.code_table == other.code_table and
                self.scale_table == other.scale_table and
                self.block == other.block and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            fmt: __dataclass__init__fields__00__annotation,
            codes: __dataclass__init__fields__01__annotation,
            scales: __dataclass__init__fields__02__annotation,
            outer: __dataclass__init__fields__03__annotation,
            code_values: __dataclass__init__fields__04__annotation,
            scale_values: __dataclass__init__fields__05__annotation,
            code_table: __dataclass__init__fields__06__annotation,
            scale_table: __dataclass__init__fields__07__annotation,
            block: __dataclass__init__fields__08__annotation,
            shape: __dataclass__init__fields__09__annotation,
        ) -> __dataclass__None:
            self.fmt = fmt
            self.codes = codes
            self.scales = scales
            self.outer = outer
            self.code_values = code_values
            self.scale_values = scale_values
            self.code_table = code_table
            self.scale_table = scale_table
            self.block = block
            self.shape = shape

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"fmt={self.fmt!r}")
            parts.append(f"codes={self.codes!r}")
            parts.append(f"scales={self.scales!r}")
            parts.append(f"outer={self.outer!r}")
            parts.append(f"code_values={self.code_values!r}")
            parts.append(f"scale_values={self.scale_values!r}")
            parts.append(f"code_table={self.code_table!r}")
            parts.append(f"scale_table={self.scale_table!r}")
            parts.append(f"block={self.block!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='1569c4debb990b2b808abda6cfb774ffb4a4ed9c',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('fmt', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('codes', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('scales', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('scales_fp8', True, True, None, True, False, False, None), 'instance', 'mi"
            "ssing', None, False, False, False), (('outer', True, True, None, True, False, False, None), 'instance', 'm"
            "issing', None, False, False, False), (('code_values', True, True, None, True, False, False, None), 'instan"
            "ce', 'missing', None, False, False, False), (('scale_values', True, True, None, True, False, False, None),"
            " 'instance', 'missing', None, False, False, False), (('code_table', True, True, None, True, False, False, "
            "None), 'instance', 'missing', None, False, False, False), (('scale_table', True, True, None, True, False, "
            "False, None), 'instance', 'missing', None, False, False, False), (('block', True, True, None, True, False,"
            " False, None), 'instance', 'missing', None, False, False, False), (('shape', True, True, None, True, False"
            ", False, None), 'instance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), ()"
            ", (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.torch', 'TorchMicroscaledWeight'),
    ),
)
def _process_dataclass__1569c4debb990b2b808abda6cfb774ffb4a4ed9c():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                fmt=self.fmt,
                codes=self.codes,
                scales=self.scales,
                scales_fp8=self.scales_fp8,
                outer=self.outer,
                code_values=self.code_values,
                scale_values=self.scale_values,
                code_table=self.code_table,
                scale_table=self.scale_table,
                block=self.block,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.fmt == other.fmt and
                self.codes == other.codes and
                self.scales == other.scales and
                self.scales_fp8 == other.scales_fp8 and
                self.outer == other.outer and
                self.code_values == other.code_values and
                self.scale_values == other.scale_values and
                self.code_table == other.code_table and
                self.scale_table == other.scale_table and
                self.block == other.block and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            fmt: __dataclass__init__fields__00__annotation,
            codes: __dataclass__init__fields__01__annotation,
            scales: __dataclass__init__fields__02__annotation,
            scales_fp8: __dataclass__init__fields__03__annotation,
            outer: __dataclass__init__fields__04__annotation,
            code_values: __dataclass__init__fields__05__annotation,
            scale_values: __dataclass__init__fields__06__annotation,
            code_table: __dataclass__init__fields__07__annotation,
            scale_table: __dataclass__init__fields__08__annotation,
            block: __dataclass__init__fields__09__annotation,
            shape: __dataclass__init__fields__10__annotation,
        ) -> __dataclass__None:
            self.fmt = fmt
            self.codes = codes
            self.scales = scales
            self.scales_fp8 = scales_fp8
            self.outer = outer
            self.code_values = code_values
            self.scale_values = scale_values
            self.code_table = code_table
            self.scale_table = scale_table
            self.block = block
            self.shape = shape

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"fmt={self.fmt!r}")
            parts.append(f"codes={self.codes!r}")
            parts.append(f"scales={self.scales!r}")
            parts.append(f"scales_fp8={self.scales_fp8!r}")
            parts.append(f"outer={self.outer!r}")
            parts.append(f"code_values={self.code_values!r}")
            parts.append(f"scale_values={self.scale_values!r}")
            parts.append(f"code_table={self.code_table!r}")
            parts.append(f"scale_table={self.scale_table!r}")
            parts.append(f"block={self.block!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='971d90b1116a2f9b60d8a87a9013958cf369f75b',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('q', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('scale', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('bias', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('bits', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('group', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), "
            "(), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.torch', 'TorchQExperts'),
        ('omllm.local.ops.quant', 'QExperts'),
        ('omllm.local.ops.quant', 'QWeight'),
    ),
)
def _process_dataclass__971d90b1116a2f9b60d8a87a9013958cf369f75b():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                q=self.q,
                scale=self.scale,
                bias=self.bias,
                bits=self.bits,
                group=self.group,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.q == other.q and
                self.scale == other.scale and
                self.bias == other.bias and
                self.bits == other.bits and
                self.group == other.group and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            q: __dataclass__init__fields__0__annotation,
            scale: __dataclass__init__fields__1__annotation,
            bias: __dataclass__init__fields__2__annotation,
            bits: __dataclass__init__fields__3__annotation,
            group: __dataclass__init__fields__4__annotation,
            shape: __dataclass__init__fields__5__annotation,
        ) -> __dataclass__None:
            self.q = q
            self.scale = scale
            self.bias = bias
            self.bits = bits
            self.group = group
            self.shape = shape

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"q={self.q!r}")
            parts.append(f"scale={self.scale!r}")
            parts.append(f"bias={self.bias!r}")
            parts.append(f"bits={self.bits!r}")
            parts.append(f"group={self.group!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='af59a89e71e2384e635fac46e0695509328d7c0f',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('q', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('scale', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('bias', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('bits', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('group', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('launch', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), "
            "(), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.backends.torch', 'TorchQWeight'),
    ),
)
def _process_dataclass__af59a89e71e2384e635fac46e0695509328d7c0f():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                q=self.q,
                scale=self.scale,
                bias=self.bias,
                bits=self.bits,
                group=self.group,
                shape=self.shape,
                launch=self.launch,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.q == other.q and
                self.scale == other.scale and
                self.bias == other.bias and
                self.bits == other.bits and
                self.group == other.group and
                self.shape == other.shape and
                self.launch == other.launch
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            q: __dataclass__init__fields__0__annotation,
            scale: __dataclass__init__fields__1__annotation,
            bias: __dataclass__init__fields__2__annotation,
            bits: __dataclass__init__fields__3__annotation,
            group: __dataclass__init__fields__4__annotation,
            shape: __dataclass__init__fields__5__annotation,
            launch: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
        ) -> __dataclass__None:
            self.q = q
            self.scale = scale
            self.bias = bias
            self.bits = bits
            self.group = group
            self.shape = shape
            self.launch = launch

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"q={self.q!r}")
            parts.append(f"scale={self.scale!r}")
            parts.append(f"bias={self.bias!r}")
            parts.append(f"bits={self.bits!r}")
            parts.append(f"group={self.group!r}")
            parts.append(f"shape={self.shape!r}")
            parts.append(f"launch={self.launch!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='0cb0cf56d101377dca48d0b3a1ca37574c11c5c6',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('open', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('name_key', True, True, None, True, False, False, None), 'instance', 'value', N"
            "one, False, False, False), (('args_key', True, True, None, True, False, False, None), 'instance', 'value',"
            " None, False, False, False), (('close', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), "
            "(), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.constrain.grammar', 'JsonCallSpelling'),
    ),
)
def _process_dataclass__0cb0cf56d101377dca48d0b3a1ca37574c11c5c6():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                open=self.open,
                name_key=self.name_key,
                args_key=self.args_key,
                close=self.close,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.open == other.open and
                self.name_key == other.name_key and
                self.args_key == other.args_key and
                self.close == other.close
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'open',
            'name_key',
            'args_key',
            'close',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.open,
                self.name_key,
                self.args_key,
                self.close,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            open: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            name_key: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            args_key: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            close: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'open', open)
            __dataclass__object_setattr(self, 'name_key', name_key)
            __dataclass__object_setattr(self, 'args_key', args_key)
            __dataclass__object_setattr(self, 'close', close)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"open={self.open!r}")
            parts.append(f"name_key={self.name_key!r}")
            parts.append(f"args_key={self.args_key!r}")
            parts.append(f"close={self.close!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='5a9755e813bde9abcabe7284fdbb926fae2bbac4',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('tok', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('schema', True, True, None, True, False, False, None), 'instance', 'value', N"
            "one, False, False, False), (('thinking', True, True, None, True, False, False, None), 'instance', 'value',"
            " None, False, False, False), (('think_open', True, True, None, True, False, False, None), 'instance', 'val"
            "ue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ()), (()"
            ",), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.constrain.grammar', 'JsonConstraint'),
    ),
)
def _process_dataclass__5a9755e813bde9abcabe7284fdbb926fae2bbac4():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tok=self.tok,
                schema=self.schema,
                thinking=self.thinking,
                think_open=self.think_open,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tok == other.tok and
                self.schema == other.schema and
                self.thinking == other.thinking and
                self.think_open == other.think_open
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            tok: __dataclass__init__fields__0__annotation,
            schema: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            thinking: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            think_open: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            self.tok = tok
            self.schema = schema
            self.thinking = thinking
            self.think_open = think_open
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tok={self.tok!r}")
            parts.append(f"schema={self.schema!r}")
            parts.append(f"thinking={self.thinking!r}")
            parts.append(f"think_open={self.think_open!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a6c5f408f32d13211c5a1ed6b3d6dbbd7c3b776f',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('tok', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('tools', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('tool_choice', True, True, None, True, False, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('thinking', True, True, None, True, False, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('think_open', True, True, None, True, False, False, None), 'instance'"
            ", 'value', None, False, False, False), (('syntax', True, True, None, True, False, False, None), 'instance'"
            ", 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ()"
            "), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.constrain.grammar', 'ToolConstraint'),
    ),
)
def _process_dataclass__a6c5f408f32d13211c5a1ed6b3d6dbbd7c3b776f():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tok=self.tok,
                tools=self.tools,
                tool_choice=self.tool_choice,
                thinking=self.thinking,
                think_open=self.think_open,
                syntax=self.syntax,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tok == other.tok and
                self.tools == other.tools and
                self.tool_choice == other.tool_choice and
                self.thinking == other.thinking and
                self.think_open == other.think_open and
                self.syntax == other.syntax
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            tok: __dataclass__init__fields__0__annotation,
            tools: __dataclass__init__fields__1__annotation,
            tool_choice: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            thinking: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            think_open: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            syntax: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            self.tok = tok
            self.tools = tools
            self.tool_choice = tool_choice
            self.thinking = thinking
            self.think_open = think_open
            self.syntax = syntax
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tok={self.tok!r}")
            parts.append(f"tools={self.tools!r}")
            parts.append(f"tool_choice={self.tool_choice!r}")
            parts.append(f"thinking={self.thinking!r}")
            parts.append(f"think_open={self.think_open!r}")
            parts.append(f"syntax={self.syntax!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='4d4a1bb77847911380c6c6da30af4690f1c9f952',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('vocab_size', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('hidden_size', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False,"
            " ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.core.config', 'ModelConfig'),
    ),
)
def _process_dataclass__4d4a1bb77847911380c6c6da30af4690f1c9f952():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                vocab_size=self.vocab_size,
                hidden_size=self.hidden_size,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.vocab_size == other.vocab_size and
                self.hidden_size == other.hidden_size
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            vocab_size: __dataclass__init__fields__0__annotation,
            hidden_size: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            self.vocab_size = vocab_size
            self.hidden_size = hidden_size

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"vocab_size={self.vocab_size!r}")
            parts.append(f"hidden_size={self.hidden_size!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='8d77c87bb5f0e26bd86cc6a93a343105817f8be3',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('tokens', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('prompt_tokens', True, True, None, True, False, False, None), 'instance', '"
            "missing', None, False, False, False), (('reused', True, True, None, True, False, False, None), 'instance',"
            " 'missing', None, False, False, False), (('rounds', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('drafted', True, True, None, True, False, False, None), 'instanc"
            "e', 'value', None, False, False, False), (('accepted', True, True, None, True, False, False, None), 'insta"
            "nce', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, Fals"
            "e, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.generation', 'Generated'),
    ),
)
def _process_dataclass__8d77c87bb5f0e26bd86cc6a93a343105817f8be3():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tokens=self.tokens,
                prompt_tokens=self.prompt_tokens,
                reused=self.reused,
                rounds=self.rounds,
                drafted=self.drafted,
                accepted=self.accepted,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tokens == other.tokens and
                self.prompt_tokens == other.prompt_tokens and
                self.reused == other.reused and
                self.rounds == other.rounds and
                self.drafted == other.drafted and
                self.accepted == other.accepted
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'tokens',
            'prompt_tokens',
            'reused',
            'rounds',
            'drafted',
            'accepted',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.tokens,
                self.prompt_tokens,
                self.reused,
                self.rounds,
                self.drafted,
                self.accepted,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            tokens: __dataclass__init__fields__0__annotation,
            prompt_tokens: __dataclass__init__fields__1__annotation,
            reused: __dataclass__init__fields__2__annotation,
            rounds: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            drafted: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            accepted: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'tokens', tokens)
            __dataclass__object_setattr(self, 'prompt_tokens', prompt_tokens)
            __dataclass__object_setattr(self, 'reused', reused)
            __dataclass__object_setattr(self, 'rounds', rounds)
            __dataclass__object_setattr(self, 'drafted', drafted)
            __dataclass__object_setattr(self, 'accepted', accepted)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tokens={self.tokens!r}")
            parts.append(f"prompt_tokens={self.prompt_tokens!r}")
            parts.append(f"reused={self.reused!r}")
            parts.append(f"rounds={self.rounds!r}")
            parts.append(f"drafted={self.drafted!r}")
            parts.append(f"accepted={self.accepted!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='e0f88af53c37946da5ac9f3bfda71fcd5e191902',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('capacity', True, True, None, True, False, False, None), 'instance', 'value',"
            " None, False, False, False), (('prefill_chunk', True, True, None, True, False, False, None), 'instance', '"
            "value', None, False, False, False), (('static', True, True, None, True, False, False, None), 'instance', '"
            "value', None, False, False, False), (('prefill_checkpoints', True, True, None, True, False, False, None), "
            "'instance', 'value', None, False, False, False), (('step_prefill_max', True, True, None, True, False, Fals"
            "e, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False"
            ",), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.inject', 'DecodeConfig'),
    ),
)
def _process_dataclass__e0f88af53c37946da5ac9f3bfda71fcd5e191902():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                capacity=self.capacity,
                prefill_chunk=self.prefill_chunk,
                static=self.static,
                prefill_checkpoints=self.prefill_checkpoints,
                step_prefill_max=self.step_prefill_max,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.capacity == other.capacity and
                self.prefill_chunk == other.prefill_chunk and
                self.static == other.static and
                self.prefill_checkpoints == other.prefill_checkpoints and
                self.step_prefill_max == other.step_prefill_max
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'capacity',
            'prefill_chunk',
            'static',
            'prefill_checkpoints',
            'step_prefill_max',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.capacity,
                self.prefill_chunk,
                self.static,
                self.prefill_checkpoints,
                self.step_prefill_max,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            capacity: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            prefill_chunk: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            static: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            prefill_checkpoints: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            step_prefill_max: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'capacity', capacity)
            __dataclass__object_setattr(self, 'prefill_chunk', prefill_chunk)
            __dataclass__object_setattr(self, 'static', static)
            __dataclass__object_setattr(self, 'prefill_checkpoints', prefill_checkpoints)
            __dataclass__object_setattr(self, 'step_prefill_max', step_prefill_max)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"capacity={self.capacity!r}")
            parts.append(f"prefill_chunk={self.prefill_chunk!r}")
            parts.append(f"static={self.static!r}")
            parts.append(f"prefill_checkpoints={self.prefill_checkpoints!r}")
            parts.append(f"step_prefill_max={self.step_prefill_max!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='90bf2cf94e50bb7fdb24aaf0b8f9c2db886d8402',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('mask', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('bias', True, True, None, True, False, False, None), 'instance', 'value', None,"
            " False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), ("
            "False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.processors', 'Contribution'),
    ),
)
def _process_dataclass__90bf2cf94e50bb7fdb24aaf0b8f9c2db886d8402():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                mask=self.mask,
                bias=self.bias,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.mask == other.mask and
                self.bias == other.bias
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'mask',
            'bias',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.mask,
                self.bias,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            mask: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            bias: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'mask', mask)
            __dataclass__object_setattr(self, 'bias', bias)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"mask={self.mask!r}")
            parts.append(f"bias={self.bias!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='4b53f5951353aba92336948103115e99cd03302d',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('tokens', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('q', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('q_d', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('tokens_host', True, True, None, True, False, False, None), 'instance', 'value'"
            ", None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),)"
            ", (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.rounds', 'Drafts'),
    ),
)
def _process_dataclass__4b53f5951353aba92336948103115e99cd03302d():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tokens=self.tokens,
                q=self.q,
                q_d=self.q_d,
                tokens_host=self.tokens_host,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tokens == other.tokens and
                self.q == other.q and
                self.q_d == other.q_d and
                self.tokens_host == other.tokens_host
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'tokens',
            'q',
            'q_d',
            'tokens_host',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.tokens,
                self.q,
                self.q_d,
                self.tokens_host,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            tokens: __dataclass__init__fields__0__annotation,
            q: __dataclass__init__fields__1__annotation,
            q_d: __dataclass__init__fields__2__annotation,
            tokens_host: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'tokens', tokens)
            __dataclass__object_setattr(self, 'q', q)
            __dataclass__object_setattr(self, 'q_d', q_d)
            __dataclass__object_setattr(self, 'tokens_host', tokens_host)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tokens={self.tokens!r}")
            parts.append(f"q={self.q!r}")
            parts.append(f"q_d={self.q_d!r}")
            parts.append(f"tokens_host={self.tokens_host!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ed6d679767f56a92f671092d3accfb1525a59a37',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('tokens', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('verified', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('drafts', True, True, None, True, False, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('accepted', True, True, None, True, False, False, None), 'instance', "
            "'missing', None, False, False, False), (('next_tok', True, True, None, True, False, False, None), 'instanc"
            "e', 'missing', None, False, False, False), (('next_arr', True, True, None, True, False, False, None), 'ins"
            "tance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, "
            "False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.rounds', 'Round'),
    ),
)
def _process_dataclass__ed6d679767f56a92f671092d3accfb1525a59a37():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tokens=self.tokens,
                verified=self.verified,
                drafts=self.drafts,
                accepted=self.accepted,
                next_tok=self.next_tok,
                next_arr=self.next_arr,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tokens == other.tokens and
                self.verified == other.verified and
                self.drafts == other.drafts and
                self.accepted == other.accepted and
                self.next_tok == other.next_tok and
                self.next_arr == other.next_arr
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'tokens',
            'verified',
            'drafts',
            'accepted',
            'next_tok',
            'next_arr',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.tokens,
                self.verified,
                self.drafts,
                self.accepted,
                self.next_tok,
                self.next_arr,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            tokens: __dataclass__init__fields__0__annotation,
            verified: __dataclass__init__fields__1__annotation,
            drafts: __dataclass__init__fields__2__annotation,
            accepted: __dataclass__init__fields__3__annotation,
            next_tok: __dataclass__init__fields__4__annotation,
            next_arr: __dataclass__init__fields__5__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'tokens', tokens)
            __dataclass__object_setattr(self, 'verified', verified)
            __dataclass__object_setattr(self, 'drafts', drafts)
            __dataclass__object_setattr(self, 'accepted', accepted)
            __dataclass__object_setattr(self, 'next_tok', next_tok)
            __dataclass__object_setattr(self, 'next_arr', next_arr)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tokens={self.tokens!r}")
            parts.append(f"verified={self.verified!r}")
            parts.append(f"drafts={self.drafts!r}")
            parts.append(f"accepted={self.accepted!r}")
            parts.append(f"next_tok={self.next_tok!r}")
            parts.append(f"next_arr={self.next_arr!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='674d186e2624799080fa22570d201646577319cd',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('logits', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('hidden', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('states', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('stacked', True, True, None, True, False, False, None), 'instance', 'mi"
            "ssing', None, False, False, False), (('step', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('toks_host', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ())"
            ", ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.rounds', 'Verified'),
    ),
)
def _process_dataclass__674d186e2624799080fa22570d201646577319cd():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                logits=self.logits,
                hidden=self.hidden,
                states=self.states,
                stacked=self.stacked,
                step=self.step,
                toks_host=self.toks_host,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.logits == other.logits and
                self.hidden == other.hidden and
                self.states == other.states and
                self.stacked == other.stacked and
                self.step == other.step and
                self.toks_host == other.toks_host
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'logits',
            'hidden',
            'states',
            'stacked',
            'step',
            'toks_host',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.logits,
                self.hidden,
                self.states,
                self.stacked,
                self.step,
                self.toks_host,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            logits: __dataclass__init__fields__0__annotation,
            hidden: __dataclass__init__fields__1__annotation,
            states: __dataclass__init__fields__2__annotation,
            stacked: __dataclass__init__fields__3__annotation,
            step: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            toks_host: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'logits', logits)
            __dataclass__object_setattr(self, 'hidden', hidden)
            __dataclass__object_setattr(self, 'states', states)
            __dataclass__object_setattr(self, 'stacked', stacked)
            __dataclass__object_setattr(self, 'step', step)
            __dataclass__object_setattr(self, 'toks_host', toks_host)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"logits={self.logits!r}")
            parts.append(f"hidden={self.hidden!r}")
            parts.append(f"states={self.states!r}")
            parts.append(f"stacked={self.stacked!r}")
            parts.append(f"step={self.step!r}")
            parts.append(f"toks_host={self.toks_host!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='16b89d653f75a765bb7ce2edf75b5a43c44ee1f8',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('prompt', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('max_new_tokens', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False), (('temperature', True, True, None, True, False, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('top_k', True, True, None, True, False, False, None), 'instanc"
            "e', 'value', None, False, False, False), (('top_p', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('min_p', True, True, None, True, False, False, None), 'instance'"
            ", 'value', None, False, False, False), (('seed', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False), (('presence_penalty', True, True, None, True, False, False, None), 'i"
            "nstance', 'value', None, False, False, False), (('frequency_penalty', True, True, None, True, False, False"
            ", None), 'instance', 'value', None, False, False, False), (('eos_ids', True, True, None, True, False, Fals"
            "e, None), 'instance', 'value', None, False, False, False), (('constraint', True, True, None, True, False, "
            "False, None), 'instance', 'value', None, False, False, False), (('on_token', True, True, None, True, False"
            ", False, None), 'instance', 'value', None, False, False, False), (('should_stop', True, True, None, True, "
            "False, False, None), 'instance', 'value', None, False, False, False), (('terminators', True, True, None, T"
            "rue, False, False, None), 'instance', 'value', None, False, False, False), (('observers', True, True, None"
            ", True, False, False, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), ("
            "False,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.runners', 'GenerationParams'),
    ),
)
def _process_dataclass__16b89d653f75a765bb7ce2edf75b5a43c44ee1f8():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__01__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__02__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__03__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__04__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__05__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__06__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default = __dataclass__spec.fields[8].default.must()
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default = __dataclass__spec.fields[9].default.must()
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__10__default = __dataclass__spec.fields[10].default.must()
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__11__default = __dataclass__spec.fields[11].default.must()
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__12__default = __dataclass__spec.fields[12].default.must()
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__13__default = __dataclass__spec.fields[13].default.must()
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__14__default = __dataclass__spec.fields[14].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                prompt=self.prompt,
                max_new_tokens=self.max_new_tokens,
                temperature=self.temperature,
                top_k=self.top_k,
                top_p=self.top_p,
                min_p=self.min_p,
                seed=self.seed,
                presence_penalty=self.presence_penalty,
                frequency_penalty=self.frequency_penalty,
                eos_ids=self.eos_ids,
                constraint=self.constraint,
                on_token=self.on_token,
                should_stop=self.should_stop,
                terminators=self.terminators,
                observers=self.observers,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.prompt == other.prompt and
                self.max_new_tokens == other.max_new_tokens and
                self.temperature == other.temperature and
                self.top_k == other.top_k and
                self.top_p == other.top_p and
                self.min_p == other.min_p and
                self.seed == other.seed and
                self.presence_penalty == other.presence_penalty and
                self.frequency_penalty == other.frequency_penalty and
                self.eos_ids == other.eos_ids and
                self.constraint == other.constraint and
                self.on_token == other.on_token and
                self.should_stop == other.should_stop and
                self.terminators == other.terminators and
                self.observers == other.observers
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'prompt',
            'max_new_tokens',
            'temperature',
            'top_k',
            'top_p',
            'min_p',
            'seed',
            'presence_penalty',
            'frequency_penalty',
            'eos_ids',
            'constraint',
            'on_token',
            'should_stop',
            'terminators',
            'observers',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.prompt,
                self.max_new_tokens,
                self.temperature,
                self.top_k,
                self.top_p,
                self.min_p,
                self.seed,
                self.presence_penalty,
                self.frequency_penalty,
                self.eos_ids,
                self.constraint,
                self.on_token,
                self.should_stop,
                self.terminators,
                self.observers,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            prompt: __dataclass__init__fields__00__annotation,
            max_new_tokens: __dataclass__init__fields__01__annotation = __dataclass__init__fields__01__default,
            temperature: __dataclass__init__fields__02__annotation = __dataclass__init__fields__02__default,
            top_k: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            top_p: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            min_p: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            seed: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            presence_penalty: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            frequency_penalty: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            eos_ids: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            constraint: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            on_token: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
            should_stop: __dataclass__init__fields__12__annotation = __dataclass__init__fields__12__default,
            terminators: __dataclass__init__fields__13__annotation = __dataclass__init__fields__13__default,
            observers: __dataclass__init__fields__14__annotation = __dataclass__init__fields__14__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'prompt', prompt)
            __dataclass__object_setattr(self, 'max_new_tokens', max_new_tokens)
            __dataclass__object_setattr(self, 'temperature', temperature)
            __dataclass__object_setattr(self, 'top_k', top_k)
            __dataclass__object_setattr(self, 'top_p', top_p)
            __dataclass__object_setattr(self, 'min_p', min_p)
            __dataclass__object_setattr(self, 'seed', seed)
            __dataclass__object_setattr(self, 'presence_penalty', presence_penalty)
            __dataclass__object_setattr(self, 'frequency_penalty', frequency_penalty)
            __dataclass__object_setattr(self, 'eos_ids', eos_ids)
            __dataclass__object_setattr(self, 'constraint', constraint)
            __dataclass__object_setattr(self, 'on_token', on_token)
            __dataclass__object_setattr(self, 'should_stop', should_stop)
            __dataclass__object_setattr(self, 'terminators', terminators)
            __dataclass__object_setattr(self, 'observers', observers)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"prompt={self.prompt!r}")
            parts.append(f"max_new_tokens={self.max_new_tokens!r}")
            parts.append(f"temperature={self.temperature!r}")
            parts.append(f"top_k={self.top_k!r}")
            parts.append(f"top_p={self.top_p!r}")
            parts.append(f"min_p={self.min_p!r}")
            parts.append(f"seed={self.seed!r}")
            parts.append(f"presence_penalty={self.presence_penalty!r}")
            parts.append(f"frequency_penalty={self.frequency_penalty!r}")
            parts.append(f"eos_ids={self.eos_ids!r}")
            parts.append(f"constraint={self.constraint!r}")
            parts.append(f"on_token={self.on_token!r}")
            parts.append(f"should_stop={self.should_stop!r}")
            parts.append(f"terminators={self.terminators!r}")
            parts.append(f"observers={self.observers!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a0494328b928629dea97dc032e1e9546c4e36fd4',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('tokens', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('cache', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('logits', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('hidden', True, True, None, True, False, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('draft', True, True, None, True, False, False, None), 'instance', 'mi"
            "ssing', None, False, False, False), (('earlier', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ())"
            ", ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.decode.state', 'Snapshot'),
    ),
)
def _process_dataclass__a0494328b928629dea97dc032e1e9546c4e36fd4():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tokens=self.tokens,
                cache=self.cache,
                logits=self.logits,
                hidden=self.hidden,
                draft=self.draft,
                earlier=self.earlier,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tokens == other.tokens and
                self.cache == other.cache and
                self.logits == other.logits and
                self.hidden == other.hidden and
                self.draft == other.draft and
                self.earlier == other.earlier
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            tokens: __dataclass__init__fields__0__annotation,
            cache: __dataclass__init__fields__1__annotation,
            logits: __dataclass__init__fields__2__annotation,
            hidden: __dataclass__init__fields__3__annotation,
            draft: __dataclass__init__fields__4__annotation,
            earlier: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            self.tokens = tokens
            self.cache = cache
            self.logits = logits
            self.hidden = hidden
            self.draft = draft
            self.earlier = earlier

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tokens={self.tokens!r}")
            parts.append(f"cache={self.cache!r}")
            parts.append(f"logits={self.logits!r}")
            parts.append(f"hidden={self.hidden!r}")
            parts.append(f"draft={self.draft!r}")
            parts.append(f"earlier={self.earlier!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='459db37141727f348b9f92b4091273bcf12a9780',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('ops', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('tok', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('runner', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('prefix_cache', True, True, None, True, False, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('protocol', True, True, None, True, False, False, None), 'instance', 'v"
            "alue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), "
            "((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.entrypoints.common', 'GenerationSetup'),
    ),
)
def _process_dataclass__459db37141727f348b9f92b4091273bcf12a9780():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                ops=self.ops,
                tok=self.tok,
                runner=self.runner,
                prefix_cache=self.prefix_cache,
                protocol=self.protocol,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.ops == other.ops and
                self.tok == other.tok and
                self.runner == other.runner and
                self.prefix_cache == other.prefix_cache and
                self.protocol == other.protocol
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'ops',
            'tok',
            'runner',
            'prefix_cache',
            'protocol',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.ops,
                self.tok,
                self.runner,
                self.prefix_cache,
                self.protocol,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            ops: __dataclass__init__fields__0__annotation,
            tok: __dataclass__init__fields__1__annotation,
            runner: __dataclass__init__fields__2__annotation,
            prefix_cache: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            protocol: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'ops', ops)
            __dataclass__object_setattr(self, 'tok', tok)
            __dataclass__object_setattr(self, 'runner', runner)
            __dataclass__object_setattr(self, 'prefix_cache', prefix_cache)
            __dataclass__object_setattr(self, 'protocol', protocol)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"ops={self.ops!r}")
            parts.append(f"tok={self.tok!r}")
            parts.append(f"runner={self.runner!r}")
            parts.append(f"prefix_cache={self.prefix_cache!r}")
            parts.append(f"protocol={self.protocol!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='d3bbe850a5e22133bde3f26822f24e8cfcb6c3ba',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('model', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('dtype', True, True, None, True, False, False, None), 'instance', 'value', N"
            "one, False, False, False), (('quant', True, True, None, True, False, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('group', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('policy', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('quant_search', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('cache_dir', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('mtp', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),"
            "), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.inject', 'LoadConfig'),
    ),
)
def _process_dataclass__d3bbe850a5e22133bde3f26822f24e8cfcb6c3ba():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__7__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__7__default = __dataclass__spec.fields[7].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                model=self.model,
                dtype=self.dtype,
                quant=self.quant,
                group=self.group,
                policy=self.policy,
                quant_search=self.quant_search,
                cache_dir=self.cache_dir,
                mtp=self.mtp,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.model == other.model and
                self.dtype == other.dtype and
                self.quant == other.quant and
                self.group == other.group and
                self.policy == other.policy and
                self.quant_search == other.quant_search and
                self.cache_dir == other.cache_dir and
                self.mtp == other.mtp
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'model',
            'dtype',
            'quant',
            'group',
            'policy',
            'quant_search',
            'cache_dir',
            'mtp',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.model,
                self.dtype,
                self.quant,
                self.group,
                self.policy,
                self.quant_search,
                self.cache_dir,
                self.mtp,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            model: __dataclass__init__fields__0__annotation,
            dtype: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            quant: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            group: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            policy: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            quant_search: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            cache_dir: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
            mtp: __dataclass__init__fields__7__annotation = __dataclass__init__fields__7__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'model', model)
            __dataclass__object_setattr(self, 'dtype', dtype)
            __dataclass__object_setattr(self, 'quant', quant)
            __dataclass__object_setattr(self, 'group', group)
            __dataclass__object_setattr(self, 'policy', policy)
            __dataclass__object_setattr(self, 'quant_search', quant_search)
            __dataclass__object_setattr(self, 'cache_dir', cache_dir)
            __dataclass__object_setattr(self, 'mtp', mtp)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"model={self.model!r}")
            parts.append(f"dtype={self.dtype!r}")
            parts.append(f"quant={self.quant!r}")
            parts.append(f"group={self.group!r}")
            parts.append(f"policy={self.policy!r}")
            parts.append(f"quant_search={self.quant_search!r}")
            parts.append(f"cache_dir={self.cache_dir!r}")
            parts.append(f"mtp={self.mtp!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='6f702ddd3cf10a47a0baf244e5b31d8a9f5daec9',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('root', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('hits', True, True, None, True, False, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('misses', True, True, None, True, False, False, None), 'instance', 'value', No"
            "ne, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ()"
            ", (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.paramcache', 'ParamCache'),
    ),
)
def _process_dataclass__6f702ddd3cf10a47a0baf244e5b31d8a9f5daec9():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                root=self.root,
                hits=self.hits,
                misses=self.misses,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.root == other.root and
                self.hits == other.hits and
                self.misses == other.misses
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            root: __dataclass__init__fields__0__annotation,
            hits: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            misses: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            self.root = root
            self.hits = hits
            self.misses = misses

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"root={self.root!r}")
            parts.append(f"hits={self.hits!r}")
            parts.append(f"misses={self.misses!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='fa702d7bd4a1b88a687628521864d8fa40ad274c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('params', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('acquired', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('quantized', True, True, None, True, False, False, None), 'instance', '"
            "missing', None, False, False, False), (('nbytes', True, True, None, True, False, False, None), 'instance',"
            " 'missing', None, False, False, False), (('backend', True, True, None, True, False, False, None), 'instanc"
            "e', 'missing', None, False, False, False), (('recipe', True, True, None, True, False, False, None), 'insta"
            "nce', 'missing', None, False, False, False), (('cache_root', True, True, None, True, False, False, None), "
            "'instance', 'value', None, False, False, False), (('cache_hits', True, True, None, True, False, False, Non"
            "e), 'instance', 'value', None, False, False, False), (('cache_misses', True, True, None, True, False, Fals"
            "e, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False"
            ",), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.pipeline', 'LoadReport'),
    ),
)
def _process_dataclass__fa702d7bd4a1b88a687628521864d8fa40ad274c():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__7__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__7__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__8__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__8__default = __dataclass__spec.fields[8].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                params=self.params,
                acquired=self.acquired,
                quantized=self.quantized,
                nbytes=self.nbytes,
                backend=self.backend,
                recipe=self.recipe,
                cache_root=self.cache_root,
                cache_hits=self.cache_hits,
                cache_misses=self.cache_misses,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.params == other.params and
                self.acquired == other.acquired and
                self.quantized == other.quantized and
                self.nbytes == other.nbytes and
                self.backend == other.backend and
                self.recipe == other.recipe and
                self.cache_root == other.cache_root and
                self.cache_hits == other.cache_hits and
                self.cache_misses == other.cache_misses
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'params',
            'acquired',
            'quantized',
            'nbytes',
            'backend',
            'recipe',
            'cache_root',
            'cache_hits',
            'cache_misses',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.params,
                self.acquired,
                self.quantized,
                self.nbytes,
                self.backend,
                self.recipe,
                self.cache_root,
                self.cache_hits,
                self.cache_misses,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            params: __dataclass__init__fields__0__annotation,
            acquired: __dataclass__init__fields__1__annotation,
            quantized: __dataclass__init__fields__2__annotation,
            nbytes: __dataclass__init__fields__3__annotation,
            backend: __dataclass__init__fields__4__annotation,
            recipe: __dataclass__init__fields__5__annotation,
            cache_root: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
            cache_hits: __dataclass__init__fields__7__annotation = __dataclass__init__fields__7__default,
            cache_misses: __dataclass__init__fields__8__annotation = __dataclass__init__fields__8__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'params', params)
            __dataclass__object_setattr(self, 'acquired', acquired)
            __dataclass__object_setattr(self, 'quantized', quantized)
            __dataclass__object_setattr(self, 'nbytes', nbytes)
            __dataclass__object_setattr(self, 'backend', backend)
            __dataclass__object_setattr(self, 'recipe', recipe)
            __dataclass__object_setattr(self, 'cache_root', cache_root)
            __dataclass__object_setattr(self, 'cache_hits', cache_hits)
            __dataclass__object_setattr(self, 'cache_misses', cache_misses)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"params={self.params!r}")
            parts.append(f"acquired={self.acquired!r}")
            parts.append(f"quantized={self.quantized!r}")
            parts.append(f"nbytes={self.nbytes!r}")
            parts.append(f"backend={self.backend!r}")
            parts.append(f"recipe={self.recipe!r}")
            parts.append(f"cache_root={self.cache_root!r}")
            parts.append(f"cache_hits={self.cache_hits!r}")
            parts.append(f"cache_misses={self.cache_misses!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a4f429b3f9470261fd754a6077f10dde35b9247d',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('fusions', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False), (('keep_f32', True, True, None, True, False, False, None), 'instance', 'value'"
            ", None, False, False, False), (('no_quant', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), (()"
            ",), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.plan', 'LayoutRules'),
    ),
)
def _process_dataclass__a4f429b3f9470261fd754a6077f10dde35b9247d():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                fusions=self.fusions,
                keep_f32=self.keep_f32,
                no_quant=self.no_quant,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.fusions == other.fusions and
                self.keep_f32 == other.keep_f32 and
                self.no_quant == other.no_quant
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'fusions',
            'keep_f32',
            'no_quant',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.fusions,
                self.keep_f32,
                self.no_quant,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            fusions: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            keep_f32: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            no_quant: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'fusions', fusions)
            __dataclass__object_setattr(self, 'keep_f32', keep_f32)
            __dataclass__object_setattr(self, 'no_quant', no_quant)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"fusions={self.fusions!r}")
            parts.append(f"keep_f32={self.keep_f32!r}")
            parts.append(f"no_quant={self.no_quant!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='26bd67d590d6f1f8116bd7993709418504855825',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('name', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('parts', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('bits', True, True, None, True, False, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('keep_f32', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), "
            "(), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.plan', 'ParamSpec'),
    ),
)
def _process_dataclass__26bd67d590d6f1f8116bd7993709418504855825():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                name=self.name,
                parts=self.parts,
                bits=self.bits,
                keep_f32=self.keep_f32,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.name == other.name and
                self.parts == other.parts and
                self.bits == other.bits and
                self.keep_f32 == other.keep_f32
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'name',
            'parts',
            'bits',
            'keep_f32',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.name,
                self.parts,
                self.bits,
                self.keep_f32,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            name: __dataclass__init__fields__0__annotation,
            parts: __dataclass__init__fields__1__annotation,
            bits: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            keep_f32: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'parts', parts)
            __dataclass__object_setattr(self, 'bits', bits)
            __dataclass__object_setattr(self, 'keep_f32', keep_f32)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"name={self.name!r}")
            parts.append(f"parts={self.parts!r}")
            parts.append(f"bits={self.bits!r}")
            parts.append(f"keep_f32={self.keep_f32!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='967fec2f38fde1ca9d1e27167b9d10de53b50889',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('name', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('fn', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (),"
            " (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.policies', 'PolicyEntry'),
    ),
)
def _process_dataclass__967fec2f38fde1ca9d1e27167b9d10de53b50889():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                name=self.name,
                fn=self.fn,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.name == other.name and
                self.fn == other.fn
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'name',
            'fn',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.name,
                self.fn,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            name: __dataclass__init__fields__0__annotation,
            fn: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'fn', fn)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"name={self.name!r}")
            parts.append(f"fn={self.fn!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='1fe6ccb05e22bf0dd9d203c6eaa832dcea7ad47a',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('quant', True, True, None, True, False, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('group', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('search', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('policy', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ()), ((),), (), "
            "(False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.recipe', 'LoadRecipe'),
    ),
)
def _process_dataclass__1fe6ccb05e22bf0dd9d203c6eaa832dcea7ad47a():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                quant=self.quant,
                group=self.group,
                search=self.search,
                policy=self.policy,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.quant == other.quant and
                self.group == other.group and
                self.search == other.search and
                self.policy == other.policy
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'quant',
            'group',
            'search',
            'policy',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.quant,
                self.group,
                self.search,
                self.policy,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            quant: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            group: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            search: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            policy: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'quant', quant)
            __dataclass__object_setattr(self, 'group', group)
            __dataclass__object_setattr(self, 'search', search)
            __dataclass__object_setattr(self, 'policy', policy)
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"quant={self.quant!r}")
            parts.append(f"group={self.group!r}")
            parts.append(f"search={self.search!r}")
            parts.append(f"policy={self.policy!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='56961e8578ade3eeae2cbaabf67736f1b44ad370',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('architecture', True, True, None, True, False, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('factory', True, True, None, True, False, False, None), 'instance', '"
            "missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()"
            "), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.registry', 'GgufSourceEntry'),
    ),
)
def _process_dataclass__56961e8578ade3eeae2cbaabf67736f1b44ad370():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                architecture=self.architecture,
                factory=self.factory,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.architecture == other.architecture and
                self.factory == other.factory
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'architecture',
            'factory',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.architecture,
                self.factory,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            architecture: __dataclass__init__fields__0__annotation,
            factory: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'architecture', architecture)
            __dataclass__object_setattr(self, 'factory', factory)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"architecture={self.architecture!r}")
            parts.append(f"factory={self.factory!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ef91f81ce9456a8c5f3e70c63b337d8ef03e2860',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('factory', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('model_types', True, True, None, True, False, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('default', True, True, None, True, False, False, None), 'instance', '"
            "value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()),"
            " ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.registry', 'HfSourceEntry'),
    ),
)
def _process_dataclass__ef91f81ce9456a8c5f3e70c63b337d8ef03e2860():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                factory=self.factory,
                model_types=self.model_types,
                default=self.default,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.factory == other.factory and
                self.model_types == other.model_types and
                self.default == other.default
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'factory',
            'model_types',
            'default',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.factory,
                self.model_types,
                self.default,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            factory: __dataclass__init__fields__0__annotation,
            model_types: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            default: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'factory', factory)
            __dataclass__object_setattr(self, 'model_types', model_types)
            __dataclass__object_setattr(self, 'default', default)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"factory={self.factory!r}")
            parts.append(f"model_types={self.model_types!r}")
            parts.append(f"default={self.default!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a25d38d1556fc05740a39181fd6ddea9d1feb36b',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('factory', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),"
            "), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.registry', 'OllamaSourceEntry'),
    ),
)
def _process_dataclass__a25d38d1556fc05740a39181fd6ddea9d1feb36b():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                factory=self.factory,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.factory == other.factory
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'factory',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.factory,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            factory: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'factory', factory)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"factory={self.factory!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='f52c35623891af87c5a38af76d1cb221df636c4b',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('architecture', True, True, None, True, False, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('reason', True, True, None, True, False, False, None), 'instance', 'm"
            "issing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ())"
            ", ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.registry', 'UnreadGgufEntry'),
    ),
)
def _process_dataclass__f52c35623891af87c5a38af76d1cb221df636c4b():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                architecture=self.architecture,
                reason=self.reason,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.architecture == other.architecture and
                self.reason == other.reason
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'architecture',
            'reason',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.architecture,
                self.reason,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            architecture: __dataclass__init__fields__0__annotation,
            reason: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'architecture', architecture)
            __dataclass__object_setattr(self, 'reason', reason)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"architecture={self.architecture!r}")
            parts.append(f"reason={self.reason!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='61eee654341468e0b903b290a26d55ca7efcd519',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('values', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('scale', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('bias', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('bits', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('group', True, True, None, True, False, False, None), 'instance', 'missin"
            "g', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), (()"
            ",), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.weights', 'NativeQuant'),
    ),
)
def _process_dataclass__61eee654341468e0b903b290a26d55ca7efcd519():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                values=self.values,
                scale=self.scale,
                bias=self.bias,
                bits=self.bits,
                group=self.group,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.values == other.values and
                self.scale == other.scale and
                self.bias == other.bias and
                self.bits == other.bits and
                self.group == other.group
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            values: __dataclass__init__fields__0__annotation,
            scale: __dataclass__init__fields__1__annotation,
            bias: __dataclass__init__fields__2__annotation,
            bits: __dataclass__init__fields__3__annotation,
            group: __dataclass__init__fields__4__annotation,
        ) -> __dataclass__None:
            self.values = values
            self.scale = scale
            self.bias = bias
            self.bits = bits
            self.group = group

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"values={self.values!r}")
            parts.append(f"scale={self.scale!r}")
            parts.append(f"bias={self.bias!r}")
            parts.append(f"bits={self.bits!r}")
            parts.append(f"group={self.group!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='0a4248d882884871a6c95e286c28594147baa7bd',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('manifest_path', True, True, None, True, False, False, None), 'instance', 'm"
            "issing', None, False, False, False), (('manifest', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('blobs_dir', True, True, None, True, False, False, None), 'inst"
            "ance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, F"
            "alse, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.load.weights', 'OllamaModel'),
    ),
)
def _process_dataclass__0a4248d882884871a6c95e286c28594147baa7bd():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                manifest_path=self.manifest_path,
                manifest=self.manifest,
                blobs_dir=self.blobs_dir,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.manifest_path == other.manifest_path and
                self.manifest == other.manifest and
                self.blobs_dir == other.blobs_dir
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            manifest_path: __dataclass__init__fields__0__annotation,
            manifest: __dataclass__init__fields__1__annotation,
            blobs_dir: __dataclass__init__fields__2__annotation,
        ) -> __dataclass__None:
            self.manifest_path = manifest_path
            self.manifest = manifest
            self.blobs_dir = blobs_dir

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"manifest_path={self.manifest_path!r}")
            parts.append(f"manifest={self.manifest!r}")
            parts.append(f"blobs_dir={self.blobs_dir!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ade290ff7f88c9889033c9c221036d238d221986',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('open_model', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('boundaries', True, True, None, True, False, False, None), 'instance', "
            "'missing', None, False, False, False), (('end_message', True, True, None, True, False, False, None), 'inst"
            "ance', 'missing', None, False, False, False), (('channels', True, True, None, True, False, False, None), '"
            "instance', 'missing', None, False, False, False), (('thinking', True, True, None, True, False, False, None"
            "), 'instance', 'missing', None, False, False, False), (('text', True, True, None, True, False, False, None"
            "), 'instance', 'missing', None, False, False, False), (('call', True, True, None, True, False, False, None"
            "), 'instance', 'missing', None, False, False, False), (('ends', True, True, None, True, False, False, None"
            "), 'instance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), ("
            "False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.inkling.constrain.framed', 'FrameTokens'),
    ),
)
def _process_dataclass__ade290ff7f88c9889033c9c221036d238d221986():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__7__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                open_model=self.open_model,
                boundaries=self.boundaries,
                end_message=self.end_message,
                channels=self.channels,
                thinking=self.thinking,
                text=self.text,
                call=self.call,
                ends=self.ends,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.open_model == other.open_model and
                self.boundaries == other.boundaries and
                self.end_message == other.end_message and
                self.channels == other.channels and
                self.thinking == other.thinking and
                self.text == other.text and
                self.call == other.call and
                self.ends == other.ends
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'open_model',
            'boundaries',
            'end_message',
            'channels',
            'thinking',
            'text',
            'call',
            'ends',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.open_model,
                self.boundaries,
                self.end_message,
                self.channels,
                self.thinking,
                self.text,
                self.call,
                self.ends,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            open_model: __dataclass__init__fields__0__annotation,
            boundaries: __dataclass__init__fields__1__annotation,
            end_message: __dataclass__init__fields__2__annotation,
            channels: __dataclass__init__fields__3__annotation,
            thinking: __dataclass__init__fields__4__annotation,
            text: __dataclass__init__fields__5__annotation,
            call: __dataclass__init__fields__6__annotation,
            ends: __dataclass__init__fields__7__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'open_model', open_model)
            __dataclass__object_setattr(self, 'boundaries', boundaries)
            __dataclass__object_setattr(self, 'end_message', end_message)
            __dataclass__object_setattr(self, 'channels', channels)
            __dataclass__object_setattr(self, 'thinking', thinking)
            __dataclass__object_setattr(self, 'text', text)
            __dataclass__object_setattr(self, 'call', call)
            __dataclass__object_setattr(self, 'ends', ends)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"open_model={self.open_model!r}")
            parts.append(f"boundaries={self.boundaries!r}")
            parts.append(f"end_message={self.end_message!r}")
            parts.append(f"channels={self.channels!r}")
            parts.append(f"thinking={self.thinking!r}")
            parts.append(f"text={self.text!r}")
            parts.append(f"call={self.call!r}")
            parts.append(f"ends={self.ends!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='dd51e34d686c9a0eab8e741e270b6c9e11f9c0a9',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('tok', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('frames', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('schema', True, True, None, True, False, False, None), 'instance', 'value',"
            " None, False, False, False), (('thinking', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('max_blank', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ()), (("
            "),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.inkling.constrain.framed', 'FramedJsonConstraint'),
        ('omllm.local.models.mistral.constrain.mistral', 'MistralJsonConstraint'),
        ('omllm.local.models.muse.constrain.atem', 'MuseJsonConstraint'),
    ),
)
def _process_dataclass__dd51e34d686c9a0eab8e741e270b6c9e11f9c0a9():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tok=self.tok,
                frames=self.frames,
                schema=self.schema,
                thinking=self.thinking,
                max_blank=self.max_blank,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tok == other.tok and
                self.frames == other.frames and
                self.schema == other.schema and
                self.thinking == other.thinking and
                self.max_blank == other.max_blank
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            tok: __dataclass__init__fields__0__annotation,
            frames: __dataclass__init__fields__1__annotation,
            schema: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            thinking: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            max_blank: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            self.tok = tok
            self.frames = frames
            self.schema = schema
            self.thinking = thinking
            self.max_blank = max_blank
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tok={self.tok!r}")
            parts.append(f"frames={self.frames!r}")
            parts.append(f"schema={self.schema!r}")
            parts.append(f"thinking={self.thinking!r}")
            parts.append(f"max_blank={self.max_blank!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='50ae3d322305226964b82297b512afad52187da2',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('tok', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('frames', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('thinking', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('max_blank', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ()), (("
            "),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.inkling.constrain.framed', 'FramedPlainConstraint'),
        ('omllm.local.models.mistral.constrain.mistral', 'MistralPlainConstraint'),
        ('omllm.local.models.muse.constrain.atem', 'MusePlainConstraint'),
    ),
)
def _process_dataclass__50ae3d322305226964b82297b512afad52187da2():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tok=self.tok,
                frames=self.frames,
                thinking=self.thinking,
                max_blank=self.max_blank,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tok == other.tok and
                self.frames == other.frames and
                self.thinking == other.thinking and
                self.max_blank == other.max_blank
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            tok: __dataclass__init__fields__0__annotation,
            frames: __dataclass__init__fields__1__annotation,
            thinking: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            max_blank: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            self.tok = tok
            self.frames = frames
            self.thinking = thinking
            self.max_blank = max_blank
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tok={self.tok!r}")
            parts.append(f"frames={self.frames!r}")
            parts.append(f"thinking={self.thinking!r}")
            parts.append(f"max_blank={self.max_blank!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='97078be9d12f47deac9a783b9a1c5932ad11d597',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('tok', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('frames', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('tools', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('spelling', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('tool_choice', True, True, None, True, False, False, None), 'instance'"
            ", 'value', None, False, False, False), (('thinking', True, True, None, True, False, False, None), 'instanc"
            "e', 'value', None, False, False, False), (('max_blank', True, True, None, True, False, False, None), 'inst"
            "ance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, Tru"
            "e, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.inkling.constrain.framed', 'FramedToolConstraint'),
    ),
)
def _process_dataclass__97078be9d12f47deac9a783b9a1c5932ad11d597():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tok=self.tok,
                frames=self.frames,
                tools=self.tools,
                spelling=self.spelling,
                tool_choice=self.tool_choice,
                thinking=self.thinking,
                max_blank=self.max_blank,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tok == other.tok and
                self.frames == other.frames and
                self.tools == other.tools and
                self.spelling == other.spelling and
                self.tool_choice == other.tool_choice and
                self.thinking == other.thinking and
                self.max_blank == other.max_blank
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            tok: __dataclass__init__fields__0__annotation,
            frames: __dataclass__init__fields__1__annotation,
            tools: __dataclass__init__fields__2__annotation,
            spelling: __dataclass__init__fields__3__annotation,
            tool_choice: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            thinking: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            max_blank: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
        ) -> __dataclass__None:
            self.tok = tok
            self.frames = frames
            self.tools = tools
            self.spelling = spelling
            self.tool_choice = tool_choice
            self.thinking = thinking
            self.max_blank = max_blank
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tok={self.tok!r}")
            parts.append(f"frames={self.frames!r}")
            parts.append(f"tools={self.tools!r}")
            parts.append(f"spelling={self.spelling!r}")
            parts.append(f"tool_choice={self.tool_choice!r}")
            parts.append(f"thinking={self.thinking!r}")
            parts.append(f"max_blank={self.max_blank!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='208f8c13a134465e971a023386438ae8886deaef',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('vocab_size', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('hidden_size', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('embed_size', True, True, None, True, False, False, None), 'ins"
            "tance', 'missing', None, False, False, False), (('num_layers', True, True, None, True, False, False, None)"
            ", 'instance', 'missing', None, False, False, False), (('rms_eps', True, True, None, True, False, False, No"
            "ne), 'instance', 'missing', None, False, False, False), (('num_heads', True, True, None, True, False, Fals"
            "e, None), 'instance', 'missing', None, False, False, False), (('num_kv_heads', True, True, None, True, Fal"
            "se, False, None), 'instance', 'missing', None, False, False, False), (('head_dim', True, True, None, True,"
            " False, False, None), 'instance', 'missing', None, False, False, False), (('window', True, True, None, Tru"
            "e, False, False, None), 'instance', 'missing', None, False, False, False), (('local_layers', True, True, N"
            "one, True, False, False, None), 'instance', 'missing', None, False, False, False), (('rel_dim', True, True"
            ", None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('rel_extent', True"
            ", True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('qk_clip', T"
            "rue, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('rel_clip"
            "', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('log_"
            "scale_floor', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, Fals"
            "e), (('log_scale_alpha', True, True, None, True, False, False, None), 'instance', 'missing', None, False, "
            "False, False), (('conv_kernel', True, True, None, True, False, False, None), 'instance', 'missing', None, "
            "False, False, False), (('num_experts', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('num_experts_per_tok', True, True, None, True, False, False, None), 'instan"
            "ce', 'missing', None, False, False, False), (('moe_intermediate_size', True, True, None, True, False, Fals"
            "e, None), 'instance', 'missing', None, False, False, False), (('route_scale', True, True, None, True, Fals"
            "e, False, None), 'instance', 'missing', None, False, False, False), (('gate_softcap', True, True, None, Tr"
            "ue, False, False, None), 'instance', 'missing', None, False, False, False), (('up_softcap', True, True, No"
            "ne, True, False, False, None), 'instance', 'missing', None, False, False, False), (('block_layers', True, "
            "True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('loop_start', "
            "True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('loop_en"
            "d', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('loo"
            "p_passes', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False),"
            " (('loop_gate_rank', True, True, None, True, False, False, None), 'instance', 'missing', None, False, Fals"
            "e, False), (('logit_softcap', True, True, None, True, False, False, None), 'instance', 'missing', None, Fa"
            "lse, False, False), (('context_length', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False), (('eos_id', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False), (('draft', True, True, None, True, False, False, None), 'instance', 'value', N"
            "one, False, False, False), (('extra', True, True, None, True, False, False, None), 'instance', 'factory', "
            "None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.inkling.core.config', 'Inkling2Config'),
    ),
)
def _process_dataclass__208f8c13a134465e971a023386438ae8886deaef():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__15__annotation = __dataclass__spec.fields[15].annotation
        __dataclass__init__fields__16__annotation = __dataclass__spec.fields[16].annotation
        __dataclass__init__fields__17__annotation = __dataclass__spec.fields[17].annotation
        __dataclass__init__fields__18__annotation = __dataclass__spec.fields[18].annotation
        __dataclass__init__fields__19__annotation = __dataclass__spec.fields[19].annotation
        __dataclass__init__fields__20__annotation = __dataclass__spec.fields[20].annotation
        __dataclass__init__fields__21__annotation = __dataclass__spec.fields[21].annotation
        __dataclass__init__fields__22__annotation = __dataclass__spec.fields[22].annotation
        __dataclass__init__fields__23__annotation = __dataclass__spec.fields[23].annotation
        __dataclass__init__fields__24__annotation = __dataclass__spec.fields[24].annotation
        __dataclass__init__fields__25__annotation = __dataclass__spec.fields[25].annotation
        __dataclass__init__fields__26__annotation = __dataclass__spec.fields[26].annotation
        __dataclass__init__fields__27__annotation = __dataclass__spec.fields[27].annotation
        __dataclass__init__fields__28__annotation = __dataclass__spec.fields[28].annotation
        __dataclass__init__fields__29__annotation = __dataclass__spec.fields[29].annotation
        __dataclass__init__fields__29__default = __dataclass__spec.fields[29].default.must()
        __dataclass__init__fields__30__annotation = __dataclass__spec.fields[30].annotation
        __dataclass__init__fields__30__default = __dataclass__spec.fields[30].default.must()
        __dataclass__init__fields__31__annotation = __dataclass__spec.fields[31].annotation
        __dataclass__init__fields__31__default = __dataclass__spec.fields[31].default.must()
        __dataclass__init__fields__32__annotation = __dataclass__spec.fields[32].annotation
        __dataclass__init__fields__32__default_factory = __dataclass__spec.fields[32].default.must().fn
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                vocab_size=self.vocab_size,
                hidden_size=self.hidden_size,
                embed_size=self.embed_size,
                num_layers=self.num_layers,
                rms_eps=self.rms_eps,
                num_heads=self.num_heads,
                num_kv_heads=self.num_kv_heads,
                head_dim=self.head_dim,
                window=self.window,
                local_layers=self.local_layers,
                rel_dim=self.rel_dim,
                rel_extent=self.rel_extent,
                qk_clip=self.qk_clip,
                rel_clip=self.rel_clip,
                log_scale_floor=self.log_scale_floor,
                log_scale_alpha=self.log_scale_alpha,
                conv_kernel=self.conv_kernel,
                num_experts=self.num_experts,
                num_experts_per_tok=self.num_experts_per_tok,
                moe_intermediate_size=self.moe_intermediate_size,
                route_scale=self.route_scale,
                gate_softcap=self.gate_softcap,
                up_softcap=self.up_softcap,
                block_layers=self.block_layers,
                loop_start=self.loop_start,
                loop_end=self.loop_end,
                loop_passes=self.loop_passes,
                loop_gate_rank=self.loop_gate_rank,
                logit_softcap=self.logit_softcap,
                context_length=self.context_length,
                eos_id=self.eos_id,
                draft=self.draft,
                extra=self.extra,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.vocab_size == other.vocab_size and
                self.hidden_size == other.hidden_size and
                self.embed_size == other.embed_size and
                self.num_layers == other.num_layers and
                self.rms_eps == other.rms_eps and
                self.num_heads == other.num_heads and
                self.num_kv_heads == other.num_kv_heads and
                self.head_dim == other.head_dim and
                self.window == other.window and
                self.local_layers == other.local_layers and
                self.rel_dim == other.rel_dim and
                self.rel_extent == other.rel_extent and
                self.qk_clip == other.qk_clip and
                self.rel_clip == other.rel_clip and
                self.log_scale_floor == other.log_scale_floor and
                self.log_scale_alpha == other.log_scale_alpha and
                self.conv_kernel == other.conv_kernel and
                self.num_experts == other.num_experts and
                self.num_experts_per_tok == other.num_experts_per_tok and
                self.moe_intermediate_size == other.moe_intermediate_size and
                self.route_scale == other.route_scale and
                self.gate_softcap == other.gate_softcap and
                self.up_softcap == other.up_softcap and
                self.block_layers == other.block_layers and
                self.loop_start == other.loop_start and
                self.loop_end == other.loop_end and
                self.loop_passes == other.loop_passes and
                self.loop_gate_rank == other.loop_gate_rank and
                self.logit_softcap == other.logit_softcap and
                self.context_length == other.context_length and
                self.eos_id == other.eos_id and
                self.draft == other.draft and
                self.extra == other.extra
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            vocab_size: __dataclass__init__fields__00__annotation,
            hidden_size: __dataclass__init__fields__01__annotation,
            embed_size: __dataclass__init__fields__02__annotation,
            num_layers: __dataclass__init__fields__03__annotation,
            rms_eps: __dataclass__init__fields__04__annotation,
            num_heads: __dataclass__init__fields__05__annotation,
            num_kv_heads: __dataclass__init__fields__06__annotation,
            head_dim: __dataclass__init__fields__07__annotation,
            window: __dataclass__init__fields__08__annotation,
            local_layers: __dataclass__init__fields__09__annotation,
            rel_dim: __dataclass__init__fields__10__annotation,
            rel_extent: __dataclass__init__fields__11__annotation,
            qk_clip: __dataclass__init__fields__12__annotation,
            rel_clip: __dataclass__init__fields__13__annotation,
            log_scale_floor: __dataclass__init__fields__14__annotation,
            log_scale_alpha: __dataclass__init__fields__15__annotation,
            conv_kernel: __dataclass__init__fields__16__annotation,
            num_experts: __dataclass__init__fields__17__annotation,
            num_experts_per_tok: __dataclass__init__fields__18__annotation,
            moe_intermediate_size: __dataclass__init__fields__19__annotation,
            route_scale: __dataclass__init__fields__20__annotation,
            gate_softcap: __dataclass__init__fields__21__annotation,
            up_softcap: __dataclass__init__fields__22__annotation,
            block_layers: __dataclass__init__fields__23__annotation,
            loop_start: __dataclass__init__fields__24__annotation,
            loop_end: __dataclass__init__fields__25__annotation,
            loop_passes: __dataclass__init__fields__26__annotation,
            loop_gate_rank: __dataclass__init__fields__27__annotation,
            logit_softcap: __dataclass__init__fields__28__annotation,
            context_length: __dataclass__init__fields__29__annotation = __dataclass__init__fields__29__default,
            eos_id: __dataclass__init__fields__30__annotation = __dataclass__init__fields__30__default,
            draft: __dataclass__init__fields__31__annotation = __dataclass__init__fields__31__default,
            extra: __dataclass__init__fields__32__annotation = __dataclass__HAS_DEFAULT_FACTORY,
        ) -> __dataclass__None:
            if extra is __dataclass__HAS_DEFAULT_FACTORY:
                extra = __dataclass__init__fields__32__default_factory()
            self.vocab_size = vocab_size
            self.hidden_size = hidden_size
            self.embed_size = embed_size
            self.num_layers = num_layers
            self.rms_eps = rms_eps
            self.num_heads = num_heads
            self.num_kv_heads = num_kv_heads
            self.head_dim = head_dim
            self.window = window
            self.local_layers = local_layers
            self.rel_dim = rel_dim
            self.rel_extent = rel_extent
            self.qk_clip = qk_clip
            self.rel_clip = rel_clip
            self.log_scale_floor = log_scale_floor
            self.log_scale_alpha = log_scale_alpha
            self.conv_kernel = conv_kernel
            self.num_experts = num_experts
            self.num_experts_per_tok = num_experts_per_tok
            self.moe_intermediate_size = moe_intermediate_size
            self.route_scale = route_scale
            self.gate_softcap = gate_softcap
            self.up_softcap = up_softcap
            self.block_layers = block_layers
            self.loop_start = loop_start
            self.loop_end = loop_end
            self.loop_passes = loop_passes
            self.loop_gate_rank = loop_gate_rank
            self.logit_softcap = logit_softcap
            self.context_length = context_length
            self.eos_id = eos_id
            self.draft = draft
            self.extra = extra
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"vocab_size={self.vocab_size!r}")
            parts.append(f"hidden_size={self.hidden_size!r}")
            parts.append(f"embed_size={self.embed_size!r}")
            parts.append(f"num_layers={self.num_layers!r}")
            parts.append(f"rms_eps={self.rms_eps!r}")
            parts.append(f"num_heads={self.num_heads!r}")
            parts.append(f"num_kv_heads={self.num_kv_heads!r}")
            parts.append(f"head_dim={self.head_dim!r}")
            parts.append(f"window={self.window!r}")
            parts.append(f"local_layers={self.local_layers!r}")
            parts.append(f"rel_dim={self.rel_dim!r}")
            parts.append(f"rel_extent={self.rel_extent!r}")
            parts.append(f"qk_clip={self.qk_clip!r}")
            parts.append(f"rel_clip={self.rel_clip!r}")
            parts.append(f"log_scale_floor={self.log_scale_floor!r}")
            parts.append(f"log_scale_alpha={self.log_scale_alpha!r}")
            parts.append(f"conv_kernel={self.conv_kernel!r}")
            parts.append(f"num_experts={self.num_experts!r}")
            parts.append(f"num_experts_per_tok={self.num_experts_per_tok!r}")
            parts.append(f"moe_intermediate_size={self.moe_intermediate_size!r}")
            parts.append(f"route_scale={self.route_scale!r}")
            parts.append(f"gate_softcap={self.gate_softcap!r}")
            parts.append(f"up_softcap={self.up_softcap!r}")
            parts.append(f"block_layers={self.block_layers!r}")
            parts.append(f"loop_start={self.loop_start!r}")
            parts.append(f"loop_end={self.loop_end!r}")
            parts.append(f"loop_passes={self.loop_passes!r}")
            parts.append(f"loop_gate_rank={self.loop_gate_rank!r}")
            parts.append(f"logit_softcap={self.logit_softcap!r}")
            parts.append(f"context_length={self.context_length!r}")
            parts.append(f"eos_id={self.eos_id!r}")
            parts.append(f"draft={self.draft!r}")
            parts.append(f"extra={self.extra!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a2a705672ae6f091b45677b9742d6c22236c4bc1',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('hidden_size', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('num_layers', True, True, None, True, False, False, None), 'instance',"
            " 'missing', None, False, False, False), (('num_heads', True, True, None, True, False, False, None), 'insta"
            "nce', 'missing', None, False, False, False), (('num_kv_heads', True, True, None, True, False, False, None)"
            ", 'instance', 'missing', None, False, False, False), (('head_dim', True, True, None, True, False, False, N"
            "one), 'instance', 'missing', None, False, False, False), (('intermediate_size', True, True, None, True, Fa"
            "lse, False, None), 'instance', 'missing', None, False, False, False), (('rms_eps', True, True, None, True,"
            " False, False, None), 'instance', 'missing', None, False, False, False), (('rope_theta', True, True, None,"
            " True, False, False, None), 'instance', 'missing', None, False, False, False), (('window', True, True, Non"
            "e, True, False, False, None), 'instance', 'missing', None, False, False, False), (('local_layers', True, T"
            "rue, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('block', True, "
            "True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('markov_rank',"
            " True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('taps',"
            " True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False)), False, 0"
            ", ()), ((False,), (False,), (), (False,), (False, True, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.inkling.core.dspark.config', 'DsparkConfig'),
    ),
)
def _process_dataclass__a2a705672ae6f091b45677b9742d6c22236c4bc1():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                hidden_size=self.hidden_size,
                num_layers=self.num_layers,
                num_heads=self.num_heads,
                num_kv_heads=self.num_kv_heads,
                head_dim=self.head_dim,
                intermediate_size=self.intermediate_size,
                rms_eps=self.rms_eps,
                rope_theta=self.rope_theta,
                window=self.window,
                local_layers=self.local_layers,
                block=self.block,
                markov_rank=self.markov_rank,
                taps=self.taps,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.hidden_size == other.hidden_size and
                self.num_layers == other.num_layers and
                self.num_heads == other.num_heads and
                self.num_kv_heads == other.num_kv_heads and
                self.head_dim == other.head_dim and
                self.intermediate_size == other.intermediate_size and
                self.rms_eps == other.rms_eps and
                self.rope_theta == other.rope_theta and
                self.window == other.window and
                self.local_layers == other.local_layers and
                self.block == other.block and
                self.markov_rank == other.markov_rank and
                self.taps == other.taps
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'hidden_size',
            'num_layers',
            'num_heads',
            'num_kv_heads',
            'head_dim',
            'intermediate_size',
            'rms_eps',
            'rope_theta',
            'window',
            'local_layers',
            'block',
            'markov_rank',
            'taps',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.hidden_size,
                self.num_layers,
                self.num_heads,
                self.num_kv_heads,
                self.head_dim,
                self.intermediate_size,
                self.rms_eps,
                self.rope_theta,
                self.window,
                self.local_layers,
                self.block,
                self.markov_rank,
                self.taps,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            hidden_size: __dataclass__init__fields__00__annotation,
            num_layers: __dataclass__init__fields__01__annotation,
            num_heads: __dataclass__init__fields__02__annotation,
            num_kv_heads: __dataclass__init__fields__03__annotation,
            head_dim: __dataclass__init__fields__04__annotation,
            intermediate_size: __dataclass__init__fields__05__annotation,
            rms_eps: __dataclass__init__fields__06__annotation,
            rope_theta: __dataclass__init__fields__07__annotation,
            window: __dataclass__init__fields__08__annotation,
            local_layers: __dataclass__init__fields__09__annotation,
            block: __dataclass__init__fields__10__annotation,
            markov_rank: __dataclass__init__fields__11__annotation,
            taps: __dataclass__init__fields__12__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'hidden_size', hidden_size)
            __dataclass__object_setattr(self, 'num_layers', num_layers)
            __dataclass__object_setattr(self, 'num_heads', num_heads)
            __dataclass__object_setattr(self, 'num_kv_heads', num_kv_heads)
            __dataclass__object_setattr(self, 'head_dim', head_dim)
            __dataclass__object_setattr(self, 'intermediate_size', intermediate_size)
            __dataclass__object_setattr(self, 'rms_eps', rms_eps)
            __dataclass__object_setattr(self, 'rope_theta', rope_theta)
            __dataclass__object_setattr(self, 'window', window)
            __dataclass__object_setattr(self, 'local_layers', local_layers)
            __dataclass__object_setattr(self, 'block', block)
            __dataclass__object_setattr(self, 'markov_rank', markov_rank)
            __dataclass__object_setattr(self, 'taps', taps)
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"hidden_size={self.hidden_size!r}")
            parts.append(f"num_layers={self.num_layers!r}")
            parts.append(f"num_heads={self.num_heads!r}")
            parts.append(f"num_kv_heads={self.num_kv_heads!r}")
            parts.append(f"head_dim={self.head_dim!r}")
            parts.append(f"intermediate_size={self.intermediate_size!r}")
            parts.append(f"rms_eps={self.rms_eps!r}")
            parts.append(f"rope_theta={self.rope_theta!r}")
            parts.append(f"window={self.window!r}")
            parts.append(f"local_layers={self.local_layers!r}")
            parts.append(f"block={self.block!r}")
            parts.append(f"markov_rank={self.markov_rank!r}")
            parts.append(f"taps={self.taps!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='61e297988a819b71ba1000a7282a0d7e0307ff08',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('think', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('think_end', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('tool_calls', True, True, None, True, False, False, None), 'instance', "
            "'missing', None, False, False, False), (('args', True, True, None, True, False, False, None), 'instance', "
            "'missing', None, False, False, False), (('ends', True, True, None, True, False, False, None), 'instance', "
            "'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ("
            ")), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.mistral.constrain.mistral', 'MistralFrameTokens'),
    ),
)
def _process_dataclass__61e297988a819b71ba1000a7282a0d7e0307ff08():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                think=self.think,
                think_end=self.think_end,
                tool_calls=self.tool_calls,
                args=self.args,
                ends=self.ends,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.think == other.think and
                self.think_end == other.think_end and
                self.tool_calls == other.tool_calls and
                self.args == other.args and
                self.ends == other.ends
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'think',
            'think_end',
            'tool_calls',
            'args',
            'ends',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.think,
                self.think_end,
                self.tool_calls,
                self.args,
                self.ends,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            think: __dataclass__init__fields__0__annotation,
            think_end: __dataclass__init__fields__1__annotation,
            tool_calls: __dataclass__init__fields__2__annotation,
            args: __dataclass__init__fields__3__annotation,
            ends: __dataclass__init__fields__4__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'think', think)
            __dataclass__object_setattr(self, 'think_end', think_end)
            __dataclass__object_setattr(self, 'tool_calls', tool_calls)
            __dataclass__object_setattr(self, 'args', args)
            __dataclass__object_setattr(self, 'ends', ends)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"think={self.think!r}")
            parts.append(f"think_end={self.think_end!r}")
            parts.append(f"tool_calls={self.tool_calls!r}")
            parts.append(f"args={self.args!r}")
            parts.append(f"ends={self.ends!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ce62ab4f8ccaac3b8f07d48741739b2a82b4affb',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('tok', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('frames', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('tools', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('tool_choice', True, True, None, True, False, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('thinking', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False), (('max_blank', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ("
            ")), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.mistral.constrain.mistral', 'MistralToolConstraint'),
        ('omllm.local.models.muse.constrain.atem', 'MuseToolConstraint'),
    ),
)
def _process_dataclass__ce62ab4f8ccaac3b8f07d48741739b2a82b4affb():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tok=self.tok,
                frames=self.frames,
                tools=self.tools,
                tool_choice=self.tool_choice,
                thinking=self.thinking,
                max_blank=self.max_blank,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tok == other.tok and
                self.frames == other.frames and
                self.tools == other.tools and
                self.tool_choice == other.tool_choice and
                self.thinking == other.thinking and
                self.max_blank == other.max_blank
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            tok: __dataclass__init__fields__0__annotation,
            frames: __dataclass__init__fields__1__annotation,
            tools: __dataclass__init__fields__2__annotation,
            tool_choice: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            thinking: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            max_blank: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            self.tok = tok
            self.frames = frames
            self.tools = tools
            self.tool_choice = tool_choice
            self.thinking = thinking
            self.max_blank = max_blank
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tok={self.tok!r}")
            parts.append(f"frames={self.frames!r}")
            parts.append(f"tools={self.tools!r}")
            parts.append(f"tool_choice={self.tool_choice!r}")
            parts.append(f"thinking={self.thinking!r}")
            parts.append(f"max_blank={self.max_blank!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ff54438fd837c4768ff864a38e1ad0e0d7bbf6dc',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('vocab_size', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('hidden_size', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('num_layers', True, True, None, True, False, False, None), 'ins"
            "tance', 'value', None, False, False, False), (('hybrid_layer_pattern', True, True, None, True, False, Fals"
            "e, None), 'instance', 'value', None, False, False, False), (('head_dim', True, True, None, True, False, Fa"
            "lse, None), 'instance', 'value', None, False, False, False), (('intermediate_size', True, True, None, True"
            ", False, False, None), 'instance', 'value', None, False, False, False), (('num_heads', True, True, None, T"
            "rue, False, False, None), 'instance', 'value', None, False, False, False), (('num_kv_heads', True, True, N"
            "one, True, False, False, None), 'instance', 'value', None, False, False, False), (('rms_eps', True, True, "
            "None, True, False, False, None), 'instance', 'value', None, False, False, False), (('tied_embeddings', Tru"
            "e, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('max_position"
            "_embeddings', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False)"
            ", (('ffn_type', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, Fals"
            "e), (('squared_relu_tanh_clamp_scale', True, True, None, True, False, False, None), 'instance', 'value', N"
            "one, False, False, False), (('num_residuals', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('wide_embedding', True, True, None, True, False, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('write_init_scale', True, True, None, True, False, False, None"
            "), 'instance', 'value', None, False, False, False), (('retention_max_forget', True, True, None, True, Fals"
            "e, False, None), 'instance', 'value', None, False, False, False), (('gdp_qk_heads', True, True, None, True"
            ", False, False, None), 'instance', 'value', None, False, False, False), (('gdp_v_heads', True, True, None,"
            " True, False, False, None), 'instance', 'value', None, False, False, False), (('gdp_qk_head_dim', True, Tr"
            "ue, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('gdp_v_head_dim', "
            "True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('gdp_conv_"
            "kernel', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('"
            "gdp_num_householder', True, True, None, True, False, False, None), 'instance', 'value', None, False, False"
            ", False), (('gdp_output_gate', True, True, None, True, False, False, None), 'instance', 'value', None, Fal"
            "se, False, False), (('dsa_topk', True, True, None, True, False, False, None), 'instance', 'value', None, F"
            "alse, False, False), (('dsa_heads', True, True, None, True, False, False, None), 'instance', 'value', None"
            ", False, False, False), (('dsa_head_dim', True, True, None, True, False, False, None), 'instance', 'value'"
            ", None, False, False, False), (('dsa_norm_eps', True, True, None, True, False, False, None), 'instance', '"
            "value', None, False, False, False), (('num_experts', True, True, None, True, False, False, None), 'instanc"
            "e', 'value', None, False, False, False), (('num_experts_per_tok', True, True, None, True, False, False, No"
            "ne), 'instance', 'value', None, False, False, False), (('routed_scale', True, True, None, True, False, Fal"
            "se, None), 'instance', 'value', None, False, False, False), (('expert_hidden_dim', True, True, None, True,"
            " False, False, None), 'instance', 'value', None, False, False, False), (('expert_latent_dim', True, True, "
            "None, True, False, False, None), 'instance', 'value', None, False, False, False), (('expert_latent_rms_nor"
            "m', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('num_s"
            "hared_experts', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, Fals"
            "e), (('shortcut_moe_pos1', True, True, None, True, False, False, None), 'instance', 'value', None, False, "
            "False, False), (('renorm_strategy', True, True, None, True, False, False, None), 'instance', 'value', None"
            ", False, False, False), (('use_load_balancing_bias', True, True, None, True, False, False, None), 'instanc"
            "e', 'value', None, False, False, False), (('router_bias_space', True, True, None, True, False, False, None"
            "), 'instance', 'value', None, False, False, False), (('bos_id', True, True, None, True, False, False, None"
            "), 'instance', 'value', None, False, False, False), (('eos_id', True, True, None, True, False, False, None"
            "), 'instance', 'value', None, False, False, False), (('mtp', True, True, None, True, False, False, None), "
            "'instance', 'value', None, False, False, False), (('extra', True, True, None, True, False, False, None), '"
            "instance', 'factory', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (Fals"
            "e, True, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.mistral.core.config', 'Mistral5Config'),
    ),
)
def _process_dataclass__ff54438fd837c4768ff864a38e1ad0e0d7bbf6dc():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__02__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__03__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__04__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__05__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__06__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default = __dataclass__spec.fields[8].default.must()
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default = __dataclass__spec.fields[9].default.must()
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__10__default = __dataclass__spec.fields[10].default.must()
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__11__default = __dataclass__spec.fields[11].default.must()
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__12__default = __dataclass__spec.fields[12].default.must()
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__13__default = __dataclass__spec.fields[13].default.must()
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__14__default = __dataclass__spec.fields[14].default.must()
        __dataclass__init__fields__15__annotation = __dataclass__spec.fields[15].annotation
        __dataclass__init__fields__15__default = __dataclass__spec.fields[15].default.must()
        __dataclass__init__fields__16__annotation = __dataclass__spec.fields[16].annotation
        __dataclass__init__fields__16__default = __dataclass__spec.fields[16].default.must()
        __dataclass__init__fields__17__annotation = __dataclass__spec.fields[17].annotation
        __dataclass__init__fields__17__default = __dataclass__spec.fields[17].default.must()
        __dataclass__init__fields__18__annotation = __dataclass__spec.fields[18].annotation
        __dataclass__init__fields__18__default = __dataclass__spec.fields[18].default.must()
        __dataclass__init__fields__19__annotation = __dataclass__spec.fields[19].annotation
        __dataclass__init__fields__19__default = __dataclass__spec.fields[19].default.must()
        __dataclass__init__fields__20__annotation = __dataclass__spec.fields[20].annotation
        __dataclass__init__fields__20__default = __dataclass__spec.fields[20].default.must()
        __dataclass__init__fields__21__annotation = __dataclass__spec.fields[21].annotation
        __dataclass__init__fields__21__default = __dataclass__spec.fields[21].default.must()
        __dataclass__init__fields__22__annotation = __dataclass__spec.fields[22].annotation
        __dataclass__init__fields__22__default = __dataclass__spec.fields[22].default.must()
        __dataclass__init__fields__23__annotation = __dataclass__spec.fields[23].annotation
        __dataclass__init__fields__23__default = __dataclass__spec.fields[23].default.must()
        __dataclass__init__fields__24__annotation = __dataclass__spec.fields[24].annotation
        __dataclass__init__fields__24__default = __dataclass__spec.fields[24].default.must()
        __dataclass__init__fields__25__annotation = __dataclass__spec.fields[25].annotation
        __dataclass__init__fields__25__default = __dataclass__spec.fields[25].default.must()
        __dataclass__init__fields__26__annotation = __dataclass__spec.fields[26].annotation
        __dataclass__init__fields__26__default = __dataclass__spec.fields[26].default.must()
        __dataclass__init__fields__27__annotation = __dataclass__spec.fields[27].annotation
        __dataclass__init__fields__27__default = __dataclass__spec.fields[27].default.must()
        __dataclass__init__fields__28__annotation = __dataclass__spec.fields[28].annotation
        __dataclass__init__fields__28__default = __dataclass__spec.fields[28].default.must()
        __dataclass__init__fields__29__annotation = __dataclass__spec.fields[29].annotation
        __dataclass__init__fields__29__default = __dataclass__spec.fields[29].default.must()
        __dataclass__init__fields__30__annotation = __dataclass__spec.fields[30].annotation
        __dataclass__init__fields__30__default = __dataclass__spec.fields[30].default.must()
        __dataclass__init__fields__31__annotation = __dataclass__spec.fields[31].annotation
        __dataclass__init__fields__31__default = __dataclass__spec.fields[31].default.must()
        __dataclass__init__fields__32__annotation = __dataclass__spec.fields[32].annotation
        __dataclass__init__fields__32__default = __dataclass__spec.fields[32].default.must()
        __dataclass__init__fields__33__annotation = __dataclass__spec.fields[33].annotation
        __dataclass__init__fields__33__default = __dataclass__spec.fields[33].default.must()
        __dataclass__init__fields__34__annotation = __dataclass__spec.fields[34].annotation
        __dataclass__init__fields__34__default = __dataclass__spec.fields[34].default.must()
        __dataclass__init__fields__35__annotation = __dataclass__spec.fields[35].annotation
        __dataclass__init__fields__35__default = __dataclass__spec.fields[35].default.must()
        __dataclass__init__fields__36__annotation = __dataclass__spec.fields[36].annotation
        __dataclass__init__fields__36__default = __dataclass__spec.fields[36].default.must()
        __dataclass__init__fields__37__annotation = __dataclass__spec.fields[37].annotation
        __dataclass__init__fields__37__default = __dataclass__spec.fields[37].default.must()
        __dataclass__init__fields__38__annotation = __dataclass__spec.fields[38].annotation
        __dataclass__init__fields__38__default = __dataclass__spec.fields[38].default.must()
        __dataclass__init__fields__39__annotation = __dataclass__spec.fields[39].annotation
        __dataclass__init__fields__39__default = __dataclass__spec.fields[39].default.must()
        __dataclass__init__fields__40__annotation = __dataclass__spec.fields[40].annotation
        __dataclass__init__fields__40__default = __dataclass__spec.fields[40].default.must()
        __dataclass__init__fields__41__annotation = __dataclass__spec.fields[41].annotation
        __dataclass__init__fields__41__default = __dataclass__spec.fields[41].default.must()
        __dataclass__init__fields__42__annotation = __dataclass__spec.fields[42].annotation
        __dataclass__init__fields__42__default_factory = __dataclass__spec.fields[42].default.must().fn
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                vocab_size=self.vocab_size,
                hidden_size=self.hidden_size,
                num_layers=self.num_layers,
                hybrid_layer_pattern=self.hybrid_layer_pattern,
                head_dim=self.head_dim,
                intermediate_size=self.intermediate_size,
                num_heads=self.num_heads,
                num_kv_heads=self.num_kv_heads,
                rms_eps=self.rms_eps,
                tied_embeddings=self.tied_embeddings,
                max_position_embeddings=self.max_position_embeddings,
                ffn_type=self.ffn_type,
                squared_relu_tanh_clamp_scale=self.squared_relu_tanh_clamp_scale,
                num_residuals=self.num_residuals,
                wide_embedding=self.wide_embedding,
                write_init_scale=self.write_init_scale,
                retention_max_forget=self.retention_max_forget,
                gdp_qk_heads=self.gdp_qk_heads,
                gdp_v_heads=self.gdp_v_heads,
                gdp_qk_head_dim=self.gdp_qk_head_dim,
                gdp_v_head_dim=self.gdp_v_head_dim,
                gdp_conv_kernel=self.gdp_conv_kernel,
                gdp_num_householder=self.gdp_num_householder,
                gdp_output_gate=self.gdp_output_gate,
                dsa_topk=self.dsa_topk,
                dsa_heads=self.dsa_heads,
                dsa_head_dim=self.dsa_head_dim,
                dsa_norm_eps=self.dsa_norm_eps,
                num_experts=self.num_experts,
                num_experts_per_tok=self.num_experts_per_tok,
                routed_scale=self.routed_scale,
                expert_hidden_dim=self.expert_hidden_dim,
                expert_latent_dim=self.expert_latent_dim,
                expert_latent_rms_norm=self.expert_latent_rms_norm,
                num_shared_experts=self.num_shared_experts,
                shortcut_moe_pos1=self.shortcut_moe_pos1,
                renorm_strategy=self.renorm_strategy,
                use_load_balancing_bias=self.use_load_balancing_bias,
                router_bias_space=self.router_bias_space,
                bos_id=self.bos_id,
                eos_id=self.eos_id,
                mtp=self.mtp,
                extra=self.extra,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.vocab_size == other.vocab_size and
                self.hidden_size == other.hidden_size and
                self.num_layers == other.num_layers and
                self.hybrid_layer_pattern == other.hybrid_layer_pattern and
                self.head_dim == other.head_dim and
                self.intermediate_size == other.intermediate_size and
                self.num_heads == other.num_heads and
                self.num_kv_heads == other.num_kv_heads and
                self.rms_eps == other.rms_eps and
                self.tied_embeddings == other.tied_embeddings and
                self.max_position_embeddings == other.max_position_embeddings and
                self.ffn_type == other.ffn_type and
                self.squared_relu_tanh_clamp_scale == other.squared_relu_tanh_clamp_scale and
                self.num_residuals == other.num_residuals and
                self.wide_embedding == other.wide_embedding and
                self.write_init_scale == other.write_init_scale and
                self.retention_max_forget == other.retention_max_forget and
                self.gdp_qk_heads == other.gdp_qk_heads and
                self.gdp_v_heads == other.gdp_v_heads and
                self.gdp_qk_head_dim == other.gdp_qk_head_dim and
                self.gdp_v_head_dim == other.gdp_v_head_dim and
                self.gdp_conv_kernel == other.gdp_conv_kernel and
                self.gdp_num_householder == other.gdp_num_householder and
                self.gdp_output_gate == other.gdp_output_gate and
                self.dsa_topk == other.dsa_topk and
                self.dsa_heads == other.dsa_heads and
                self.dsa_head_dim == other.dsa_head_dim and
                self.dsa_norm_eps == other.dsa_norm_eps and
                self.num_experts == other.num_experts and
                self.num_experts_per_tok == other.num_experts_per_tok and
                self.routed_scale == other.routed_scale and
                self.expert_hidden_dim == other.expert_hidden_dim and
                self.expert_latent_dim == other.expert_latent_dim and
                self.expert_latent_rms_norm == other.expert_latent_rms_norm and
                self.num_shared_experts == other.num_shared_experts and
                self.shortcut_moe_pos1 == other.shortcut_moe_pos1 and
                self.renorm_strategy == other.renorm_strategy and
                self.use_load_balancing_bias == other.use_load_balancing_bias and
                self.router_bias_space == other.router_bias_space and
                self.bos_id == other.bos_id and
                self.eos_id == other.eos_id and
                self.mtp == other.mtp and
                self.extra == other.extra
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            vocab_size: __dataclass__init__fields__00__annotation,
            hidden_size: __dataclass__init__fields__01__annotation,
            num_layers: __dataclass__init__fields__02__annotation = __dataclass__init__fields__02__default,
            hybrid_layer_pattern: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            head_dim: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            intermediate_size: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            num_heads: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            num_kv_heads: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            rms_eps: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            tied_embeddings: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            max_position_embeddings: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            ffn_type: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
            squared_relu_tanh_clamp_scale: __dataclass__init__fields__12__annotation = __dataclass__init__fields__12__default,
            num_residuals: __dataclass__init__fields__13__annotation = __dataclass__init__fields__13__default,
            wide_embedding: __dataclass__init__fields__14__annotation = __dataclass__init__fields__14__default,
            write_init_scale: __dataclass__init__fields__15__annotation = __dataclass__init__fields__15__default,
            retention_max_forget: __dataclass__init__fields__16__annotation = __dataclass__init__fields__16__default,
            gdp_qk_heads: __dataclass__init__fields__17__annotation = __dataclass__init__fields__17__default,
            gdp_v_heads: __dataclass__init__fields__18__annotation = __dataclass__init__fields__18__default,
            gdp_qk_head_dim: __dataclass__init__fields__19__annotation = __dataclass__init__fields__19__default,
            gdp_v_head_dim: __dataclass__init__fields__20__annotation = __dataclass__init__fields__20__default,
            gdp_conv_kernel: __dataclass__init__fields__21__annotation = __dataclass__init__fields__21__default,
            gdp_num_householder: __dataclass__init__fields__22__annotation = __dataclass__init__fields__22__default,
            gdp_output_gate: __dataclass__init__fields__23__annotation = __dataclass__init__fields__23__default,
            dsa_topk: __dataclass__init__fields__24__annotation = __dataclass__init__fields__24__default,
            dsa_heads: __dataclass__init__fields__25__annotation = __dataclass__init__fields__25__default,
            dsa_head_dim: __dataclass__init__fields__26__annotation = __dataclass__init__fields__26__default,
            dsa_norm_eps: __dataclass__init__fields__27__annotation = __dataclass__init__fields__27__default,
            num_experts: __dataclass__init__fields__28__annotation = __dataclass__init__fields__28__default,
            num_experts_per_tok: __dataclass__init__fields__29__annotation = __dataclass__init__fields__29__default,
            routed_scale: __dataclass__init__fields__30__annotation = __dataclass__init__fields__30__default,
            expert_hidden_dim: __dataclass__init__fields__31__annotation = __dataclass__init__fields__31__default,
            expert_latent_dim: __dataclass__init__fields__32__annotation = __dataclass__init__fields__32__default,
            expert_latent_rms_norm: __dataclass__init__fields__33__annotation = __dataclass__init__fields__33__default,
            num_shared_experts: __dataclass__init__fields__34__annotation = __dataclass__init__fields__34__default,
            shortcut_moe_pos1: __dataclass__init__fields__35__annotation = __dataclass__init__fields__35__default,
            renorm_strategy: __dataclass__init__fields__36__annotation = __dataclass__init__fields__36__default,
            use_load_balancing_bias: __dataclass__init__fields__37__annotation = __dataclass__init__fields__37__default,
            router_bias_space: __dataclass__init__fields__38__annotation = __dataclass__init__fields__38__default,
            bos_id: __dataclass__init__fields__39__annotation = __dataclass__init__fields__39__default,
            eos_id: __dataclass__init__fields__40__annotation = __dataclass__init__fields__40__default,
            mtp: __dataclass__init__fields__41__annotation = __dataclass__init__fields__41__default,
            extra: __dataclass__init__fields__42__annotation = __dataclass__HAS_DEFAULT_FACTORY,
        ) -> __dataclass__None:
            if extra is __dataclass__HAS_DEFAULT_FACTORY:
                extra = __dataclass__init__fields__42__default_factory()
            self.vocab_size = vocab_size
            self.hidden_size = hidden_size
            self.num_layers = num_layers
            self.hybrid_layer_pattern = hybrid_layer_pattern
            self.head_dim = head_dim
            self.intermediate_size = intermediate_size
            self.num_heads = num_heads
            self.num_kv_heads = num_kv_heads
            self.rms_eps = rms_eps
            self.tied_embeddings = tied_embeddings
            self.max_position_embeddings = max_position_embeddings
            self.ffn_type = ffn_type
            self.squared_relu_tanh_clamp_scale = squared_relu_tanh_clamp_scale
            self.num_residuals = num_residuals
            self.wide_embedding = wide_embedding
            self.write_init_scale = write_init_scale
            self.retention_max_forget = retention_max_forget
            self.gdp_qk_heads = gdp_qk_heads
            self.gdp_v_heads = gdp_v_heads
            self.gdp_qk_head_dim = gdp_qk_head_dim
            self.gdp_v_head_dim = gdp_v_head_dim
            self.gdp_conv_kernel = gdp_conv_kernel
            self.gdp_num_householder = gdp_num_householder
            self.gdp_output_gate = gdp_output_gate
            self.dsa_topk = dsa_topk
            self.dsa_heads = dsa_heads
            self.dsa_head_dim = dsa_head_dim
            self.dsa_norm_eps = dsa_norm_eps
            self.num_experts = num_experts
            self.num_experts_per_tok = num_experts_per_tok
            self.routed_scale = routed_scale
            self.expert_hidden_dim = expert_hidden_dim
            self.expert_latent_dim = expert_latent_dim
            self.expert_latent_rms_norm = expert_latent_rms_norm
            self.num_shared_experts = num_shared_experts
            self.shortcut_moe_pos1 = shortcut_moe_pos1
            self.renorm_strategy = renorm_strategy
            self.use_load_balancing_bias = use_load_balancing_bias
            self.router_bias_space = router_bias_space
            self.bos_id = bos_id
            self.eos_id = eos_id
            self.mtp = mtp
            self.extra = extra
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"vocab_size={self.vocab_size!r}")
            parts.append(f"hidden_size={self.hidden_size!r}")
            parts.append(f"num_layers={self.num_layers!r}")
            parts.append(f"hybrid_layer_pattern={self.hybrid_layer_pattern!r}")
            parts.append(f"head_dim={self.head_dim!r}")
            parts.append(f"intermediate_size={self.intermediate_size!r}")
            parts.append(f"num_heads={self.num_heads!r}")
            parts.append(f"num_kv_heads={self.num_kv_heads!r}")
            parts.append(f"rms_eps={self.rms_eps!r}")
            parts.append(f"tied_embeddings={self.tied_embeddings!r}")
            parts.append(f"max_position_embeddings={self.max_position_embeddings!r}")
            parts.append(f"ffn_type={self.ffn_type!r}")
            parts.append(f"squared_relu_tanh_clamp_scale={self.squared_relu_tanh_clamp_scale!r}")
            parts.append(f"num_residuals={self.num_residuals!r}")
            parts.append(f"wide_embedding={self.wide_embedding!r}")
            parts.append(f"write_init_scale={self.write_init_scale!r}")
            parts.append(f"retention_max_forget={self.retention_max_forget!r}")
            parts.append(f"gdp_qk_heads={self.gdp_qk_heads!r}")
            parts.append(f"gdp_v_heads={self.gdp_v_heads!r}")
            parts.append(f"gdp_qk_head_dim={self.gdp_qk_head_dim!r}")
            parts.append(f"gdp_v_head_dim={self.gdp_v_head_dim!r}")
            parts.append(f"gdp_conv_kernel={self.gdp_conv_kernel!r}")
            parts.append(f"gdp_num_householder={self.gdp_num_householder!r}")
            parts.append(f"gdp_output_gate={self.gdp_output_gate!r}")
            parts.append(f"dsa_topk={self.dsa_topk!r}")
            parts.append(f"dsa_heads={self.dsa_heads!r}")
            parts.append(f"dsa_head_dim={self.dsa_head_dim!r}")
            parts.append(f"dsa_norm_eps={self.dsa_norm_eps!r}")
            parts.append(f"num_experts={self.num_experts!r}")
            parts.append(f"num_experts_per_tok={self.num_experts_per_tok!r}")
            parts.append(f"routed_scale={self.routed_scale!r}")
            parts.append(f"expert_hidden_dim={self.expert_hidden_dim!r}")
            parts.append(f"expert_latent_dim={self.expert_latent_dim!r}")
            parts.append(f"expert_latent_rms_norm={self.expert_latent_rms_norm!r}")
            parts.append(f"num_shared_experts={self.num_shared_experts!r}")
            parts.append(f"shortcut_moe_pos1={self.shortcut_moe_pos1!r}")
            parts.append(f"renorm_strategy={self.renorm_strategy!r}")
            parts.append(f"use_load_balancing_bias={self.use_load_balancing_bias!r}")
            parts.append(f"router_bias_space={self.router_bias_space!r}")
            parts.append(f"bos_id={self.bos_id!r}")
            parts.append(f"eos_id={self.eos_id!r}")
            parts.append(f"mtp={self.mtp!r}")
            parts.append(f"extra={self.extra!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='1d943898160d2e2ae9f8a41611010815f15dab3d',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('num_layers', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('depth', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('is_moe', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('shortcut_moe', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False), (('dsa_topk', True, True, None, True, False, False, None), 'instance'"
            ", 'value', None, False, False, False), (('dsa_heads', True, True, None, True, False, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('dsa_head_dim', True, True, None, True, False, False, None), '"
            "instance', 'value', None, False, False, False), (('dsa_norm_eps', True, True, None, True, False, False, No"
            "ne), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), ("
            "False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.mistral.core.config', 'Mistral5MtpConfig'),
    ),
)
def _process_dataclass__1d943898160d2e2ae9f8a41611010815f15dab3d():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__7__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__7__default = __dataclass__spec.fields[7].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                num_layers=self.num_layers,
                depth=self.depth,
                is_moe=self.is_moe,
                shortcut_moe=self.shortcut_moe,
                dsa_topk=self.dsa_topk,
                dsa_heads=self.dsa_heads,
                dsa_head_dim=self.dsa_head_dim,
                dsa_norm_eps=self.dsa_norm_eps,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.num_layers == other.num_layers and
                self.depth == other.depth and
                self.is_moe == other.is_moe and
                self.shortcut_moe == other.shortcut_moe and
                self.dsa_topk == other.dsa_topk and
                self.dsa_heads == other.dsa_heads and
                self.dsa_head_dim == other.dsa_head_dim and
                self.dsa_norm_eps == other.dsa_norm_eps
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            num_layers: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            depth: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            is_moe: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            shortcut_moe: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            dsa_topk: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            dsa_heads: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            dsa_head_dim: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
            dsa_norm_eps: __dataclass__init__fields__7__annotation = __dataclass__init__fields__7__default,
        ) -> __dataclass__None:
            self.num_layers = num_layers
            self.depth = depth
            self.is_moe = is_moe
            self.shortcut_moe = shortcut_moe
            self.dsa_topk = dsa_topk
            self.dsa_heads = dsa_heads
            self.dsa_head_dim = dsa_head_dim
            self.dsa_norm_eps = dsa_norm_eps

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"num_layers={self.num_layers!r}")
            parts.append(f"depth={self.depth!r}")
            parts.append(f"is_moe={self.is_moe!r}")
            parts.append(f"shortcut_moe={self.shortcut_moe!r}")
            parts.append(f"dsa_topk={self.dsa_topk!r}")
            parts.append(f"dsa_heads={self.dsa_heads!r}")
            parts.append(f"dsa_head_dim={self.dsa_head_dim!r}")
            parts.append(f"dsa_norm_eps={self.dsa_norm_eps!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='91870a640cd795b6b96b6bc24b50b03da6d78764',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('start', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('message', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('eom', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('eot', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('ends', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.muse.constrain.atem', 'MuseFrameTokens'),
    ),
)
def _process_dataclass__91870a640cd795b6b96b6bc24b50b03da6d78764():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                start=self.start,
                message=self.message,
                eom=self.eom,
                eot=self.eot,
                ends=self.ends,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.start == other.start and
                self.message == other.message and
                self.eom == other.eom and
                self.eot == other.eot and
                self.ends == other.ends
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'start',
            'message',
            'eom',
            'eot',
            'ends',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.start,
                self.message,
                self.eom,
                self.eot,
                self.ends,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            start: __dataclass__init__fields__0__annotation,
            message: __dataclass__init__fields__1__annotation,
            eom: __dataclass__init__fields__2__annotation,
            eot: __dataclass__init__fields__3__annotation,
            ends: __dataclass__init__fields__4__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'start', start)
            __dataclass__object_setattr(self, 'message', message)
            __dataclass__object_setattr(self, 'eom', eom)
            __dataclass__object_setattr(self, 'eot', eot)
            __dataclass__object_setattr(self, 'ends', ends)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"start={self.start!r}")
            parts.append(f"message={self.message!r}")
            parts.append(f"eom={self.eom!r}")
            parts.append(f"eot={self.eot!r}")
            parts.append(f"ends={self.ends!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='8943b88867cad13c46eea2312d2970b5250333b5',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('vocab_size', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('hidden_size', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('intermediate_size', True, True, None, True, False, False, None"
            "), 'instance', 'value', None, False, False, False), (('num_hidden_layers', True, True, None, True, False, "
            "False, None), 'instance', 'value', None, False, False, False), (('num_attention_heads', True, True, None, "
            "True, False, False, None), 'instance', 'value', None, False, False, False), (('num_key_value_heads', True,"
            " True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('head_dim', Tru"
            "e, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('layer_types'"
            ", True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('layer_r"
            "ope_theta', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), "
            "(('sliding_window', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, "
            "False), (('rope_theta', True, True, None, True, False, False, None), 'instance', 'value', None, False, Fal"
            "se, False), (('rms_norm_eps', True, True, None, True, False, False, None), 'instance', 'value', None, Fals"
            "e, False, False), (('post_norm_eps', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('qk_scale_factor', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('output_multiplier', True, True, None, True, False, False, None), 'ins"
            "tance', 'value', None, False, False, False), (('final_logit_softcapping', True, True, None, True, False, F"
            "alse, None), 'instance', 'value', None, False, False, False), (('max_position_embeddings', True, True, Non"
            "e, True, False, False, None), 'instance', 'value', None, False, False, False), (('bos_id', True, True, Non"
            "e, True, False, False, None), 'instance', 'value', None, False, False, False), (('eos_ids', True, True, No"
            "ne, True, False, False, None), 'instance', 'value', None, False, False, False), (('pad_id', True, True, No"
            "ne, True, False, False, None), 'instance', 'value', None, False, False, False), (('tie_word_embeddings', T"
            "rue, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('draft', Tr"
            "ue, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('extra', Tru"
            "e, True, None, True, False, False, None), 'instance', 'factory', None, False, False, False)), False, 0, ()"
            "), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.muse.core.config', 'MuseConfig'),
    ),
)
def _process_dataclass__8943b88867cad13c46eea2312d2970b5250333b5():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__02__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__03__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__04__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__05__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__06__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default = __dataclass__spec.fields[8].default.must()
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default = __dataclass__spec.fields[9].default.must()
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__10__default = __dataclass__spec.fields[10].default.must()
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__11__default = __dataclass__spec.fields[11].default.must()
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__12__default = __dataclass__spec.fields[12].default.must()
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__13__default = __dataclass__spec.fields[13].default.must()
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__14__default = __dataclass__spec.fields[14].default.must()
        __dataclass__init__fields__15__annotation = __dataclass__spec.fields[15].annotation
        __dataclass__init__fields__15__default = __dataclass__spec.fields[15].default.must()
        __dataclass__init__fields__16__annotation = __dataclass__spec.fields[16].annotation
        __dataclass__init__fields__16__default = __dataclass__spec.fields[16].default.must()
        __dataclass__init__fields__17__annotation = __dataclass__spec.fields[17].annotation
        __dataclass__init__fields__17__default = __dataclass__spec.fields[17].default.must()
        __dataclass__init__fields__18__annotation = __dataclass__spec.fields[18].annotation
        __dataclass__init__fields__18__default = __dataclass__spec.fields[18].default.must()
        __dataclass__init__fields__19__annotation = __dataclass__spec.fields[19].annotation
        __dataclass__init__fields__19__default = __dataclass__spec.fields[19].default.must()
        __dataclass__init__fields__20__annotation = __dataclass__spec.fields[20].annotation
        __dataclass__init__fields__20__default = __dataclass__spec.fields[20].default.must()
        __dataclass__init__fields__21__annotation = __dataclass__spec.fields[21].annotation
        __dataclass__init__fields__21__default = __dataclass__spec.fields[21].default.must()
        __dataclass__init__fields__22__annotation = __dataclass__spec.fields[22].annotation
        __dataclass__init__fields__22__default_factory = __dataclass__spec.fields[22].default.must().fn
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                vocab_size=self.vocab_size,
                hidden_size=self.hidden_size,
                intermediate_size=self.intermediate_size,
                num_hidden_layers=self.num_hidden_layers,
                num_attention_heads=self.num_attention_heads,
                num_key_value_heads=self.num_key_value_heads,
                head_dim=self.head_dim,
                layer_types=self.layer_types,
                layer_rope_theta=self.layer_rope_theta,
                sliding_window=self.sliding_window,
                rope_theta=self.rope_theta,
                rms_norm_eps=self.rms_norm_eps,
                post_norm_eps=self.post_norm_eps,
                qk_scale_factor=self.qk_scale_factor,
                output_multiplier=self.output_multiplier,
                final_logit_softcapping=self.final_logit_softcapping,
                max_position_embeddings=self.max_position_embeddings,
                bos_id=self.bos_id,
                eos_ids=self.eos_ids,
                pad_id=self.pad_id,
                tie_word_embeddings=self.tie_word_embeddings,
                draft=self.draft,
                extra=self.extra,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.vocab_size == other.vocab_size and
                self.hidden_size == other.hidden_size and
                self.intermediate_size == other.intermediate_size and
                self.num_hidden_layers == other.num_hidden_layers and
                self.num_attention_heads == other.num_attention_heads and
                self.num_key_value_heads == other.num_key_value_heads and
                self.head_dim == other.head_dim and
                self.layer_types == other.layer_types and
                self.layer_rope_theta == other.layer_rope_theta and
                self.sliding_window == other.sliding_window and
                self.rope_theta == other.rope_theta and
                self.rms_norm_eps == other.rms_norm_eps and
                self.post_norm_eps == other.post_norm_eps and
                self.qk_scale_factor == other.qk_scale_factor and
                self.output_multiplier == other.output_multiplier and
                self.final_logit_softcapping == other.final_logit_softcapping and
                self.max_position_embeddings == other.max_position_embeddings and
                self.bos_id == other.bos_id and
                self.eos_ids == other.eos_ids and
                self.pad_id == other.pad_id and
                self.tie_word_embeddings == other.tie_word_embeddings and
                self.draft == other.draft and
                self.extra == other.extra
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            vocab_size: __dataclass__init__fields__00__annotation,
            hidden_size: __dataclass__init__fields__01__annotation,
            intermediate_size: __dataclass__init__fields__02__annotation = __dataclass__init__fields__02__default,
            num_hidden_layers: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            num_attention_heads: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            num_key_value_heads: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            head_dim: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            layer_types: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            layer_rope_theta: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            sliding_window: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            rope_theta: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            rms_norm_eps: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
            post_norm_eps: __dataclass__init__fields__12__annotation = __dataclass__init__fields__12__default,
            qk_scale_factor: __dataclass__init__fields__13__annotation = __dataclass__init__fields__13__default,
            output_multiplier: __dataclass__init__fields__14__annotation = __dataclass__init__fields__14__default,
            final_logit_softcapping: __dataclass__init__fields__15__annotation = __dataclass__init__fields__15__default,
            max_position_embeddings: __dataclass__init__fields__16__annotation = __dataclass__init__fields__16__default,
            bos_id: __dataclass__init__fields__17__annotation = __dataclass__init__fields__17__default,
            eos_ids: __dataclass__init__fields__18__annotation = __dataclass__init__fields__18__default,
            pad_id: __dataclass__init__fields__19__annotation = __dataclass__init__fields__19__default,
            tie_word_embeddings: __dataclass__init__fields__20__annotation = __dataclass__init__fields__20__default,
            draft: __dataclass__init__fields__21__annotation = __dataclass__init__fields__21__default,
            extra: __dataclass__init__fields__22__annotation = __dataclass__HAS_DEFAULT_FACTORY,
        ) -> __dataclass__None:
            if extra is __dataclass__HAS_DEFAULT_FACTORY:
                extra = __dataclass__init__fields__22__default_factory()
            self.vocab_size = vocab_size
            self.hidden_size = hidden_size
            self.intermediate_size = intermediate_size
            self.num_hidden_layers = num_hidden_layers
            self.num_attention_heads = num_attention_heads
            self.num_key_value_heads = num_key_value_heads
            self.head_dim = head_dim
            self.layer_types = layer_types
            self.layer_rope_theta = layer_rope_theta
            self.sliding_window = sliding_window
            self.rope_theta = rope_theta
            self.rms_norm_eps = rms_norm_eps
            self.post_norm_eps = post_norm_eps
            self.qk_scale_factor = qk_scale_factor
            self.output_multiplier = output_multiplier
            self.final_logit_softcapping = final_logit_softcapping
            self.max_position_embeddings = max_position_embeddings
            self.bos_id = bos_id
            self.eos_ids = eos_ids
            self.pad_id = pad_id
            self.tie_word_embeddings = tie_word_embeddings
            self.draft = draft
            self.extra = extra

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"vocab_size={self.vocab_size!r}")
            parts.append(f"hidden_size={self.hidden_size!r}")
            parts.append(f"intermediate_size={self.intermediate_size!r}")
            parts.append(f"num_hidden_layers={self.num_hidden_layers!r}")
            parts.append(f"num_attention_heads={self.num_attention_heads!r}")
            parts.append(f"num_key_value_heads={self.num_key_value_heads!r}")
            parts.append(f"head_dim={self.head_dim!r}")
            parts.append(f"layer_types={self.layer_types!r}")
            parts.append(f"layer_rope_theta={self.layer_rope_theta!r}")
            parts.append(f"sliding_window={self.sliding_window!r}")
            parts.append(f"rope_theta={self.rope_theta!r}")
            parts.append(f"rms_norm_eps={self.rms_norm_eps!r}")
            parts.append(f"post_norm_eps={self.post_norm_eps!r}")
            parts.append(f"qk_scale_factor={self.qk_scale_factor!r}")
            parts.append(f"output_multiplier={self.output_multiplier!r}")
            parts.append(f"final_logit_softcapping={self.final_logit_softcapping!r}")
            parts.append(f"max_position_embeddings={self.max_position_embeddings!r}")
            parts.append(f"bos_id={self.bos_id!r}")
            parts.append(f"eos_ids={self.eos_ids!r}")
            parts.append(f"pad_id={self.pad_id!r}")
            parts.append(f"tie_word_embeddings={self.tie_word_embeddings!r}")
            parts.append(f"draft={self.draft!r}")
            parts.append(f"extra={self.extra!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='86043281ca224260645c0328594c6c7f145f419c',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('vocab_size', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('hidden_size', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('num_layers', True, True, None, True, False, False, None), 'ins"
            "tance', 'missing', None, False, False, False), (('intermediate_size', True, True, None, True, False, False"
            ", None), 'instance', 'missing', None, False, False, False), (('rms_eps', True, True, None, True, False, Fa"
            "lse, None), 'instance', 'missing', None, False, False, False), (('num_heads', True, True, None, True, Fals"
            "e, False, None), 'instance', 'missing', None, False, False, False), (('num_kv_heads', True, True, None, Tr"
            "ue, False, False, None), 'instance', 'missing', None, False, False, False), (('head_dim', True, True, None"
            ", True, False, False, None), 'instance', 'missing', None, False, False, False), (('rope_theta', True, True"
            ", None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('rope_dim', True, "
            "True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('num_k_heads',"
            " True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('num_v_"
            "heads', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (("
            "'head_k_dim', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, Fals"
            "e), (('head_v_dim', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False"
            ", False), (('conv_kernel', True, True, None, True, False, False, None), 'instance', 'missing', None, False"
            ", False, False), (('layer_types', True, True, None, True, False, False, None), 'instance', 'missing', None"
            ", False, False, False), (('context_length', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('rope_scaling', True, True, None, True, False, False, None), 'instance',"
            " 'value', None, False, False, False), (('tied_embeddings', True, True, None, True, False, False, None), 'i"
            "nstance', 'value', None, False, False, False), (('num_mtp_layers', True, True, None, True, False, False, N"
            "one), 'instance', 'value', None, False, False, False), (('output_gate', True, True, None, True, False, Fal"
            "se, None), 'instance', 'value', None, False, False, False), (('extra', True, True, None, True, False, Fals"
            "e, None), 'instance', 'factory', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (Fal"
            "se,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.qwen.core.config', 'Qwen35Config'),
    ),
)
def _process_dataclass__86043281ca224260645c0328594c6c7f145f419c():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__15__annotation = __dataclass__spec.fields[15].annotation
        __dataclass__init__fields__16__annotation = __dataclass__spec.fields[16].annotation
        __dataclass__init__fields__16__default = __dataclass__spec.fields[16].default.must()
        __dataclass__init__fields__17__annotation = __dataclass__spec.fields[17].annotation
        __dataclass__init__fields__17__default = __dataclass__spec.fields[17].default.must()
        __dataclass__init__fields__18__annotation = __dataclass__spec.fields[18].annotation
        __dataclass__init__fields__18__default = __dataclass__spec.fields[18].default.must()
        __dataclass__init__fields__19__annotation = __dataclass__spec.fields[19].annotation
        __dataclass__init__fields__19__default = __dataclass__spec.fields[19].default.must()
        __dataclass__init__fields__20__annotation = __dataclass__spec.fields[20].annotation
        __dataclass__init__fields__20__default = __dataclass__spec.fields[20].default.must()
        __dataclass__init__fields__21__annotation = __dataclass__spec.fields[21].annotation
        __dataclass__init__fields__21__default_factory = __dataclass__spec.fields[21].default.must().fn
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                vocab_size=self.vocab_size,
                hidden_size=self.hidden_size,
                num_layers=self.num_layers,
                intermediate_size=self.intermediate_size,
                rms_eps=self.rms_eps,
                num_heads=self.num_heads,
                num_kv_heads=self.num_kv_heads,
                head_dim=self.head_dim,
                rope_theta=self.rope_theta,
                rope_dim=self.rope_dim,
                num_k_heads=self.num_k_heads,
                num_v_heads=self.num_v_heads,
                head_k_dim=self.head_k_dim,
                head_v_dim=self.head_v_dim,
                conv_kernel=self.conv_kernel,
                layer_types=self.layer_types,
                context_length=self.context_length,
                rope_scaling=self.rope_scaling,
                tied_embeddings=self.tied_embeddings,
                num_mtp_layers=self.num_mtp_layers,
                output_gate=self.output_gate,
                extra=self.extra,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.vocab_size == other.vocab_size and
                self.hidden_size == other.hidden_size and
                self.num_layers == other.num_layers and
                self.intermediate_size == other.intermediate_size and
                self.rms_eps == other.rms_eps and
                self.num_heads == other.num_heads and
                self.num_kv_heads == other.num_kv_heads and
                self.head_dim == other.head_dim and
                self.rope_theta == other.rope_theta and
                self.rope_dim == other.rope_dim and
                self.num_k_heads == other.num_k_heads and
                self.num_v_heads == other.num_v_heads and
                self.head_k_dim == other.head_k_dim and
                self.head_v_dim == other.head_v_dim and
                self.conv_kernel == other.conv_kernel and
                self.layer_types == other.layer_types and
                self.context_length == other.context_length and
                self.rope_scaling == other.rope_scaling and
                self.tied_embeddings == other.tied_embeddings and
                self.num_mtp_layers == other.num_mtp_layers and
                self.output_gate == other.output_gate and
                self.extra == other.extra
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            vocab_size: __dataclass__init__fields__00__annotation,
            hidden_size: __dataclass__init__fields__01__annotation,
            num_layers: __dataclass__init__fields__02__annotation,
            intermediate_size: __dataclass__init__fields__03__annotation,
            rms_eps: __dataclass__init__fields__04__annotation,
            num_heads: __dataclass__init__fields__05__annotation,
            num_kv_heads: __dataclass__init__fields__06__annotation,
            head_dim: __dataclass__init__fields__07__annotation,
            rope_theta: __dataclass__init__fields__08__annotation,
            rope_dim: __dataclass__init__fields__09__annotation,
            num_k_heads: __dataclass__init__fields__10__annotation,
            num_v_heads: __dataclass__init__fields__11__annotation,
            head_k_dim: __dataclass__init__fields__12__annotation,
            head_v_dim: __dataclass__init__fields__13__annotation,
            conv_kernel: __dataclass__init__fields__14__annotation,
            layer_types: __dataclass__init__fields__15__annotation,
            context_length: __dataclass__init__fields__16__annotation = __dataclass__init__fields__16__default,
            rope_scaling: __dataclass__init__fields__17__annotation = __dataclass__init__fields__17__default,
            tied_embeddings: __dataclass__init__fields__18__annotation = __dataclass__init__fields__18__default,
            num_mtp_layers: __dataclass__init__fields__19__annotation = __dataclass__init__fields__19__default,
            output_gate: __dataclass__init__fields__20__annotation = __dataclass__init__fields__20__default,
            extra: __dataclass__init__fields__21__annotation = __dataclass__HAS_DEFAULT_FACTORY,
        ) -> __dataclass__None:
            if extra is __dataclass__HAS_DEFAULT_FACTORY:
                extra = __dataclass__init__fields__21__default_factory()
            self.vocab_size = vocab_size
            self.hidden_size = hidden_size
            self.num_layers = num_layers
            self.intermediate_size = intermediate_size
            self.rms_eps = rms_eps
            self.num_heads = num_heads
            self.num_kv_heads = num_kv_heads
            self.head_dim = head_dim
            self.rope_theta = rope_theta
            self.rope_dim = rope_dim
            self.num_k_heads = num_k_heads
            self.num_v_heads = num_v_heads
            self.head_k_dim = head_k_dim
            self.head_v_dim = head_v_dim
            self.conv_kernel = conv_kernel
            self.layer_types = layer_types
            self.context_length = context_length
            self.rope_scaling = rope_scaling
            self.tied_embeddings = tied_embeddings
            self.num_mtp_layers = num_mtp_layers
            self.output_gate = output_gate
            self.extra = extra

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"vocab_size={self.vocab_size!r}")
            parts.append(f"hidden_size={self.hidden_size!r}")
            parts.append(f"num_layers={self.num_layers!r}")
            parts.append(f"intermediate_size={self.intermediate_size!r}")
            parts.append(f"rms_eps={self.rms_eps!r}")
            parts.append(f"num_heads={self.num_heads!r}")
            parts.append(f"num_kv_heads={self.num_kv_heads!r}")
            parts.append(f"head_dim={self.head_dim!r}")
            parts.append(f"rope_theta={self.rope_theta!r}")
            parts.append(f"rope_dim={self.rope_dim!r}")
            parts.append(f"num_k_heads={self.num_k_heads!r}")
            parts.append(f"num_v_heads={self.num_v_heads!r}")
            parts.append(f"head_k_dim={self.head_k_dim!r}")
            parts.append(f"head_v_dim={self.head_v_dim!r}")
            parts.append(f"conv_kernel={self.conv_kernel!r}")
            parts.append(f"layer_types={self.layer_types!r}")
            parts.append(f"context_length={self.context_length!r}")
            parts.append(f"rope_scaling={self.rope_scaling!r}")
            parts.append(f"tied_embeddings={self.tied_embeddings!r}")
            parts.append(f"num_mtp_layers={self.num_mtp_layers!r}")
            parts.append(f"output_gate={self.output_gate!r}")
            parts.append(f"extra={self.extra!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='87c30f75c0d441d2885d6da898705088d128dc97',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('vocab_size', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('hidden_size', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('num_layers', True, True, None, True, False, False, None), 'ins"
            "tance', 'missing', None, False, False, False), (('intermediate_size', True, True, None, True, False, False"
            ", None), 'instance', 'missing', None, False, False, False), (('rms_eps', True, True, None, True, False, Fa"
            "lse, None), 'instance', 'missing', None, False, False, False), (('num_heads', True, True, None, True, Fals"
            "e, False, None), 'instance', 'missing', None, False, False, False), (('num_kv_heads', True, True, None, Tr"
            "ue, False, False, None), 'instance', 'missing', None, False, False, False), (('head_dim', True, True, None"
            ", True, False, False, None), 'instance', 'missing', None, False, False, False), (('rope_theta', True, True"
            ", None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('rope_dim', True, "
            "True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('num_k_heads',"
            " True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('num_v_"
            "heads', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (("
            "'head_k_dim', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, Fals"
            "e), (('head_v_dim', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False"
            ", False), (('conv_kernel', True, True, None, True, False, False, None), 'instance', 'missing', None, False"
            ", False, False), (('layer_types', True, True, None, True, False, False, None), 'instance', 'missing', None"
            ", False, False, False), (('context_length', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('rope_scaling', True, True, None, True, False, False, None), 'instance',"
            " 'value', None, False, False, False), (('tied_embeddings', True, True, None, True, False, False, None), 'i"
            "nstance', 'value', None, False, False, False), (('num_mtp_layers', True, True, None, True, False, False, N"
            "one), 'instance', 'value', None, False, False, False), (('output_gate', True, True, None, True, False, Fal"
            "se, None), 'instance', 'value', None, False, False, False), (('extra', True, True, None, True, False, Fals"
            "e, None), 'instance', 'factory', None, False, False, False), (('num_experts', True, True, None, True, Fals"
            "e, False, None), 'instance', 'value', None, False, False, False), (('num_experts_per_tok', True, True, Non"
            "e, True, False, False, None), 'instance', 'value', None, False, False, False), (('moe_intermediate_size', "
            "True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('shared_ex"
            "pert_intermediate_size', True, True, None, True, False, False, None), 'instance', 'value', None, False, Fa"
            "lse, False), (('norm_topk_prob', True, True, None, True, False, False, None), 'instance', 'value', None, F"
            "alse, False, False), (('hc_count', True, True, None, True, False, False, None), 'instance', 'value', None,"
            " False, False, False), (('hc_lowrank', True, True, None, True, False, False, None), 'instance', 'value', N"
            "one, False, False, False), (('indexer_heads', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('indexer_head_dim', True, True, None, True, False, False, None), 'inst"
            "ance', 'value', None, False, False, False), (('indexer_budget', True, True, None, True, False, False, None"
            "), 'instance', 'value', None, False, False, False), (('indexer_compress_ratio', True, True, None, True, Fa"
            "lse, False, None), 'instance', 'value', None, False, False, False), (('ple_layers', True, True, None, True"
            ", False, False, None), 'instance', 'factory', None, False, False, False), (('ple_embed_dim', True, True, N"
            "one, True, False, False, None), 'instance', 'value', None, False, False, False), (('ple_conv_kernel', True"
            ", True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('ngram_size', "
            "True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('heads_per"
            "_ngram', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('"
            "ngram_vocab_size_base', True, True, None, True, False, False, None), 'instance', 'value', None, False, Fal"
            "se, False), (('ngram_vocab_divisor', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('ngram_seed', True, True, None, True, False, False, None), 'instance', 'value',"
            " None, False, False, False), (('eos_id', True, True, None, True, False, False, None), 'instance', 'value',"
            " None, False, False, False), (('mtp_rope_theta', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ())"
            ", ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.qwen.core.config', 'Qwen4ExpConfig'),
    ),
)
def _process_dataclass__87c30f75c0d441d2885d6da898705088d128dc97():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__15__annotation = __dataclass__spec.fields[15].annotation
        __dataclass__init__fields__16__annotation = __dataclass__spec.fields[16].annotation
        __dataclass__init__fields__16__default = __dataclass__spec.fields[16].default.must()
        __dataclass__init__fields__17__annotation = __dataclass__spec.fields[17].annotation
        __dataclass__init__fields__17__default = __dataclass__spec.fields[17].default.must()
        __dataclass__init__fields__18__annotation = __dataclass__spec.fields[18].annotation
        __dataclass__init__fields__18__default = __dataclass__spec.fields[18].default.must()
        __dataclass__init__fields__19__annotation = __dataclass__spec.fields[19].annotation
        __dataclass__init__fields__19__default = __dataclass__spec.fields[19].default.must()
        __dataclass__init__fields__20__annotation = __dataclass__spec.fields[20].annotation
        __dataclass__init__fields__20__default = __dataclass__spec.fields[20].default.must()
        __dataclass__init__fields__21__annotation = __dataclass__spec.fields[21].annotation
        __dataclass__init__fields__21__default_factory = __dataclass__spec.fields[21].default.must().fn
        __dataclass__init__fields__22__annotation = __dataclass__spec.fields[22].annotation
        __dataclass__init__fields__22__default = __dataclass__spec.fields[22].default.must()
        __dataclass__init__fields__23__annotation = __dataclass__spec.fields[23].annotation
        __dataclass__init__fields__23__default = __dataclass__spec.fields[23].default.must()
        __dataclass__init__fields__24__annotation = __dataclass__spec.fields[24].annotation
        __dataclass__init__fields__24__default = __dataclass__spec.fields[24].default.must()
        __dataclass__init__fields__25__annotation = __dataclass__spec.fields[25].annotation
        __dataclass__init__fields__25__default = __dataclass__spec.fields[25].default.must()
        __dataclass__init__fields__26__annotation = __dataclass__spec.fields[26].annotation
        __dataclass__init__fields__26__default = __dataclass__spec.fields[26].default.must()
        __dataclass__init__fields__27__annotation = __dataclass__spec.fields[27].annotation
        __dataclass__init__fields__27__default = __dataclass__spec.fields[27].default.must()
        __dataclass__init__fields__28__annotation = __dataclass__spec.fields[28].annotation
        __dataclass__init__fields__28__default = __dataclass__spec.fields[28].default.must()
        __dataclass__init__fields__29__annotation = __dataclass__spec.fields[29].annotation
        __dataclass__init__fields__29__default = __dataclass__spec.fields[29].default.must()
        __dataclass__init__fields__30__annotation = __dataclass__spec.fields[30].annotation
        __dataclass__init__fields__30__default = __dataclass__spec.fields[30].default.must()
        __dataclass__init__fields__31__annotation = __dataclass__spec.fields[31].annotation
        __dataclass__init__fields__31__default = __dataclass__spec.fields[31].default.must()
        __dataclass__init__fields__32__annotation = __dataclass__spec.fields[32].annotation
        __dataclass__init__fields__32__default = __dataclass__spec.fields[32].default.must()
        __dataclass__init__fields__33__annotation = __dataclass__spec.fields[33].annotation
        __dataclass__init__fields__33__default_factory = __dataclass__spec.fields[33].default.must().fn
        __dataclass__init__fields__34__annotation = __dataclass__spec.fields[34].annotation
        __dataclass__init__fields__34__default = __dataclass__spec.fields[34].default.must()
        __dataclass__init__fields__35__annotation = __dataclass__spec.fields[35].annotation
        __dataclass__init__fields__35__default = __dataclass__spec.fields[35].default.must()
        __dataclass__init__fields__36__annotation = __dataclass__spec.fields[36].annotation
        __dataclass__init__fields__36__default = __dataclass__spec.fields[36].default.must()
        __dataclass__init__fields__37__annotation = __dataclass__spec.fields[37].annotation
        __dataclass__init__fields__37__default = __dataclass__spec.fields[37].default.must()
        __dataclass__init__fields__38__annotation = __dataclass__spec.fields[38].annotation
        __dataclass__init__fields__38__default = __dataclass__spec.fields[38].default.must()
        __dataclass__init__fields__39__annotation = __dataclass__spec.fields[39].annotation
        __dataclass__init__fields__39__default = __dataclass__spec.fields[39].default.must()
        __dataclass__init__fields__40__annotation = __dataclass__spec.fields[40].annotation
        __dataclass__init__fields__40__default = __dataclass__spec.fields[40].default.must()
        __dataclass__init__fields__41__annotation = __dataclass__spec.fields[41].annotation
        __dataclass__init__fields__41__default = __dataclass__spec.fields[41].default.must()
        __dataclass__init__fields__42__annotation = __dataclass__spec.fields[42].annotation
        __dataclass__init__fields__42__default = __dataclass__spec.fields[42].default.must()
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                vocab_size=self.vocab_size,
                hidden_size=self.hidden_size,
                num_layers=self.num_layers,
                intermediate_size=self.intermediate_size,
                rms_eps=self.rms_eps,
                num_heads=self.num_heads,
                num_kv_heads=self.num_kv_heads,
                head_dim=self.head_dim,
                rope_theta=self.rope_theta,
                rope_dim=self.rope_dim,
                num_k_heads=self.num_k_heads,
                num_v_heads=self.num_v_heads,
                head_k_dim=self.head_k_dim,
                head_v_dim=self.head_v_dim,
                conv_kernel=self.conv_kernel,
                layer_types=self.layer_types,
                context_length=self.context_length,
                rope_scaling=self.rope_scaling,
                tied_embeddings=self.tied_embeddings,
                num_mtp_layers=self.num_mtp_layers,
                output_gate=self.output_gate,
                extra=self.extra,
                num_experts=self.num_experts,
                num_experts_per_tok=self.num_experts_per_tok,
                moe_intermediate_size=self.moe_intermediate_size,
                shared_expert_intermediate_size=self.shared_expert_intermediate_size,
                norm_topk_prob=self.norm_topk_prob,
                hc_count=self.hc_count,
                hc_lowrank=self.hc_lowrank,
                indexer_heads=self.indexer_heads,
                indexer_head_dim=self.indexer_head_dim,
                indexer_budget=self.indexer_budget,
                indexer_compress_ratio=self.indexer_compress_ratio,
                ple_layers=self.ple_layers,
                ple_embed_dim=self.ple_embed_dim,
                ple_conv_kernel=self.ple_conv_kernel,
                ngram_size=self.ngram_size,
                heads_per_ngram=self.heads_per_ngram,
                ngram_vocab_size_base=self.ngram_vocab_size_base,
                ngram_vocab_divisor=self.ngram_vocab_divisor,
                ngram_seed=self.ngram_seed,
                eos_id=self.eos_id,
                mtp_rope_theta=self.mtp_rope_theta,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.vocab_size == other.vocab_size and
                self.hidden_size == other.hidden_size and
                self.num_layers == other.num_layers and
                self.intermediate_size == other.intermediate_size and
                self.rms_eps == other.rms_eps and
                self.num_heads == other.num_heads and
                self.num_kv_heads == other.num_kv_heads and
                self.head_dim == other.head_dim and
                self.rope_theta == other.rope_theta and
                self.rope_dim == other.rope_dim and
                self.num_k_heads == other.num_k_heads and
                self.num_v_heads == other.num_v_heads and
                self.head_k_dim == other.head_k_dim and
                self.head_v_dim == other.head_v_dim and
                self.conv_kernel == other.conv_kernel and
                self.layer_types == other.layer_types and
                self.context_length == other.context_length and
                self.rope_scaling == other.rope_scaling and
                self.tied_embeddings == other.tied_embeddings and
                self.num_mtp_layers == other.num_mtp_layers and
                self.output_gate == other.output_gate and
                self.extra == other.extra and
                self.num_experts == other.num_experts and
                self.num_experts_per_tok == other.num_experts_per_tok and
                self.moe_intermediate_size == other.moe_intermediate_size and
                self.shared_expert_intermediate_size == other.shared_expert_intermediate_size and
                self.norm_topk_prob == other.norm_topk_prob and
                self.hc_count == other.hc_count and
                self.hc_lowrank == other.hc_lowrank and
                self.indexer_heads == other.indexer_heads and
                self.indexer_head_dim == other.indexer_head_dim and
                self.indexer_budget == other.indexer_budget and
                self.indexer_compress_ratio == other.indexer_compress_ratio and
                self.ple_layers == other.ple_layers and
                self.ple_embed_dim == other.ple_embed_dim and
                self.ple_conv_kernel == other.ple_conv_kernel and
                self.ngram_size == other.ngram_size and
                self.heads_per_ngram == other.heads_per_ngram and
                self.ngram_vocab_size_base == other.ngram_vocab_size_base and
                self.ngram_vocab_divisor == other.ngram_vocab_divisor and
                self.ngram_seed == other.ngram_seed and
                self.eos_id == other.eos_id and
                self.mtp_rope_theta == other.mtp_rope_theta
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            vocab_size: __dataclass__init__fields__00__annotation,
            hidden_size: __dataclass__init__fields__01__annotation,
            num_layers: __dataclass__init__fields__02__annotation,
            intermediate_size: __dataclass__init__fields__03__annotation,
            rms_eps: __dataclass__init__fields__04__annotation,
            num_heads: __dataclass__init__fields__05__annotation,
            num_kv_heads: __dataclass__init__fields__06__annotation,
            head_dim: __dataclass__init__fields__07__annotation,
            rope_theta: __dataclass__init__fields__08__annotation,
            rope_dim: __dataclass__init__fields__09__annotation,
            num_k_heads: __dataclass__init__fields__10__annotation,
            num_v_heads: __dataclass__init__fields__11__annotation,
            head_k_dim: __dataclass__init__fields__12__annotation,
            head_v_dim: __dataclass__init__fields__13__annotation,
            conv_kernel: __dataclass__init__fields__14__annotation,
            layer_types: __dataclass__init__fields__15__annotation,
            context_length: __dataclass__init__fields__16__annotation = __dataclass__init__fields__16__default,
            rope_scaling: __dataclass__init__fields__17__annotation = __dataclass__init__fields__17__default,
            tied_embeddings: __dataclass__init__fields__18__annotation = __dataclass__init__fields__18__default,
            num_mtp_layers: __dataclass__init__fields__19__annotation = __dataclass__init__fields__19__default,
            output_gate: __dataclass__init__fields__20__annotation = __dataclass__init__fields__20__default,
            extra: __dataclass__init__fields__21__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            num_experts: __dataclass__init__fields__22__annotation = __dataclass__init__fields__22__default,
            num_experts_per_tok: __dataclass__init__fields__23__annotation = __dataclass__init__fields__23__default,
            moe_intermediate_size: __dataclass__init__fields__24__annotation = __dataclass__init__fields__24__default,
            shared_expert_intermediate_size: __dataclass__init__fields__25__annotation = __dataclass__init__fields__25__default,
            norm_topk_prob: __dataclass__init__fields__26__annotation = __dataclass__init__fields__26__default,
            hc_count: __dataclass__init__fields__27__annotation = __dataclass__init__fields__27__default,
            hc_lowrank: __dataclass__init__fields__28__annotation = __dataclass__init__fields__28__default,
            indexer_heads: __dataclass__init__fields__29__annotation = __dataclass__init__fields__29__default,
            indexer_head_dim: __dataclass__init__fields__30__annotation = __dataclass__init__fields__30__default,
            indexer_budget: __dataclass__init__fields__31__annotation = __dataclass__init__fields__31__default,
            indexer_compress_ratio: __dataclass__init__fields__32__annotation = __dataclass__init__fields__32__default,
            ple_layers: __dataclass__init__fields__33__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            ple_embed_dim: __dataclass__init__fields__34__annotation = __dataclass__init__fields__34__default,
            ple_conv_kernel: __dataclass__init__fields__35__annotation = __dataclass__init__fields__35__default,
            ngram_size: __dataclass__init__fields__36__annotation = __dataclass__init__fields__36__default,
            heads_per_ngram: __dataclass__init__fields__37__annotation = __dataclass__init__fields__37__default,
            ngram_vocab_size_base: __dataclass__init__fields__38__annotation = __dataclass__init__fields__38__default,
            ngram_vocab_divisor: __dataclass__init__fields__39__annotation = __dataclass__init__fields__39__default,
            ngram_seed: __dataclass__init__fields__40__annotation = __dataclass__init__fields__40__default,
            eos_id: __dataclass__init__fields__41__annotation = __dataclass__init__fields__41__default,
            mtp_rope_theta: __dataclass__init__fields__42__annotation = __dataclass__init__fields__42__default,
        ) -> __dataclass__None:
            if extra is __dataclass__HAS_DEFAULT_FACTORY:
                extra = __dataclass__init__fields__21__default_factory()
            if ple_layers is __dataclass__HAS_DEFAULT_FACTORY:
                ple_layers = __dataclass__init__fields__33__default_factory()
            self.vocab_size = vocab_size
            self.hidden_size = hidden_size
            self.num_layers = num_layers
            self.intermediate_size = intermediate_size
            self.rms_eps = rms_eps
            self.num_heads = num_heads
            self.num_kv_heads = num_kv_heads
            self.head_dim = head_dim
            self.rope_theta = rope_theta
            self.rope_dim = rope_dim
            self.num_k_heads = num_k_heads
            self.num_v_heads = num_v_heads
            self.head_k_dim = head_k_dim
            self.head_v_dim = head_v_dim
            self.conv_kernel = conv_kernel
            self.layer_types = layer_types
            self.context_length = context_length
            self.rope_scaling = rope_scaling
            self.tied_embeddings = tied_embeddings
            self.num_mtp_layers = num_mtp_layers
            self.output_gate = output_gate
            self.extra = extra
            self.num_experts = num_experts
            self.num_experts_per_tok = num_experts_per_tok
            self.moe_intermediate_size = moe_intermediate_size
            self.shared_expert_intermediate_size = shared_expert_intermediate_size
            self.norm_topk_prob = norm_topk_prob
            self.hc_count = hc_count
            self.hc_lowrank = hc_lowrank
            self.indexer_heads = indexer_heads
            self.indexer_head_dim = indexer_head_dim
            self.indexer_budget = indexer_budget
            self.indexer_compress_ratio = indexer_compress_ratio
            self.ple_layers = ple_layers
            self.ple_embed_dim = ple_embed_dim
            self.ple_conv_kernel = ple_conv_kernel
            self.ngram_size = ngram_size
            self.heads_per_ngram = heads_per_ngram
            self.ngram_vocab_size_base = ngram_vocab_size_base
            self.ngram_vocab_divisor = ngram_vocab_divisor
            self.ngram_seed = ngram_seed
            self.eos_id = eos_id
            self.mtp_rope_theta = mtp_rope_theta

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"vocab_size={self.vocab_size!r}")
            parts.append(f"hidden_size={self.hidden_size!r}")
            parts.append(f"num_layers={self.num_layers!r}")
            parts.append(f"intermediate_size={self.intermediate_size!r}")
            parts.append(f"rms_eps={self.rms_eps!r}")
            parts.append(f"num_heads={self.num_heads!r}")
            parts.append(f"num_kv_heads={self.num_kv_heads!r}")
            parts.append(f"head_dim={self.head_dim!r}")
            parts.append(f"rope_theta={self.rope_theta!r}")
            parts.append(f"rope_dim={self.rope_dim!r}")
            parts.append(f"num_k_heads={self.num_k_heads!r}")
            parts.append(f"num_v_heads={self.num_v_heads!r}")
            parts.append(f"head_k_dim={self.head_k_dim!r}")
            parts.append(f"head_v_dim={self.head_v_dim!r}")
            parts.append(f"conv_kernel={self.conv_kernel!r}")
            parts.append(f"layer_types={self.layer_types!r}")
            parts.append(f"context_length={self.context_length!r}")
            parts.append(f"rope_scaling={self.rope_scaling!r}")
            parts.append(f"tied_embeddings={self.tied_embeddings!r}")
            parts.append(f"num_mtp_layers={self.num_mtp_layers!r}")
            parts.append(f"output_gate={self.output_gate!r}")
            parts.append(f"extra={self.extra!r}")
            parts.append(f"num_experts={self.num_experts!r}")
            parts.append(f"num_experts_per_tok={self.num_experts_per_tok!r}")
            parts.append(f"moe_intermediate_size={self.moe_intermediate_size!r}")
            parts.append(f"shared_expert_intermediate_size={self.shared_expert_intermediate_size!r}")
            parts.append(f"norm_topk_prob={self.norm_topk_prob!r}")
            parts.append(f"hc_count={self.hc_count!r}")
            parts.append(f"hc_lowrank={self.hc_lowrank!r}")
            parts.append(f"indexer_heads={self.indexer_heads!r}")
            parts.append(f"indexer_head_dim={self.indexer_head_dim!r}")
            parts.append(f"indexer_budget={self.indexer_budget!r}")
            parts.append(f"indexer_compress_ratio={self.indexer_compress_ratio!r}")
            parts.append(f"ple_layers={self.ple_layers!r}")
            parts.append(f"ple_embed_dim={self.ple_embed_dim!r}")
            parts.append(f"ple_conv_kernel={self.ple_conv_kernel!r}")
            parts.append(f"ngram_size={self.ngram_size!r}")
            parts.append(f"heads_per_ngram={self.heads_per_ngram!r}")
            parts.append(f"ngram_vocab_size_base={self.ngram_vocab_size_base!r}")
            parts.append(f"ngram_vocab_divisor={self.ngram_vocab_divisor!r}")
            parts.append(f"ngram_seed={self.ngram_seed!r}")
            parts.append(f"eos_id={self.eos_id!r}")
            parts.append(f"mtp_rope_theta={self.mtp_rope_theta!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='80fea30b87208d34ad03d85b3efb38910459ee2a',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('name', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('call_syntax', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('open_think', True, True, None, True, False, False, None), 'instance', '"
            "value', None, False, False, False), (('empty_think', True, True, None, True, False, False, None), 'instanc"
            "e', 'value', None, False, False, False), (('python_literals', True, True, None, True, False, False, None),"
            " 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (Fals"
            "e, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.models.qwen.serve.chat', 'ChatFormat'),
    ),
)
def _process_dataclass__80fea30b87208d34ad03d85b3efb38910459ee2a():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                name=self.name,
                call_syntax=self.call_syntax,
                open_think=self.open_think,
                empty_think=self.empty_think,
                python_literals=self.python_literals,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.name == other.name and
                self.call_syntax == other.call_syntax and
                self.open_think == other.open_think and
                self.empty_think == other.empty_think and
                self.python_literals == other.python_literals
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'name',
            'call_syntax',
            'open_think',
            'empty_think',
            'python_literals',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.name,
                self.call_syntax,
                self.open_think,
                self.empty_think,
                self.python_literals,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            name: __dataclass__init__fields__0__annotation,
            call_syntax: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            open_think: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            empty_think: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            python_literals: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'call_syntax', call_syntax)
            __dataclass__object_setattr(self, 'open_think', open_think)
            __dataclass__object_setattr(self, 'empty_think', empty_think)
            __dataclass__object_setattr(self, 'python_literals', python_literals)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"name={self.name!r}")
            parts.append(f"call_syntax={self.call_syntax!r}")
            parts.append(f"open_think={self.open_think!r}")
            parts.append(f"empty_think={self.empty_think!r}")
            parts.append(f"python_literals={self.python_literals!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='3b5d0a8043ba106afe9ba48e23c0e8a7a7ed173d',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('codes', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('scale_inv', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('block_n', True, True, None, True, False, False, None), 'instance', 'mi"
            "ssing', None, False, False, False), (('block_k', True, True, None, True, False, False, None), 'instance', "
            "'missing', None, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance',"
            " 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ("
            ")), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.ops.microscaled', 'BlockFp8Weight'),
    ),
)
def _process_dataclass__3b5d0a8043ba106afe9ba48e23c0e8a7a7ed173d():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                codes=self.codes,
                scale_inv=self.scale_inv,
                block_n=self.block_n,
                block_k=self.block_k,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.codes == other.codes and
                self.scale_inv == other.scale_inv and
                self.block_n == other.block_n and
                self.block_k == other.block_k and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'codes',
            'scale_inv',
            'block_n',
            'block_k',
            'shape',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.codes,
                self.scale_inv,
                self.block_n,
                self.block_k,
                self.shape,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            codes: __dataclass__init__fields__0__annotation,
            scale_inv: __dataclass__init__fields__1__annotation,
            block_n: __dataclass__init__fields__2__annotation,
            block_k: __dataclass__init__fields__3__annotation,
            shape: __dataclass__init__fields__4__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'codes', codes)
            __dataclass__object_setattr(self, 'scale_inv', scale_inv)
            __dataclass__object_setattr(self, 'block_n', block_n)
            __dataclass__object_setattr(self, 'block_k', block_k)
            __dataclass__object_setattr(self, 'shape', shape)
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"codes={self.codes!r}")
            parts.append(f"scale_inv={self.scale_inv!r}")
            parts.append(f"block_n={self.block_n!r}")
            parts.append(f"block_k={self.block_k!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='8b15f56892473f4d9099409c5c3f05074a147047',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('fmt', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('codes', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('scales', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('outer', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('shape', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, True, ()), ((),)"
            ", (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.ops.microscaled', 'MicroscaledMatrix'),
        ('omllm.local.ops.microscaled', 'MicroscaledWeight'),
    ),
)
def _process_dataclass__8b15f56892473f4d9099409c5c3f05074a147047():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                fmt=self.fmt,
                codes=self.codes,
                scales=self.scales,
                outer=self.outer,
                shape=self.shape,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.fmt == other.fmt and
                self.codes == other.codes and
                self.scales == other.scales and
                self.outer == other.outer and
                self.shape == other.shape
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'fmt',
            'codes',
            'scales',
            'outer',
            'shape',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.fmt,
                self.codes,
                self.scales,
                self.outer,
                self.shape,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            fmt: __dataclass__init__fields__0__annotation,
            codes: __dataclass__init__fields__1__annotation,
            scales: __dataclass__init__fields__2__annotation,
            outer: __dataclass__init__fields__3__annotation,
            shape: __dataclass__init__fields__4__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'fmt', fmt)
            __dataclass__object_setattr(self, 'codes', codes)
            __dataclass__object_setattr(self, 'scales', scales)
            __dataclass__object_setattr(self, 'outer', outer)
            __dataclass__object_setattr(self, 'shape', shape)
            self.__post_init__()

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"fmt={self.fmt!r}")
            parts.append(f"codes={self.codes!r}")
            parts.append(f"scales={self.scales!r}")
            parts.append(f"outer={self.outer!r}")
            parts.append(f"shape={self.shape!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='dc346acb8d24d224cbb868fd5a4e5b2fe08fcc40',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('snap', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('tier', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('nbytes', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('tick', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),)"
            ", (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.prefix.cache', '_Entry'),
    ),
)
def _process_dataclass__dc346acb8d24d224cbb868fd5a4e5b2fe08fcc40():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                snap=self.snap,
                tier=self.tier,
                nbytes=self.nbytes,
                tick=self.tick,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.snap == other.snap and
                self.tier == other.tier and
                self.nbytes == other.nbytes and
                self.tick == other.tick
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            snap: __dataclass__init__fields__0__annotation,
            tier: __dataclass__init__fields__1__annotation,
            nbytes: __dataclass__init__fields__2__annotation,
            tick: __dataclass__init__fields__3__annotation,
        ) -> __dataclass__None:
            self.snap = snap
            self.tier = tier
            self.nbytes = nbytes
            self.tick = tick

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"snap={self.snap!r}")
            parts.append(f"tier={self.tier!r}")
            parts.append(f"nbytes={self.nbytes!r}")
            parts.append(f"tick={self.tick!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='e2d580eb8390b3733970c3370f42ef267dc7ed6e',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('enabled', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False), (('device_mib', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('host_mib', True, True, None, True, False, False, None), 'instance', 'va"
            "lue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ("
            "(),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.prefix.inject', 'PrefixConfig'),
    ),
)
def _process_dataclass__e2d580eb8390b3733970c3370f42ef267dc7ed6e():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                enabled=self.enabled,
                device_mib=self.device_mib,
                host_mib=self.host_mib,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.enabled == other.enabled and
                self.device_mib == other.device_mib and
                self.host_mib == other.host_mib
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'enabled',
            'device_mib',
            'host_mib',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.enabled,
                self.device_mib,
                self.host_mib,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            enabled: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            device_mib: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            host_mib: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'enabled', enabled)
            __dataclass__object_setattr(self, 'device_mib', device_mib)
            __dataclass__object_setattr(self, 'host_mib', host_mib)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"enabled={self.enabled!r}")
            parts.append(f"device_mib={self.device_mib!r}")
            parts.append(f"host_mib={self.host_mib!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='6a30b638c2474824ad927ecab6db080cb68d019b',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('defaults', True, True, None, True, False, False, None), 'instance', 'factory"
            "', None, False, False, False), (('enable_thinking', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('preserve_thinking', True, True, None, True, False, False, None)"
            ", 'instance', 'value', None, False, False, False), (('reasoning_effort', True, True, None, True, False, Fa"
            "lse, None), 'instance', 'value', None, False, False, False), (('open_think', True, True, None, True, False"
            ", False, None), 'instance', 'value', None, False, False, False), (('chat_format', True, True, None, True, "
            "False, False, None), 'instance', 'value', None, False, False, False), (('max_queue', True, True, None, Tru"
            "e, False, False, None), 'instance', 'value', None, False, False, False), (('model_name', True, True, None,"
            " True, False, False, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (F"
            "alse,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.serve.inject', 'ServeConfig'),
    ),
)
def _process_dataclass__6a30b638c2474824ad927ecab6db080cb68d019b():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default_factory = __dataclass__spec.fields[0].default.must().fn
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__7__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__7__default = __dataclass__spec.fields[7].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                defaults=self.defaults,
                enable_thinking=self.enable_thinking,
                preserve_thinking=self.preserve_thinking,
                reasoning_effort=self.reasoning_effort,
                open_think=self.open_think,
                chat_format=self.chat_format,
                max_queue=self.max_queue,
                model_name=self.model_name,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.defaults == other.defaults and
                self.enable_thinking == other.enable_thinking and
                self.preserve_thinking == other.preserve_thinking and
                self.reasoning_effort == other.reasoning_effort and
                self.open_think == other.open_think and
                self.chat_format == other.chat_format and
                self.max_queue == other.max_queue and
                self.model_name == other.model_name
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'defaults',
            'enable_thinking',
            'preserve_thinking',
            'reasoning_effort',
            'open_think',
            'chat_format',
            'max_queue',
            'model_name',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.defaults,
                self.enable_thinking,
                self.preserve_thinking,
                self.reasoning_effort,
                self.open_think,
                self.chat_format,
                self.max_queue,
                self.model_name,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            defaults: __dataclass__init__fields__0__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            enable_thinking: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            preserve_thinking: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            reasoning_effort: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            open_think: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            chat_format: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            max_queue: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
            model_name: __dataclass__init__fields__7__annotation = __dataclass__init__fields__7__default,
        ) -> __dataclass__None:
            if defaults is __dataclass__HAS_DEFAULT_FACTORY:
                defaults = __dataclass__init__fields__0__default_factory()
            __dataclass__object_setattr(self, 'defaults', defaults)
            __dataclass__object_setattr(self, 'enable_thinking', enable_thinking)
            __dataclass__object_setattr(self, 'preserve_thinking', preserve_thinking)
            __dataclass__object_setattr(self, 'reasoning_effort', reasoning_effort)
            __dataclass__object_setattr(self, 'open_think', open_think)
            __dataclass__object_setattr(self, 'chat_format', chat_format)
            __dataclass__object_setattr(self, 'max_queue', max_queue)
            __dataclass__object_setattr(self, 'model_name', model_name)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"defaults={self.defaults!r}")
            parts.append(f"enable_thinking={self.enable_thinking!r}")
            parts.append(f"preserve_thinking={self.preserve_thinking!r}")
            parts.append(f"reasoning_effort={self.reasoning_effort!r}")
            parts.append(f"open_think={self.open_think!r}")
            parts.append(f"chat_format={self.chat_format!r}")
            parts.append(f"max_queue={self.max_queue!r}")
            parts.append(f"model_name={self.model_name!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='3867b098bc8b046139a854ae6a6c7c49fd047cbf',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('reasoning_effort', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False), (('chat_format', True, True, None, True, False, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('open_think', True, True, None, True, False, False, None), 'in"
            "stance', 'value', None, False, False, False), (('preserve_thinking', True, True, None, True, False, False,"
            " None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,)"
            ", (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.serve.protocols', 'ChatOptions'),
    ),
)
def _process_dataclass__3867b098bc8b046139a854ae6a6c7c49fd047cbf():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                reasoning_effort=self.reasoning_effort,
                chat_format=self.chat_format,
                open_think=self.open_think,
                preserve_thinking=self.preserve_thinking,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.reasoning_effort == other.reasoning_effort and
                self.chat_format == other.chat_format and
                self.open_think == other.open_think and
                self.preserve_thinking == other.preserve_thinking
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'reasoning_effort',
            'chat_format',
            'open_think',
            'preserve_thinking',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.reasoning_effort,
                self.chat_format,
                self.open_think,
                self.preserve_thinking,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            reasoning_effort: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            chat_format: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            open_think: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            preserve_thinking: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'reasoning_effort', reasoning_effort)
            __dataclass__object_setattr(self, 'chat_format', chat_format)
            __dataclass__object_setattr(self, 'open_think', open_think)
            __dataclass__object_setattr(self, 'preserve_thinking', preserve_thinking)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"reasoning_effort={self.reasoning_effort!r}")
            parts.append(f"chat_format={self.chat_format!r}")
            parts.append(f"open_think={self.open_think!r}")
            parts.append(f"preserve_thinking={self.preserve_thinking!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='55fd7bf8ea0006e26e99415b447132e553a4175e',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('name', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('speaks', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('make', True, True, None, True, False, False, None), 'instance', 'missing',"
            " None, False, False, False), (('format_names', True, True, None, True, False, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('priority', True, True, None, True, False, False, None), 'instance', "
            "'value', None, False, False, False), (('handles_format', True, True, None, True, False, False, None), 'ins"
            "tance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, Fa"
            "lse, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.serve.protocols', 'ChatProtocolFamily'),
    ),
)
def _process_dataclass__55fd7bf8ea0006e26e99415b447132e553a4175e():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                name=self.name,
                speaks=self.speaks,
                make=self.make,
                format_names=self.format_names,
                priority=self.priority,
                handles_format=self.handles_format,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.name == other.name and
                self.speaks == other.speaks and
                self.make == other.make and
                self.format_names == other.format_names and
                self.priority == other.priority and
                self.handles_format == other.handles_format
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'name',
            'speaks',
            'make',
            'format_names',
            'priority',
            'handles_format',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.name,
                self.speaks,
                self.make,
                self.format_names,
                self.priority,
                self.handles_format,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            name: __dataclass__init__fields__0__annotation,
            speaks: __dataclass__init__fields__1__annotation,
            make: __dataclass__init__fields__2__annotation,
            format_names: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            priority: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            handles_format: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'speaks', speaks)
            __dataclass__object_setattr(self, 'make', make)
            __dataclass__object_setattr(self, 'format_names', format_names)
            __dataclass__object_setattr(self, 'priority', priority)
            __dataclass__object_setattr(self, 'handles_format', handles_format)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"name={self.name!r}")
            parts.append(f"speaks={self.speaks!r}")
            parts.append(f"make={self.make!r}")
            parts.append(f"format_names={self.format_names!r}")
            parts.append(f"priority={self.priority!r}")
            parts.append(f"handles_format={self.handles_format!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='90743ff9b91b5e5027b585bbd2fe83f18e29e304',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('content', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('reasoning', True, True, None, True, False, False, None), 'instance', 'mi"
            "ssing', None, False, False, False), (('tool_calls', True, True, None, True, False, False, None), 'instance"
            "', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False"
            ", ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.serve.protocols', 'Parsed'),
    ),
)
def _process_dataclass__90743ff9b91b5e5027b585bbd2fe83f18e29e304():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                content=self.content,
                reasoning=self.reasoning,
                tool_calls=self.tool_calls,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.content == other.content and
                self.reasoning == other.reasoning and
                self.tool_calls == other.tool_calls
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            content: __dataclass__init__fields__0__annotation,
            reasoning: __dataclass__init__fields__1__annotation,
            tool_calls: __dataclass__init__fields__2__annotation,
        ) -> __dataclass__None:
            self.content = content
            self.reasoning = reasoning
            self.tool_calls = tool_calls

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"content={self.content!r}")
            parts.append(f"reasoning={self.reasoning!r}")
            parts.append(f"tool_calls={self.tool_calls!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ed76adf9ade0afcaa977df48d02a4c165bb84c9b',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('messages', True, True, None, True, False, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('tools', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('stream', True, True, None, True, False, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('max_tokens', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('temperature', True, True, None, True, False, False, None), 'in"
            "stance', 'missing', None, False, False, False), (('top_k', True, True, None, True, False, False, None), 'i"
            "nstance', 'missing', None, False, False, False), (('top_p', True, True, None, True, False, False, None), '"
            "instance', 'missing', None, False, False, False), (('min_p', True, True, None, True, False, False, None), "
            "'instance', 'missing', None, False, False, False), (('presence_penalty', True, True, None, True, False, Fa"
            "lse, None), 'instance', 'missing', None, False, False, False), (('frequency_penalty', True, True, None, Tr"
            "ue, False, False, None), 'instance', 'missing', None, False, False, False), (('seed', True, True, None, Tr"
            "ue, False, False, None), 'instance', 'missing', None, False, False, False), (('stop', True, True, None, Tr"
            "ue, False, False, None), 'instance', 'missing', None, False, False, False), (('enable_thinking', True, Tru"
            "e, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('model', True, Tr"
            "ue, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('tool_choice', Tru"
            "e, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('response_for"
            "mat', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('rea"
            "soning_effort', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, Fals"
            "e)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.serve.serving', 'Request'),
    ),
)
def _process_dataclass__ed76adf9ade0afcaa977df48d02a4c165bb84c9b():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__13__default = __dataclass__spec.fields[13].default.must()
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__14__default = __dataclass__spec.fields[14].default.must()
        __dataclass__init__fields__15__annotation = __dataclass__spec.fields[15].annotation
        __dataclass__init__fields__15__default = __dataclass__spec.fields[15].default.must()
        __dataclass__init__fields__16__annotation = __dataclass__spec.fields[16].annotation
        __dataclass__init__fields__16__default = __dataclass__spec.fields[16].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                messages=self.messages,
                tools=self.tools,
                stream=self.stream,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                top_k=self.top_k,
                top_p=self.top_p,
                min_p=self.min_p,
                presence_penalty=self.presence_penalty,
                frequency_penalty=self.frequency_penalty,
                seed=self.seed,
                stop=self.stop,
                enable_thinking=self.enable_thinking,
                model=self.model,
                tool_choice=self.tool_choice,
                response_format=self.response_format,
                reasoning_effort=self.reasoning_effort,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.messages == other.messages and
                self.tools == other.tools and
                self.stream == other.stream and
                self.max_tokens == other.max_tokens and
                self.temperature == other.temperature and
                self.top_k == other.top_k and
                self.top_p == other.top_p and
                self.min_p == other.min_p and
                self.presence_penalty == other.presence_penalty and
                self.frequency_penalty == other.frequency_penalty and
                self.seed == other.seed and
                self.stop == other.stop and
                self.enable_thinking == other.enable_thinking and
                self.model == other.model and
                self.tool_choice == other.tool_choice and
                self.response_format == other.response_format and
                self.reasoning_effort == other.reasoning_effort
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            messages: __dataclass__init__fields__00__annotation,
            tools: __dataclass__init__fields__01__annotation,
            stream: __dataclass__init__fields__02__annotation,
            max_tokens: __dataclass__init__fields__03__annotation,
            temperature: __dataclass__init__fields__04__annotation,
            top_k: __dataclass__init__fields__05__annotation,
            top_p: __dataclass__init__fields__06__annotation,
            min_p: __dataclass__init__fields__07__annotation,
            presence_penalty: __dataclass__init__fields__08__annotation,
            frequency_penalty: __dataclass__init__fields__09__annotation,
            seed: __dataclass__init__fields__10__annotation,
            stop: __dataclass__init__fields__11__annotation,
            enable_thinking: __dataclass__init__fields__12__annotation,
            model: __dataclass__init__fields__13__annotation = __dataclass__init__fields__13__default,
            tool_choice: __dataclass__init__fields__14__annotation = __dataclass__init__fields__14__default,
            response_format: __dataclass__init__fields__15__annotation = __dataclass__init__fields__15__default,
            reasoning_effort: __dataclass__init__fields__16__annotation = __dataclass__init__fields__16__default,
        ) -> __dataclass__None:
            self.messages = messages
            self.tools = tools
            self.stream = stream
            self.max_tokens = max_tokens
            self.temperature = temperature
            self.top_k = top_k
            self.top_p = top_p
            self.min_p = min_p
            self.presence_penalty = presence_penalty
            self.frequency_penalty = frequency_penalty
            self.seed = seed
            self.stop = stop
            self.enable_thinking = enable_thinking
            self.model = model
            self.tool_choice = tool_choice
            self.response_format = response_format
            self.reasoning_effort = reasoning_effort

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"messages={self.messages!r}")
            parts.append(f"tools={self.tools!r}")
            parts.append(f"stream={self.stream!r}")
            parts.append(f"max_tokens={self.max_tokens!r}")
            parts.append(f"temperature={self.temperature!r}")
            parts.append(f"top_k={self.top_k!r}")
            parts.append(f"top_p={self.top_p!r}")
            parts.append(f"min_p={self.min_p!r}")
            parts.append(f"presence_penalty={self.presence_penalty!r}")
            parts.append(f"frequency_penalty={self.frequency_penalty!r}")
            parts.append(f"seed={self.seed!r}")
            parts.append(f"stop={self.stop!r}")
            parts.append(f"enable_thinking={self.enable_thinking!r}")
            parts.append(f"model={self.model!r}")
            parts.append(f"tool_choice={self.tool_choice!r}")
            parts.append(f"response_format={self.response_format!r}")
            parts.append(f"reasoning_effort={self.reasoning_effort!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='0a1e02fe714bf50e1167fbc2a482aef5fc27befc',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('text', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('ids', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('content', True, True, None, True, False, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('reasoning', True, True, None, True, False, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('tool_calls', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('finish_reason', True, True, None, True, False, False, None), '"
            "instance', 'missing', None, False, False, False), (('prompt_tokens', True, True, None, True, False, False,"
            " None), 'instance', 'missing', None, False, False, False), (('prompt_reused', True, True, None, True, Fals"
            "e, False, None), 'instance', 'missing', None, False, False, False), (('completion_tokens', True, True, Non"
            "e, True, False, False, None), 'instance', 'missing', None, False, False, False), (('prefill_s', True, True"
            ", None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('total_s', True, T"
            "rue, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('spec_rounds', "
            "True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False), (('spec_ac"
            "cepted', True, True, None, True, False, False, None), 'instance', 'missing', None, False, False, False)), "
            "False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.serve.serving', 'Result'),
    ),
)
def _process_dataclass__0a1e02fe714bf50e1167fbc2a482aef5fc27befc():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                text=self.text,
                ids=self.ids,
                content=self.content,
                reasoning=self.reasoning,
                tool_calls=self.tool_calls,
                finish_reason=self.finish_reason,
                prompt_tokens=self.prompt_tokens,
                prompt_reused=self.prompt_reused,
                completion_tokens=self.completion_tokens,
                prefill_s=self.prefill_s,
                total_s=self.total_s,
                spec_rounds=self.spec_rounds,
                spec_accepted=self.spec_accepted,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.text == other.text and
                self.ids == other.ids and
                self.content == other.content and
                self.reasoning == other.reasoning and
                self.tool_calls == other.tool_calls and
                self.finish_reason == other.finish_reason and
                self.prompt_tokens == other.prompt_tokens and
                self.prompt_reused == other.prompt_reused and
                self.completion_tokens == other.completion_tokens and
                self.prefill_s == other.prefill_s and
                self.total_s == other.total_s and
                self.spec_rounds == other.spec_rounds and
                self.spec_accepted == other.spec_accepted
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            text: __dataclass__init__fields__00__annotation,
            ids: __dataclass__init__fields__01__annotation,
            content: __dataclass__init__fields__02__annotation,
            reasoning: __dataclass__init__fields__03__annotation,
            tool_calls: __dataclass__init__fields__04__annotation,
            finish_reason: __dataclass__init__fields__05__annotation,
            prompt_tokens: __dataclass__init__fields__06__annotation,
            prompt_reused: __dataclass__init__fields__07__annotation,
            completion_tokens: __dataclass__init__fields__08__annotation,
            prefill_s: __dataclass__init__fields__09__annotation,
            total_s: __dataclass__init__fields__10__annotation,
            spec_rounds: __dataclass__init__fields__11__annotation,
            spec_accepted: __dataclass__init__fields__12__annotation,
        ) -> __dataclass__None:
            self.text = text
            self.ids = ids
            self.content = content
            self.reasoning = reasoning
            self.tool_calls = tool_calls
            self.finish_reason = finish_reason
            self.prompt_tokens = prompt_tokens
            self.prompt_reused = prompt_reused
            self.completion_tokens = completion_tokens
            self.prefill_s = prefill_s
            self.total_s = total_s
            self.spec_rounds = spec_rounds
            self.spec_accepted = spec_accepted

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"text={self.text!r}")
            parts.append(f"ids={self.ids!r}")
            parts.append(f"content={self.content!r}")
            parts.append(f"reasoning={self.reasoning!r}")
            parts.append(f"tool_calls={self.tool_calls!r}")
            parts.append(f"finish_reason={self.finish_reason!r}")
            parts.append(f"prompt_tokens={self.prompt_tokens!r}")
            parts.append(f"prompt_reused={self.prompt_reused!r}")
            parts.append(f"completion_tokens={self.completion_tokens!r}")
            parts.append(f"prefill_s={self.prefill_s!r}")
            parts.append(f"total_s={self.total_s!r}")
            parts.append(f"spec_rounds={self.spec_rounds!r}")
            parts.append(f"spec_accepted={self.spec_accepted!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='9b4c404260e467053baf01f5efeef718d7ccdff5',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('temperature', True, True, None, True, False, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('top_k', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('top_p', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('min_p', True, True, None, True, False, False, None), 'instance', 'value'"
            ", None, False, False, False), (('presence_penalty', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('frequency_penalty', True, True, None, True, False, False, None)"
            ", 'instance', 'value', None, False, False, False), (('max_tokens', True, True, None, True, False, False, N"
            "one), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), "
            "(False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.serve.serving', 'SamplingDefaults'),
    ),
)
def _process_dataclass__9b4c404260e467053baf01f5efeef718d7ccdff5():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                temperature=self.temperature,
                top_k=self.top_k,
                top_p=self.top_p,
                min_p=self.min_p,
                presence_penalty=self.presence_penalty,
                frequency_penalty=self.frequency_penalty,
                max_tokens=self.max_tokens,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.temperature == other.temperature and
                self.top_k == other.top_k and
                self.top_p == other.top_p and
                self.min_p == other.min_p and
                self.presence_penalty == other.presence_penalty and
                self.frequency_penalty == other.frequency_penalty and
                self.max_tokens == other.max_tokens
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            temperature: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            top_k: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            top_p: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            min_p: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            presence_penalty: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            frequency_penalty: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            max_tokens: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
        ) -> __dataclass__None:
            self.temperature = temperature
            self.top_k = top_k
            self.top_p = top_p
            self.min_p = min_p
            self.presence_penalty = presence_penalty
            self.frequency_penalty = frequency_penalty
            self.max_tokens = max_tokens

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"temperature={self.temperature!r}")
            parts.append(f"top_k={self.top_k!r}")
            parts.append(f"top_p={self.top_p!r}")
            parts.append(f"min_p={self.min_p!r}")
            parts.append(f"presence_penalty={self.presence_penalty!r}")
            parts.append(f"frequency_penalty={self.frequency_penalty!r}")
            parts.append(f"max_tokens={self.max_tokens!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='4ac65679c730ef009baec14762815adeaec6b6e3',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('hidden_size', True, True, None, True, False, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('intermediate_size', True, True, None, True, False, False, None), 'inst"
            "ance', 'value', None, False, False, False), (('num_hidden_layers', True, True, None, True, False, False, N"
            "one), 'instance', 'value', None, False, False, False), (('num_attention_heads', True, True, None, True, Fa"
            "lse, False, None), 'instance', 'value', None, False, False, False), (('num_key_value_heads', True, True, N"
            "one, True, False, False, None), 'instance', 'value', None, False, False, False), (('head_dim', True, True,"
            " None, True, False, False, None), 'instance', 'value', None, False, False, False), (('rms_norm_eps', True,"
            " True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('rope_theta', T"
            "rue, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('sliding_wi"
            "ndow', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), (('la"
            "yer_types', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, False), "
            "(('block_size', True, True, None, True, False, False, None), 'instance', 'value', None, False, False, Fals"
            "e), (('mask_token_id', True, True, None, True, False, False, None), 'instance', 'value', None, False, Fals"
            "e, False), (('target_layer_ids', True, True, None, True, False, False, None), 'instance', 'value', None, F"
            "alse, False, False), (('conv_kernel_size', True, True, None, True, False, False, None), 'instance', 'value"
            "', None, False, False, False), (('conv_group_size', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('selector_rank', True, True, None, True, False, False, None), 'i"
            "nstance', 'value', None, False, False, False), (('selector_top_k', True, True, None, True, False, False, N"
            "one), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), "
            "(False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.spec.dflash.config', 'DFlashConfig'),
    ),
)
def _process_dataclass__4ac65679c730ef009baec14762815adeaec6b6e3():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__00__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__00__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__01__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__01__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__02__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__02__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__03__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__03__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__04__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__04__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__05__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__05__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__06__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default = __dataclass__spec.fields[8].default.must()
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default = __dataclass__spec.fields[9].default.must()
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__10__default = __dataclass__spec.fields[10].default.must()
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__11__default = __dataclass__spec.fields[11].default.must()
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__12__default = __dataclass__spec.fields[12].default.must()
        __dataclass__init__fields__13__annotation = __dataclass__spec.fields[13].annotation
        __dataclass__init__fields__13__default = __dataclass__spec.fields[13].default.must()
        __dataclass__init__fields__14__annotation = __dataclass__spec.fields[14].annotation
        __dataclass__init__fields__14__default = __dataclass__spec.fields[14].default.must()
        __dataclass__init__fields__15__annotation = __dataclass__spec.fields[15].annotation
        __dataclass__init__fields__15__default = __dataclass__spec.fields[15].default.must()
        __dataclass__init__fields__16__annotation = __dataclass__spec.fields[16].annotation
        __dataclass__init__fields__16__default = __dataclass__spec.fields[16].default.must()
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                hidden_size=self.hidden_size,
                intermediate_size=self.intermediate_size,
                num_hidden_layers=self.num_hidden_layers,
                num_attention_heads=self.num_attention_heads,
                num_key_value_heads=self.num_key_value_heads,
                head_dim=self.head_dim,
                rms_norm_eps=self.rms_norm_eps,
                rope_theta=self.rope_theta,
                sliding_window=self.sliding_window,
                layer_types=self.layer_types,
                block_size=self.block_size,
                mask_token_id=self.mask_token_id,
                target_layer_ids=self.target_layer_ids,
                conv_kernel_size=self.conv_kernel_size,
                conv_group_size=self.conv_group_size,
                selector_rank=self.selector_rank,
                selector_top_k=self.selector_top_k,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.hidden_size == other.hidden_size and
                self.intermediate_size == other.intermediate_size and
                self.num_hidden_layers == other.num_hidden_layers and
                self.num_attention_heads == other.num_attention_heads and
                self.num_key_value_heads == other.num_key_value_heads and
                self.head_dim == other.head_dim and
                self.rms_norm_eps == other.rms_norm_eps and
                self.rope_theta == other.rope_theta and
                self.sliding_window == other.sliding_window and
                self.layer_types == other.layer_types and
                self.block_size == other.block_size and
                self.mask_token_id == other.mask_token_id and
                self.target_layer_ids == other.target_layer_ids and
                self.conv_kernel_size == other.conv_kernel_size and
                self.conv_group_size == other.conv_group_size and
                self.selector_rank == other.selector_rank and
                self.selector_top_k == other.selector_top_k
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            hidden_size: __dataclass__init__fields__00__annotation = __dataclass__init__fields__00__default,
            intermediate_size: __dataclass__init__fields__01__annotation = __dataclass__init__fields__01__default,
            num_hidden_layers: __dataclass__init__fields__02__annotation = __dataclass__init__fields__02__default,
            num_attention_heads: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            num_key_value_heads: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            head_dim: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            rms_norm_eps: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            rope_theta: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            sliding_window: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            layer_types: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            block_size: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            mask_token_id: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
            target_layer_ids: __dataclass__init__fields__12__annotation = __dataclass__init__fields__12__default,
            conv_kernel_size: __dataclass__init__fields__13__annotation = __dataclass__init__fields__13__default,
            conv_group_size: __dataclass__init__fields__14__annotation = __dataclass__init__fields__14__default,
            selector_rank: __dataclass__init__fields__15__annotation = __dataclass__init__fields__15__default,
            selector_top_k: __dataclass__init__fields__16__annotation = __dataclass__init__fields__16__default,
        ) -> __dataclass__None:
            self.hidden_size = hidden_size
            self.intermediate_size = intermediate_size
            self.num_hidden_layers = num_hidden_layers
            self.num_attention_heads = num_attention_heads
            self.num_key_value_heads = num_key_value_heads
            self.head_dim = head_dim
            self.rms_norm_eps = rms_norm_eps
            self.rope_theta = rope_theta
            self.sliding_window = sliding_window
            self.layer_types = layer_types
            self.block_size = block_size
            self.mask_token_id = mask_token_id
            self.target_layer_ids = target_layer_ids
            self.conv_kernel_size = conv_kernel_size
            self.conv_group_size = conv_group_size
            self.selector_rank = selector_rank
            self.selector_top_k = selector_top_k

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"hidden_size={self.hidden_size!r}")
            parts.append(f"intermediate_size={self.intermediate_size!r}")
            parts.append(f"num_hidden_layers={self.num_hidden_layers!r}")
            parts.append(f"num_attention_heads={self.num_attention_heads!r}")
            parts.append(f"num_key_value_heads={self.num_key_value_heads!r}")
            parts.append(f"head_dim={self.head_dim!r}")
            parts.append(f"rms_norm_eps={self.rms_norm_eps!r}")
            parts.append(f"rope_theta={self.rope_theta!r}")
            parts.append(f"sliding_window={self.sliding_window!r}")
            parts.append(f"layer_types={self.layer_types!r}")
            parts.append(f"block_size={self.block_size!r}")
            parts.append(f"mask_token_id={self.mask_token_id!r}")
            parts.append(f"target_layer_ids={self.target_layer_ids!r}")
            parts.append(f"conv_kernel_size={self.conv_kernel_size!r}")
            parts.append(f"conv_group_size={self.conv_group_size!r}")
            parts.append(f"selector_rank={self.selector_rank!r}")
            parts.append(f"selector_top_k={self.selector_top_k!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='4f4f047df59b2289ad85031e3b433926ca522fed',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('model', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False), (('sampler', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('processor', True, True, None, True, False, False, None), 'instance', 'mi"
            "ssing', None, False, False, False), (('k', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('draft_vocab', True, True, None, True, False, False, None), 'instance',"
            " 'value', None, False, False, False), (('confidence', True, True, None, True, False, False, None), 'instan"
            "ce', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False"
            ", ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.spec.heads', 'DraftRequest'),
    ),
)
def _process_dataclass__4f4f047df59b2289ad85031e3b433926ca522fed():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                model=self.model,
                sampler=self.sampler,
                processor=self.processor,
                k=self.k,
                draft_vocab=self.draft_vocab,
                confidence=self.confidence,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.model == other.model and
                self.sampler == other.sampler and
                self.processor == other.processor and
                self.k == other.k and
                self.draft_vocab == other.draft_vocab and
                self.confidence == other.confidence
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'model',
            'sampler',
            'processor',
            'k',
            'draft_vocab',
            'confidence',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.model,
                self.sampler,
                self.processor,
                self.k,
                self.draft_vocab,
                self.confidence,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            model: __dataclass__init__fields__0__annotation,
            sampler: __dataclass__init__fields__1__annotation,
            processor: __dataclass__init__fields__2__annotation,
            k: __dataclass__init__fields__3__annotation,
            draft_vocab: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            confidence: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'model', model)
            __dataclass__object_setattr(self, 'sampler', sampler)
            __dataclass__object_setattr(self, 'processor', processor)
            __dataclass__object_setattr(self, 'k', k)
            __dataclass__object_setattr(self, 'draft_vocab', draft_vocab)
            __dataclass__object_setattr(self, 'confidence', confidence)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"model={self.model!r}")
            parts.append(f"sampler={self.sampler!r}")
            parts.append(f"processor={self.processor!r}")
            parts.append(f"k={self.k!r}")
            parts.append(f"draft_vocab={self.draft_vocab!r}")
            parts.append(f"confidence={self.confidence!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='eb981e596ef59d7c9340123e923b17408cbf43e3',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('head_cls', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('factory', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ("
            "(),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.spec.heads', 'DraftSourceEntry'),
    ),
)
def _process_dataclass__eb981e596ef59d7c9340123e923b17408cbf43e3():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                head_cls=self.head_cls,
                factory=self.factory,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.head_cls == other.head_cls and
                self.factory == other.factory
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'head_cls',
            'factory',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.head_cls,
                self.factory,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            head_cls: __dataclass__init__fields__0__annotation,
            factory: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'head_cls', head_cls)
            __dataclass__object_setattr(self, 'factory', factory)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"head_cls={self.head_cls!r}")
            parts.append(f"factory={self.factory!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='1c9e3f5dce2619aec2802a9d4f06b1c9ea3683a6',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('ngram', True, True, None, True, False, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('k', True, True, None, True, False, False, None), 'instance', 'value', None, F"
            "alse, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (Fa"
            "lse,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.spec.inject', 'LookupConfig'),
    ),
)
def _process_dataclass__1c9e3f5dce2619aec2802a9d4f06b1c9ea3683a6():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                ngram=self.ngram,
                k=self.k,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.ngram == other.ngram and
                self.k == other.k
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'ngram',
            'k',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.ngram,
                self.k,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            ngram: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            k: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'ngram', ngram)
            __dataclass__object_setattr(self, 'k', k)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"ngram={self.ngram!r}")
            parts.append(f"k={self.k!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='9889110493b4f8d30026babe3f29570c2ddc0af0',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('k', True, True, None, True, False, False, None), 'instance', 'value', None, "
            "False, False, False), (('draft_vocab', True, True, None, True, False, False, None), 'instance', 'value', N"
            "one, False, False, False), (('lengths', True, True, None, True, False, False, None), 'instance', 'value', "
            "None, False, False, False), (('confidence', True, True, None, True, False, False, None), 'instance', 'valu"
            "e', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), (()"
            ",), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.local.spec.inject', 'SpecConfig'),
    ),
)
def _process_dataclass__9889110493b4f8d30026babe3f29570c2ddc0af0():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__0__default = __dataclass__spec.fields[0].default.must()
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default = __dataclass__spec.fields[1].default.must()
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default = __dataclass__spec.fields[2].default.must()
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                k=self.k,
                draft_vocab=self.draft_vocab,
                lengths=self.lengths,
                confidence=self.confidence,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.k == other.k and
                self.draft_vocab == other.draft_vocab and
                self.lengths == other.lengths and
                self.confidence == other.confidence
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'k',
            'draft_vocab',
            'lengths',
            'confidence',
        }

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
                or name in __dataclass___frozen_fields
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash((
                self.k,
                self.draft_vocab,
                self.lengths,
                self.confidence,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            k: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            draft_vocab: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            lengths: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            confidence: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'k', k)
            __dataclass__object_setattr(self, 'draft_vocab', draft_vocab)
            __dataclass__object_setattr(self, 'lengths', lengths)
            __dataclass__object_setattr(self, 'confidence', confidence)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"k={self.k!r}")
            parts.append(f"draft_vocab={self.draft_vocab!r}")
            parts.append(f"lengths={self.lengths!r}")
            parts.append(f"confidence={self.confidence!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass
