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
    installer_sha1='ab48df890fd285ad807fdc962f8e129291e6890d',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('argv', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('returncode', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('stdout', True, True, None, True, True, False, None), 'instance', 'missing"
            "', None, False, False, False), (('stderr', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), (()"
            ",), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.docker.runner', 'DockerCommandResult'),
    ),
)
def _process_dataclass__ab48df890fd285ad807fdc962f8e129291e6890d():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                argv=self.argv,
                returncode=self.returncode,
                stdout=self.stdout,
                stderr=self.stderr,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.argv == other.argv and
                self.returncode == other.returncode and
                self.stdout == other.stdout and
                self.stderr == other.stderr
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'argv',
            'returncode',
            'stdout',
            'stderr',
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
                self.argv,
                self.returncode,
                self.stdout,
                self.stderr,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            argv: __dataclass__init__fields__0__annotation,
            returncode: __dataclass__init__fields__1__annotation,
            stdout: __dataclass__init__fields__2__annotation,
            stderr: __dataclass__init__fields__3__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'argv', argv)
            __dataclass__object_setattr(self, 'returncode', returncode)
            __dataclass__object_setattr(self, 'stdout', stdout)
            __dataclass__object_setattr(self, 'stderr', stderr)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"argv={self.argv!r}")
            parts.append(f"returncode={self.returncode!r}")
            parts.append(f"stdout={self.stdout!r}")
            parts.append(f"stderr={self.stderr!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='d871b0ec634ec8421ad845cc420ebee0574f9bf2',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('target', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('owned', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.docker.runner', 'PreparedContainer'),
    ),
)
def _process_dataclass__d871b0ec634ec8421ad845cc420ebee0574f9bf2():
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
                target=self.target,
                owned=self.owned,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.target == other.target and
                self.owned == other.owned
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'target',
            'owned',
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
                self.target,
                self.owned,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            target: __dataclass__init__fields__0__annotation,
            owned: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'target', target)
            __dataclass__object_setattr(self, 'owned', owned)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"target={self.target!r}")
            parts.append(f"owned={self.owned!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ade3930683eba8d36619baca9e0a27352a14b9b4',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('ansi_screen', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('plain_history_lines', True, True, None, True, True, False, None), 'inst"
            "ance', 'missing', None, False, False, False), (('cursor_row', True, True, None, True, True, False, None), "
            "'instance', 'value', None, False, False, False), (('cursor_col', True, True, None, True, True, False, None"
            "), 'instance', 'value', None, False, False, False), (('in_alt_screen', True, True, None, True, True, False"
            ", None), 'instance', 'value', None, False, False, False), (('title', True, True, None, True, True, False, "
            "None), 'instance', 'value', None, False, False, False), (('dead', True, True, None, True, True, False, Non"
            "e), 'instance', 'value', None, False, False, False), (('exit_code', True, True, None, True, True, False, N"
            "one), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), "
            "(False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.drivers.tui.transport', 'CapturedPane'),
    ),
)
def _process_dataclass__ade3930683eba8d36619baca9e0a27352a14b9b4():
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
                ansi_screen=self.ansi_screen,
                plain_history_lines=self.plain_history_lines,
                cursor_row=self.cursor_row,
                cursor_col=self.cursor_col,
                in_alt_screen=self.in_alt_screen,
                title=self.title,
                dead=self.dead,
                exit_code=self.exit_code,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.ansi_screen == other.ansi_screen and
                self.plain_history_lines == other.plain_history_lines and
                self.cursor_row == other.cursor_row and
                self.cursor_col == other.cursor_col and
                self.in_alt_screen == other.in_alt_screen and
                self.title == other.title and
                self.dead == other.dead and
                self.exit_code == other.exit_code
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'ansi_screen',
            'plain_history_lines',
            'cursor_row',
            'cursor_col',
            'in_alt_screen',
            'title',
            'dead',
            'exit_code',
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
                self.ansi_screen,
                self.plain_history_lines,
                self.cursor_row,
                self.cursor_col,
                self.in_alt_screen,
                self.title,
                self.dead,
                self.exit_code,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            ansi_screen: __dataclass__init__fields__0__annotation,
            plain_history_lines: __dataclass__init__fields__1__annotation,
            cursor_row: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            cursor_col: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            in_alt_screen: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            title: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            dead: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
            exit_code: __dataclass__init__fields__7__annotation = __dataclass__init__fields__7__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'ansi_screen', ansi_screen)
            __dataclass__object_setattr(self, 'plain_history_lines', plain_history_lines)
            __dataclass__object_setattr(self, 'cursor_row', cursor_row)
            __dataclass__object_setattr(self, 'cursor_col', cursor_col)
            __dataclass__object_setattr(self, 'in_alt_screen', in_alt_screen)
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'dead', dead)
            __dataclass__object_setattr(self, 'exit_code', exit_code)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"ansi_screen={self.ansi_screen!r}")
            parts.append(f"plain_history_lines={self.plain_history_lines!r}")
            parts.append(f"cursor_row={self.cursor_row!r}")
            parts.append(f"cursor_col={self.cursor_col!r}")
            parts.append(f"in_alt_screen={self.in_alt_screen!r}")
            parts.append(f"title={self.title!r}")
            parts.append(f"dead={self.dead!r}")
            parts.append(f"exit_code={self.exit_code!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='73a691cf6ba6f9da9ca287a1c67dc381e1f35ba1',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('last_seq', True, True, None, True, True, False, None), 'instance', 'missing',"
            " None, False, False, False), (('sessions', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('presets', True, True, None, True, True, False, None), 'instance', 'miss"
            "ing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ("
            "(),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.hub.hub', 'HubSnapshot'),
    ),
)
def _process_dataclass__73a691cf6ba6f9da9ca287a1c67dc381e1f35ba1():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                last_seq=self.last_seq,
                sessions=self.sessions,
                presets=self.presets,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.last_seq == other.last_seq and
                self.sessions == other.sessions and
                self.presets == other.presets
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'last_seq',
            'sessions',
            'presets',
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
                self.last_seq,
                self.sessions,
                self.presets,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            last_seq: __dataclass__init__fields__0__annotation,
            sessions: __dataclass__init__fields__1__annotation,
            presets: __dataclass__init__fields__2__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'last_seq', last_seq)
            __dataclass__object_setattr(self, 'sessions', sessions)
            __dataclass__object_setattr(self, 'presets', presets)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"last_seq={self.last_seq!r}")
            parts.append(f"sessions={self.sessions!r}")
            parts.append(f"presets={self.presets!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='e86302f6fc7507fd7e38ac1df9457c175b15c886',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('store_dir', True, True, None, True, True, False, None), 'instance', 'value', "
            "None, False, False, False), (('max_event_log_entries', True, True, None, True, True, False, None), 'instan"
            "ce', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False"
            ", ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.hub.inject', 'HubConfig'),
    ),
)
def _process_dataclass__e86302f6fc7507fd7e38ac1df9457c175b15c886():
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
                store_dir=self.store_dir,
                max_event_log_entries=self.max_event_log_entries,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.store_dir == other.store_dir and
                self.max_event_log_entries == other.max_event_log_entries
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'store_dir',
            'max_event_log_entries',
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
                self.store_dir,
                self.max_event_log_entries,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            store_dir: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            max_event_log_entries: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'store_dir', store_dir)
            __dataclass__object_setattr(self, 'max_event_log_entries', max_event_log_entries)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"store_dir={self.store_dir!r}")
            parts.append(f"max_event_log_entries={self.max_event_log_entries!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='84e36ecf6bc9372f35338df722d0eeaa4595b54d',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('session_id', True, True, None, True, True, False, None), 'instance', 'missing"
            "', None, False, False, False), (('spec', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('created_at', True, True, None, True, True, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('removed', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), "
            "((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.hub.store', 'StoredSessionRecord'),
    ),
)
def _process_dataclass__84e36ecf6bc9372f35338df722d0eeaa4595b54d():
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
                session_id=self.session_id,
                spec=self.spec,
                created_at=self.created_at,
                removed=self.removed,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.session_id == other.session_id and
                self.spec == other.spec and
                self.created_at == other.created_at and
                self.removed == other.removed
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'session_id',
            'spec',
            'created_at',
            'removed',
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
                self.session_id,
                self.spec,
                self.created_at,
                self.removed,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            session_id: __dataclass__init__fields__0__annotation,
            spec: __dataclass__init__fields__1__annotation,
            created_at: __dataclass__init__fields__2__annotation,
            removed: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'session_id', session_id)
            __dataclass__object_setattr(self, 'spec', spec)
            __dataclass__object_setattr(self, 'created_at', created_at)
            __dataclass__object_setattr(self, 'removed', removed)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"session_id={self.session_id!r}")
            parts.append(f"spec={self.spec!r}")
            parts.append(f"created_at={self.created_at!r}")
            parts.append(f"removed={self.removed!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='9689722165ed2ac804478f77222b1ddeed564f84',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('hub', True, True, None, True, True, False, None), 'instance', 'value', None, "
            "False, False, False), (('server', True, True, None, True, True, False, None), 'instance', 'value', None, F"
            "alse, False, False), (('enable_web', True, True, None, True, True, False, None), 'instance', 'value', None"
            ", False, False, False), (('tui', True, True, None, True, True, False, None), 'instance', 'value', None, Fa"
            "lse, False, False), (('telegram', True, True, None, True, True, False, None), 'instance', 'value', None, F"
            "alse, False, False), (('summarize_model', True, True, None, True, True, False, None), 'instance', 'value',"
            " None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.inject', 'MuxAppConfig'),
    ),
)
def _process_dataclass__9689722165ed2ac804478f77222b1ddeed564f84():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                hub=self.hub,
                server=self.server,
                enable_web=self.enable_web,
                tui=self.tui,
                telegram=self.telegram,
                summarize_model=self.summarize_model,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.hub == other.hub and
                self.server == other.server and
                self.enable_web == other.enable_web and
                self.tui == other.tui and
                self.telegram == other.telegram and
                self.summarize_model == other.summarize_model
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'hub',
            'server',
            'enable_web',
            'tui',
            'telegram',
            'summarize_model',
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
                self.hub,
                self.server,
                self.enable_web,
                self.tui,
                self.telegram,
                self.summarize_model,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            hub: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            server: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            enable_web: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            tui: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            telegram: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            summarize_model: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'hub', hub)
            __dataclass__object_setattr(self, 'server', server)
            __dataclass__object_setattr(self, 'enable_web', enable_web)
            __dataclass__object_setattr(self, 'tui', tui)
            __dataclass__object_setattr(self, 'telegram', telegram)
            __dataclass__object_setattr(self, 'summarize_model', summarize_model)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"hub={self.hub!r}")
            parts.append(f"server={self.server!r}")
            parts.append(f"enable_web={self.enable_web!r}")
            parts.append(f"tui={self.tui!r}")
            parts.append(f"telegram={self.telegram!r}")
            parts.append(f"summarize_model={self.summarize_model!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='106f2976ecaed6bc5f51758b4f01c7bd1b5ad9fd',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('path', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('mtime', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('size', True, True, None, True, True, False, None), 'instance', 'missing', None"
            ", False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), "
            "(False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.logs.reader', 'LogFileInfo'),
    ),
)
def _process_dataclass__106f2976ecaed6bc5f51758b4f01c7bd1b5ad9fd():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                path=self.path,
                mtime=self.mtime,
                size=self.size,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.path == other.path and
                self.mtime == other.mtime and
                self.size == other.size
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'path',
            'mtime',
            'size',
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
                self.path,
                self.mtime,
                self.size,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            path: __dataclass__init__fields__0__annotation,
            mtime: __dataclass__init__fields__1__annotation,
            size: __dataclass__init__fields__2__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'path', path)
            __dataclass__object_setattr(self, 'mtime', mtime)
            __dataclass__object_setattr(self, 'size', size)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"path={self.path!r}")
            parts.append(f"mtime={self.mtime!r}")
            parts.append(f"size={self.size!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='0b339d1379ad99d4ac26b8a0671c7967f29c2a30',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('host', True, True, None, True, True, False, None), 'instance', 'value', None,"
            " False, False, False), (('port', True, True, None, True, True, False, None), 'instance', 'value', None, Fa"
            "lse, False, False), (('no_auth', True, True, None, True, True, False, None), 'instance', 'value', None, Fa"
            "lse, False, False), (('token', True, True, None, True, True, False, None), 'instance', 'value', None, Fals"
            "e, False, False), (('default_cwd', True, True, None, True, True, False, None), 'instance', 'value', None, "
            "False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (F"
            "alse,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.server.inject', 'ServerConfig'),
    ),
)
def _process_dataclass__0b339d1379ad99d4ac26b8a0671c7967f29c2a30():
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
                host=self.host,
                port=self.port,
                no_auth=self.no_auth,
                token=self.token,
                default_cwd=self.default_cwd,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.host == other.host and
                self.port == other.port and
                self.no_auth == other.no_auth and
                self.token == other.token and
                self.default_cwd == other.default_cwd
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'host',
            'port',
            'no_auth',
            'token',
            'default_cwd',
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
                self.host,
                self.port,
                self.no_auth,
                self.token,
                self.default_cwd,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            host: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            port: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            no_auth: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            token: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            default_cwd: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'host', host)
            __dataclass__object_setattr(self, 'port', port)
            __dataclass__object_setattr(self, 'no_auth', no_auth)
            __dataclass__object_setattr(self, 'token', token)
            __dataclass__object_setattr(self, 'default_cwd', default_cwd)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"host={self.host!r}")
            parts.append(f"port={self.port!r}")
            parts.append(f"no_auth={self.no_auth!r}")
            parts.append(f"token={self.token!r}")
            parts.append(f"default_cwd={self.default_cwd!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ba339cb20d4d16b815432749212ac7053346cd62',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('value', True, True, None, True, False, False, None), 'instance', 'missing', "
            "None, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.server.security', 'MuxAuthToken'),
    ),
)
def _process_dataclass__ba339cb20d4d16b815432749212ac7053346cd62():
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
                value=self.value,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.value == other.value
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'value',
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
                self.value,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            value: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'value', value)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"value={self.value!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='e1c11322846667bb76dee9afc05bfc5e834390f9',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('host', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('port', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.server.serving', 'MuxServerAddress'),
    ),
)
def _process_dataclass__e1c11322846667bb76dee9afc05bfc5e834390f9():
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
                host=self.host,
                port=self.port,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.host == other.host and
                self.port == other.port
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'host',
            'port',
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
                self.host,
                self.port,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            host: __dataclass__init__fields__0__annotation,
            port: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'host', host)
            __dataclass__object_setattr(self, 'port', port)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"host={self.host!r}")
            parts.append(f"port={self.port!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='69a133f017a94945562626dbab17136d752721d8',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('allowed_chat_ids', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('allowed_user_ids', True, True, None, True, True, False, None), 'inst"
            "ance', 'value', None, False, False, False), (('notify_chat_id', True, True, None, True, True, False, None)"
            ", 'instance', 'value', None, False, False, False), (('default_cwd', True, True, None, True, True, False, N"
            "one), 'instance', 'value', None, False, False, False), (('poll_timeout_s', True, True, None, True, True, F"
            "alse, None), 'instance', 'value', None, False, False, False), (('max_summary_chars', True, True, None, Tru"
            "e, True, False, None), 'instance', 'value', None, False, False, False), (('notify_on_turn_end', True, True"
            ", None, True, True, False, None), 'instance', 'value', None, False, False, False), (('notify_on_permission"
            "', True, True, None, True, True, False, None), 'instance', 'value', None, False, False, False), (('notify_"
            "on_error', True, True, None, True, True, False, None), 'instance', 'value', None, False, False, False)), F"
            "alse, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.bridge', 'TelegramBridgeConfig'),
    ),
)
def _process_dataclass__69a133f017a94945562626dbab17136d752721d8():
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
                allowed_chat_ids=self.allowed_chat_ids,
                allowed_user_ids=self.allowed_user_ids,
                notify_chat_id=self.notify_chat_id,
                default_cwd=self.default_cwd,
                poll_timeout_s=self.poll_timeout_s,
                max_summary_chars=self.max_summary_chars,
                notify_on_turn_end=self.notify_on_turn_end,
                notify_on_permission=self.notify_on_permission,
                notify_on_error=self.notify_on_error,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.allowed_chat_ids == other.allowed_chat_ids and
                self.allowed_user_ids == other.allowed_user_ids and
                self.notify_chat_id == other.notify_chat_id and
                self.default_cwd == other.default_cwd and
                self.poll_timeout_s == other.poll_timeout_s and
                self.max_summary_chars == other.max_summary_chars and
                self.notify_on_turn_end == other.notify_on_turn_end and
                self.notify_on_permission == other.notify_on_permission and
                self.notify_on_error == other.notify_on_error
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'allowed_chat_ids',
            'allowed_user_ids',
            'notify_chat_id',
            'default_cwd',
            'poll_timeout_s',
            'max_summary_chars',
            'notify_on_turn_end',
            'notify_on_permission',
            'notify_on_error',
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
                self.allowed_chat_ids,
                self.allowed_user_ids,
                self.notify_chat_id,
                self.default_cwd,
                self.poll_timeout_s,
                self.max_summary_chars,
                self.notify_on_turn_end,
                self.notify_on_permission,
                self.notify_on_error,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            allowed_chat_ids: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            allowed_user_ids: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            notify_chat_id: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            default_cwd: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            poll_timeout_s: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            max_summary_chars: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            notify_on_turn_end: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
            notify_on_permission: __dataclass__init__fields__7__annotation = __dataclass__init__fields__7__default,
            notify_on_error: __dataclass__init__fields__8__annotation = __dataclass__init__fields__8__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'allowed_chat_ids', allowed_chat_ids)
            __dataclass__object_setattr(self, 'allowed_user_ids', allowed_user_ids)
            __dataclass__object_setattr(self, 'notify_chat_id', notify_chat_id)
            __dataclass__object_setattr(self, 'default_cwd', default_cwd)
            __dataclass__object_setattr(self, 'poll_timeout_s', poll_timeout_s)
            __dataclass__object_setattr(self, 'max_summary_chars', max_summary_chars)
            __dataclass__object_setattr(self, 'notify_on_turn_end', notify_on_turn_end)
            __dataclass__object_setattr(self, 'notify_on_permission', notify_on_permission)
            __dataclass__object_setattr(self, 'notify_on_error', notify_on_error)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"allowed_chat_ids={self.allowed_chat_ids!r}")
            parts.append(f"allowed_user_ids={self.allowed_user_ids!r}")
            parts.append(f"notify_chat_id={self.notify_chat_id!r}")
            parts.append(f"default_cwd={self.default_cwd!r}")
            parts.append(f"poll_timeout_s={self.poll_timeout_s!r}")
            parts.append(f"max_summary_chars={self.max_summary_chars!r}")
            parts.append(f"notify_on_turn_end={self.notify_on_turn_end!r}")
            parts.append(f"notify_on_permission={self.notify_on_permission!r}")
            parts.append(f"notify_on_error={self.notify_on_error!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='64cfa5f2b2e0d1e945e6ae5acc907f51b6a38a1c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('session_id', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('session_name', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False), (('permission_id', True, True, None, True, False, False, None), '"
            "instance', 'missing', None, False, False, False), (('title', True, True, None, True, False, False, None), "
            "'instance', 'missing', None, False, False, False), (('option_id', True, True, None, True, False, False, No"
            "ne), 'instance', 'missing', None, False, False, False), (('label', True, True, None, True, False, False, N"
            "one), 'instance', 'missing', None, False, False, False), (('allow', True, True, None, True, False, False, "
            "None), 'instance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,"
            "), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.bridge', '_CallbackAction'),
    ),
)
def _process_dataclass__64cfa5f2b2e0d1e945e6ae5acc907f51b6a38a1c():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                session_id=self.session_id,
                session_name=self.session_name,
                permission_id=self.permission_id,
                title=self.title,
                option_id=self.option_id,
                label=self.label,
                allow=self.allow,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.session_id == other.session_id and
                self.session_name == other.session_name and
                self.permission_id == other.permission_id and
                self.title == other.title and
                self.option_id == other.option_id and
                self.label == other.label and
                self.allow == other.allow
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'session_id',
            'session_name',
            'permission_id',
            'title',
            'option_id',
            'label',
            'allow',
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
                self.session_id,
                self.session_name,
                self.permission_id,
                self.title,
                self.option_id,
                self.label,
                self.allow,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            session_id: __dataclass__init__fields__0__annotation,
            session_name: __dataclass__init__fields__1__annotation,
            permission_id: __dataclass__init__fields__2__annotation,
            title: __dataclass__init__fields__3__annotation,
            option_id: __dataclass__init__fields__4__annotation,
            label: __dataclass__init__fields__5__annotation,
            allow: __dataclass__init__fields__6__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'session_id', session_id)
            __dataclass__object_setattr(self, 'session_name', session_name)
            __dataclass__object_setattr(self, 'permission_id', permission_id)
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'option_id', option_id)
            __dataclass__object_setattr(self, 'label', label)
            __dataclass__object_setattr(self, 'allow', allow)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"session_id={self.session_id!r}")
            parts.append(f"session_name={self.session_name!r}")
            parts.append(f"permission_id={self.permission_id!r}")
            parts.append(f"title={self.title!r}")
            parts.append(f"option_id={self.option_id!r}")
            parts.append(f"label={self.label!r}")
            parts.append(f"allow={self.allow!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='619581cca858a36f2825e6676495433fa9ec3b81',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('message_id', True, True, None, True, True, False, None), 'instance', 'missing"
            "', None, False, False, False), (('chat_id', True, True, None, True, True, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('text', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('parse_mode', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('reply_to_message_id', True, True, None, True, True, False, None), 'i"
            "nstance', 'value', None, False, False, False), (('reply_markup', True, True, None, True, True, False, None"
            "), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (Fa"
            "lse, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.client', 'SentTelegramMessage'),
    ),
)
def _process_dataclass__619581cca858a36f2825e6676495433fa9ec3b81():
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
                message_id=self.message_id,
                chat_id=self.chat_id,
                text=self.text,
                parse_mode=self.parse_mode,
                reply_to_message_id=self.reply_to_message_id,
                reply_markup=self.reply_markup,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.message_id == other.message_id and
                self.chat_id == other.chat_id and
                self.text == other.text and
                self.parse_mode == other.parse_mode and
                self.reply_to_message_id == other.reply_to_message_id and
                self.reply_markup == other.reply_markup
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'message_id',
            'chat_id',
            'text',
            'parse_mode',
            'reply_to_message_id',
            'reply_markup',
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
                self.message_id,
                self.chat_id,
                self.text,
                self.parse_mode,
                self.reply_to_message_id,
                self.reply_markup,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            message_id: __dataclass__init__fields__0__annotation,
            chat_id: __dataclass__init__fields__1__annotation,
            text: __dataclass__init__fields__2__annotation,
            parse_mode: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            reply_to_message_id: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            reply_markup: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'message_id', message_id)
            __dataclass__object_setattr(self, 'chat_id', chat_id)
            __dataclass__object_setattr(self, 'text', text)
            __dataclass__object_setattr(self, 'parse_mode', parse_mode)
            __dataclass__object_setattr(self, 'reply_to_message_id', reply_to_message_id)
            __dataclass__object_setattr(self, 'reply_markup', reply_markup)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"message_id={self.message_id!r}")
            parts.append(f"chat_id={self.chat_id!r}")
            parts.append(f"text={self.text!r}")
            parts.append(f"parse_mode={self.parse_mode!r}")
            parts.append(f"reply_to_message_id={self.reply_to_message_id!r}")
            parts.append(f"reply_markup={self.reply_markup!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='2183fd4a47b22def3e53afd25691a11159c33a4e',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('bot_token', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('bridge', True, True, None, True, True, False, None), 'instance', 'value',"
            " None, False, False, False), (('base_url', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),)"
            ", (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.inject', 'TelegramConfig'),
    ),
)
def _process_dataclass__2183fd4a47b22def3e53afd25691a11159c33a4e():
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
                bot_token=self.bot_token,
                bridge=self.bridge,
                base_url=self.base_url,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.bot_token == other.bot_token and
                self.bridge == other.bridge and
                self.base_url == other.base_url
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'bot_token',
            'bridge',
            'base_url',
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
                self.bot_token,
                self.bridge,
                self.base_url,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            bot_token: __dataclass__init__fields__0__annotation,
            bridge: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            base_url: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'bot_token', bot_token)
            __dataclass__object_setattr(self, 'bridge', bridge)
            __dataclass__object_setattr(self, 'base_url', base_url)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"bot_token={self.bot_token!r}")
            parts.append(f"bridge={self.bridge!r}")
            parts.append(f"base_url={self.base_url!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='b11983dbd530be37b0bf5261bafb562efcedd5d1',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('command', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('description', True, True, None, True, True, False, None), 'instance', 'miss"
            "ing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ("
            "(),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgBotCommand'),
    ),
)
def _process_dataclass__b11983dbd530be37b0bf5261bafb562efcedd5d1():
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
                command=self.command,
                description=self.description,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.command == other.command and
                self.description == other.description
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'command',
            'description',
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
                self.command,
                self.description,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            command: __dataclass__init__fields__0__annotation,
            description: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'command', command)
            __dataclass__object_setattr(self, 'description', description)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"command={self.command!r}")
            parts.append(f"description={self.description!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='db099116f57322fe79f00238c3dc679f0ab4f22c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('id', True, True, None, True, True, False, None), 'instance', 'missing', None,"
            " False, False, False), (('from_user', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('data', True, True, None, True, True, False, None), 'instance', 'value', None"
            ", False, False, False), (('message', True, True, None, True, True, False, None), 'instance', 'value', None"
            ", False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), "
            "(False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgCallbackQuery'),
    ),
)
def _process_dataclass__db099116f57322fe79f00238c3dc679f0ab4f22c():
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
                id=self.id,
                from_user=self.from_user,
                data=self.data,
                message=self.message,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.id == other.id and
                self.from_user == other.from_user and
                self.data == other.data and
                self.message == other.message
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'id',
            'from_user',
            'data',
            'message',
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
                self.id,
                self.from_user,
                self.data,
                self.message,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            id: __dataclass__init__fields__0__annotation,
            from_user: __dataclass__init__fields__1__annotation,
            data: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            message: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'id', id)
            __dataclass__object_setattr(self, 'from_user', from_user)
            __dataclass__object_setattr(self, 'data', data)
            __dataclass__object_setattr(self, 'message', message)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"id={self.id!r}")
            parts.append(f"from_user={self.from_user!r}")
            parts.append(f"data={self.data!r}")
            parts.append(f"message={self.message!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='967f8d5976b8cd59695c58e59fc027fa5b6a5ea8',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('id', True, True, None, True, True, False, None), 'instance', 'missing', None,"
            " False, False, False), (('type', True, True, None, True, True, False, None), 'instance', 'value', None, Fa"
            "lse, False, False), (('title', True, True, None, True, True, False, None), 'instance', 'value', None, Fals"
            "e, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (False"
            ",)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgChat'),
    ),
)
def _process_dataclass__967f8d5976b8cd59695c58e59fc027fa5b6a5ea8():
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
                id=self.id,
                type=self.type,
                title=self.title,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.id == other.id and
                self.type == other.type and
                self.title == other.title
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'id',
            'type',
            'title',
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
                self.id,
                self.type,
                self.title,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            id: __dataclass__init__fields__0__annotation,
            type: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            title: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'id', id)
            __dataclass__object_setattr(self, 'type', type)
            __dataclass__object_setattr(self, 'title', title)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"id={self.id!r}")
            parts.append(f"type={self.type!r}")
            parts.append(f"title={self.title!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='31ba33e59f63cee52d1da16390f3f32d817db5a1',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('text', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('callback_data', True, True, None, True, True, False, None), 'instance', 'missi"
            "ng', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), (("
            "),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgInlineKeyboardButton'),
    ),
)
def _process_dataclass__31ba33e59f63cee52d1da16390f3f32d817db5a1():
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
                text=self.text,
                callback_data=self.callback_data,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.text == other.text and
                self.callback_data == other.callback_data
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'text',
            'callback_data',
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
                self.text,
                self.callback_data,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            text: __dataclass__init__fields__0__annotation,
            callback_data: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'text', text)
            __dataclass__object_setattr(self, 'callback_data', callback_data)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"text={self.text!r}")
            parts.append(f"callback_data={self.callback_data!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='96b812e4927bd43f1ae05ec12ab860b0d5cc9f73',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('inline_keyboard', True, True, None, True, True, False, None), 'instance', 'mi"
            "ssing', None, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ())"
            ", ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgInlineKeyboardMarkup'),
    ),
)
def _process_dataclass__96b812e4927bd43f1ae05ec12ab860b0d5cc9f73():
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
                inline_keyboard=self.inline_keyboard,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.inline_keyboard == other.inline_keyboard
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'inline_keyboard',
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
                self.inline_keyboard,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            inline_keyboard: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'inline_keyboard', inline_keyboard)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"inline_keyboard={self.inline_keyboard!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='1bee9eeebf8fd7327b204bf119e752b5ffad35c1',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('message_id', True, True, None, True, True, False, None), 'instance', 'missing"
            "', None, False, False, False), (('chat', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('from_user', True, True, None, True, True, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('text', True, True, None, True, True, False, None), 'instance', 'value',"
            " None, False, False, False), (('reply_to_message_id', True, True, None, True, True, False, None), 'instanc"
            "e', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False,"
            " ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgMessage'),
    ),
)
def _process_dataclass__1bee9eeebf8fd7327b204bf119e752b5ffad35c1():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                message_id=self.message_id,
                chat=self.chat,
                from_user=self.from_user,
                text=self.text,
                reply_to_message_id=self.reply_to_message_id,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.message_id == other.message_id and
                self.chat == other.chat and
                self.from_user == other.from_user and
                self.text == other.text and
                self.reply_to_message_id == other.reply_to_message_id
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'message_id',
            'chat',
            'from_user',
            'text',
            'reply_to_message_id',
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
                self.message_id,
                self.chat,
                self.from_user,
                self.text,
                self.reply_to_message_id,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            message_id: __dataclass__init__fields__0__annotation,
            chat: __dataclass__init__fields__1__annotation,
            from_user: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            text: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            reply_to_message_id: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'message_id', message_id)
            __dataclass__object_setattr(self, 'chat', chat)
            __dataclass__object_setattr(self, 'from_user', from_user)
            __dataclass__object_setattr(self, 'text', text)
            __dataclass__object_setattr(self, 'reply_to_message_id', reply_to_message_id)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"message_id={self.message_id!r}")
            parts.append(f"chat={self.chat!r}")
            parts.append(f"from_user={self.from_user!r}")
            parts.append(f"text={self.text!r}")
            parts.append(f"reply_to_message_id={self.reply_to_message_id!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='b6ac9aba1919f7899ae263218e13f90eb3be5eb3',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('update_id', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('message', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False), (('callback_query', True, True, None, True, True, False, None), 'instance', "
            "'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ())"
            ", ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgUpdate'),
    ),
)
def _process_dataclass__b6ac9aba1919f7899ae263218e13f90eb3be5eb3():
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
                update_id=self.update_id,
                message=self.message,
                callback_query=self.callback_query,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.update_id == other.update_id and
                self.message == other.message and
                self.callback_query == other.callback_query
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'update_id',
            'message',
            'callback_query',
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
                self.update_id,
                self.message,
                self.callback_query,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            update_id: __dataclass__init__fields__0__annotation,
            message: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            callback_query: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'update_id', update_id)
            __dataclass__object_setattr(self, 'message', message)
            __dataclass__object_setattr(self, 'callback_query', callback_query)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"update_id={self.update_id!r}")
            parts.append(f"message={self.message!r}")
            parts.append(f"callback_query={self.callback_query!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='b04aee541d3a8cb358f221785e8e17007eba148d',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('id', True, True, None, True, True, False, None), 'instance', 'missing', None,"
            " False, False, False), (('username', True, True, None, True, True, False, None), 'instance', 'value', None"
            ", False, False, False), (('first_name', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False), (('is_bot', True, True, None, True, True, False, None), 'instance', 'value', No"
            "ne, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ()"
            ", (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.telegram.protocol', 'TgUser'),
    ),
)
def _process_dataclass__b04aee541d3a8cb358f221785e8e17007eba148d():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                id=self.id,
                username=self.username,
                first_name=self.first_name,
                is_bot=self.is_bot,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.id == other.id and
                self.username == other.username and
                self.first_name == other.first_name and
                self.is_bot == other.is_bot
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'id',
            'username',
            'first_name',
            'is_bot',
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
                self.id,
                self.username,
                self.first_name,
                self.is_bot,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            id: __dataclass__init__fields__0__annotation,
            username: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            first_name: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            is_bot: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'id', id)
            __dataclass__object_setattr(self, 'username', username)
            __dataclass__object_setattr(self, 'first_name', first_name)
            __dataclass__object_setattr(self, 'is_bot', is_bot)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"id={self.id!r}")
            parts.append(f"username={self.username!r}")
            parts.append(f"first_name={self.first_name!r}")
            parts.append(f"is_bot={self.is_bot!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='632095b7c251d510f74cb4086f6ce561f200141e',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('char', True, True, None, True, False, False, None), 'instance', 'value', Non"
            "e, False, False, False), (('width', True, True, None, True, False, False, None), 'instance', 'value', None"
            ", False, False, False), (('fg', True, True, None, True, False, False, None), 'instance', 'value', None, Fa"
            "lse, False, False), (('bg', True, True, None, True, False, False, None), 'instance', 'value', None, False,"
            " False, False), (('bold', True, True, None, True, False, False, None), 'instance', 'value', None, False, F"
            "alse, False), (('dim', True, True, None, True, False, False, None), 'instance', 'value', None, False, Fals"
            "e, False), (('italic', True, True, None, True, False, False, None), 'instance', 'value', None, False, Fals"
            "e, False), (('underline', True, True, None, True, False, False, None), 'instance', 'value', None, False, F"
            "alse, False), (('blink', True, True, None, True, False, False, None), 'instance', 'value', None, False, Fa"
            "lse, False), (('reverse', True, True, None, True, False, False, None), 'instance', 'value', None, False, F"
            "alse, False), (('strike', True, True, None, True, False, False, None), 'instance', 'value', None, False, F"
            "alse, False), (('hidden', True, True, None, True, False, False, None), 'instance', 'value', None, False, F"
            "alse, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.term.emulator', 'TermCell'),
    ),
)
def _process_dataclass__632095b7c251d510f74cb4086f6ce561f200141e():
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
                char=self.char,
                width=self.width,
                fg=self.fg,
                bg=self.bg,
                bold=self.bold,
                dim=self.dim,
                italic=self.italic,
                underline=self.underline,
                blink=self.blink,
                reverse=self.reverse,
                strike=self.strike,
                hidden=self.hidden,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.char == other.char and
                self.width == other.width and
                self.fg == other.fg and
                self.bg == other.bg and
                self.bold == other.bold and
                self.dim == other.dim and
                self.italic == other.italic and
                self.underline == other.underline and
                self.blink == other.blink and
                self.reverse == other.reverse and
                self.strike == other.strike and
                self.hidden == other.hidden
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'char',
            'width',
            'fg',
            'bg',
            'bold',
            'dim',
            'italic',
            'underline',
            'blink',
            'reverse',
            'strike',
            'hidden',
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
                self.char,
                self.width,
                self.fg,
                self.bg,
                self.bold,
                self.dim,
                self.italic,
                self.underline,
                self.blink,
                self.reverse,
                self.strike,
                self.hidden,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            char: __dataclass__init__fields__00__annotation = __dataclass__init__fields__00__default,
            width: __dataclass__init__fields__01__annotation = __dataclass__init__fields__01__default,
            fg: __dataclass__init__fields__02__annotation = __dataclass__init__fields__02__default,
            bg: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            bold: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            dim: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            italic: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            underline: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            blink: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            reverse: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            strike: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            hidden: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'char', char)
            __dataclass__object_setattr(self, 'width', width)
            __dataclass__object_setattr(self, 'fg', fg)
            __dataclass__object_setattr(self, 'bg', bg)
            __dataclass__object_setattr(self, 'bold', bold)
            __dataclass__object_setattr(self, 'dim', dim)
            __dataclass__object_setattr(self, 'italic', italic)
            __dataclass__object_setattr(self, 'underline', underline)
            __dataclass__object_setattr(self, 'blink', blink)
            __dataclass__object_setattr(self, 'reverse', reverse)
            __dataclass__object_setattr(self, 'strike', strike)
            __dataclass__object_setattr(self, 'hidden', hidden)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"char={self.char!r}")
            parts.append(f"width={self.width!r}")
            parts.append(f"fg={self.fg!r}")
            parts.append(f"bg={self.bg!r}")
            parts.append(f"bold={self.bold!r}")
            parts.append(f"dim={self.dim!r}")
            parts.append(f"italic={self.italic!r}")
            parts.append(f"underline={self.underline!r}")
            parts.append(f"blink={self.blink!r}")
            parts.append(f"reverse={self.reverse!r}")
            parts.append(f"strike={self.strike!r}")
            parts.append(f"hidden={self.hidden!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='5ac0fdd4b3ad45d5869e96502cb3e0ef3afa7f4e',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('row', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('col', True, True, None, True, False, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('attrs', True, True, None, True, False, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('wrap_pending', True, True, None, True, False, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('origin_mode', True, True, None, True, False, False, None), 'instance'"
            ", 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False,"
            " ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.term.emulator', '_SavedCursor'),
    ),
)
def _process_dataclass__5ac0fdd4b3ad45d5869e96502cb3e0ef3afa7f4e():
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
                row=self.row,
                col=self.col,
                attrs=self.attrs,
                wrap_pending=self.wrap_pending,
                origin_mode=self.origin_mode,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.row == other.row and
                self.col == other.col and
                self.attrs == other.attrs and
                self.wrap_pending == other.wrap_pending and
                self.origin_mode == other.origin_mode
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'row',
            'col',
            'attrs',
            'wrap_pending',
            'origin_mode',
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
                self.row,
                self.col,
                self.attrs,
                self.wrap_pending,
                self.origin_mode,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            row: __dataclass__init__fields__0__annotation,
            col: __dataclass__init__fields__1__annotation,
            attrs: __dataclass__init__fields__2__annotation,
            wrap_pending: __dataclass__init__fields__3__annotation,
            origin_mode: __dataclass__init__fields__4__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'row', row)
            __dataclass__object_setattr(self, 'col', col)
            __dataclass__object_setattr(self, 'attrs', attrs)
            __dataclass__object_setattr(self, 'wrap_pending', wrap_pending)
            __dataclass__object_setattr(self, 'origin_mode', origin_mode)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"row={self.row!r}")
            parts.append(f"col={self.col!r}")
            parts.append(f"attrs={self.attrs!r}")
            parts.append(f"wrap_pending={self.wrap_pending!r}")
            parts.append(f"origin_mode={self.origin_mode!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='4a3d3e8a9df1ffe044e35e86970f02422bc7aa5e',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), ((('grid', True, True, None, True, False, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('cursor_row', True, True, None, True, False, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('cursor_col', True, True, None, True, False, False, None), 'instance', "
            "'missing', None, False, False, False), (('wrap_pending', True, True, None, True, False, False, None), 'ins"
            "tance', 'missing', None, False, False, False), (('scroll_top', True, True, None, True, False, False, None)"
            ", 'instance', 'missing', None, False, False, False), (('scroll_bottom', True, True, None, True, False, Fal"
            "se, None), 'instance', 'missing', None, False, False, False), (('origin_mode', True, True, None, True, Fal"
            "se, False, None), 'instance', 'missing', None, False, False, False)), False, 0, ()), ((False,), (False,), "
            "(), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.term.emulator', '_SavedMainScreen'),
    ),
)
def _process_dataclass__4a3d3e8a9df1ffe044e35e86970f02422bc7aa5e():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                grid=self.grid,
                cursor_row=self.cursor_row,
                cursor_col=self.cursor_col,
                wrap_pending=self.wrap_pending,
                scroll_top=self.scroll_top,
                scroll_bottom=self.scroll_bottom,
                origin_mode=self.origin_mode,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.grid == other.grid and
                self.cursor_row == other.cursor_row and
                self.cursor_col == other.cursor_col and
                self.wrap_pending == other.wrap_pending and
                self.scroll_top == other.scroll_top and
                self.scroll_bottom == other.scroll_bottom and
                self.origin_mode == other.origin_mode
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'grid',
            'cursor_row',
            'cursor_col',
            'wrap_pending',
            'scroll_top',
            'scroll_bottom',
            'origin_mode',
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
                self.grid,
                self.cursor_row,
                self.cursor_col,
                self.wrap_pending,
                self.scroll_top,
                self.scroll_bottom,
                self.origin_mode,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            grid: __dataclass__init__fields__0__annotation,
            cursor_row: __dataclass__init__fields__1__annotation,
            cursor_col: __dataclass__init__fields__2__annotation,
            wrap_pending: __dataclass__init__fields__3__annotation,
            scroll_top: __dataclass__init__fields__4__annotation,
            scroll_bottom: __dataclass__init__fields__5__annotation,
            origin_mode: __dataclass__init__fields__6__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'grid', grid)
            __dataclass__object_setattr(self, 'cursor_row', cursor_row)
            __dataclass__object_setattr(self, 'cursor_col', cursor_col)
            __dataclass__object_setattr(self, 'wrap_pending', wrap_pending)
            __dataclass__object_setattr(self, 'scroll_top', scroll_top)
            __dataclass__object_setattr(self, 'scroll_bottom', scroll_bottom)
            __dataclass__object_setattr(self, 'origin_mode', origin_mode)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"grid={self.grid!r}")
            parts.append(f"cursor_row={self.cursor_row!r}")
            parts.append(f"cursor_col={self.cursor_col!r}")
            parts.append(f"wrap_pending={self.wrap_pending!r}")
            parts.append(f"scroll_top={self.scroll_top!r}")
            parts.append(f"scroll_bottom={self.scroll_bottom!r}")
            parts.append(f"origin_mode={self.origin_mode!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='cddc7ab136c2a7bdbada59a8ee784f41c2b99527',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('attach_url', True, True, None, True, True, False, None), 'instance', 'value',"
            " None, False, False, False), (('attach_token', True, True, None, True, True, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('default_cwd', True, True, None, True, True, False, None), 'instance',"
            " 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()"
            "), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.tui.inject', 'TuiConfig'),
    ),
)
def _process_dataclass__cddc7ab136c2a7bdbada59a8ee784f41c2b99527():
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
                attach_url=self.attach_url,
                attach_token=self.attach_token,
                default_cwd=self.default_cwd,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.attach_url == other.attach_url and
                self.attach_token == other.attach_token and
                self.default_cwd == other.default_cwd
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'attach_url',
            'attach_token',
            'default_cwd',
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
                self.attach_url,
                self.attach_token,
                self.default_cwd,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            attach_url: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            attach_token: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            default_cwd: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'attach_url', attach_url)
            __dataclass__object_setattr(self, 'attach_token', attach_token)
            __dataclass__object_setattr(self, 'default_cwd', default_cwd)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"attach_url={self.attach_url!r}")
            parts.append(f"attach_token={self.attach_token!r}")
            parts.append(f"default_cwd={self.default_cwd!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='c113ecb0ff991a845e489395faad31c52c559008',
    spec_keys=(
        (
            "(((True, True, True, False, False, False, True, False, False, False, False, False, False, False, False, Fa"
            "lse, False, False, False), ((('summary', True, True, None, True, False, False, None), 'instance', 'missing"
            "', None, False, False, False), (('items', True, True, None, True, False, False, None), 'instance', 'factor"
            "y', None, False, False, False), (('item_indices', True, True, None, True, False, False, None), 'instance',"
            " 'factory', None, False, False, False), (('screen', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('loaded', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('unread', True, True, None, True, False, False, None), 'instance"
            "', 'value', None, False, False, False), (('scroll_from_bottom', True, True, None, True, False, False, None"
            "), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (Fa"
            "lse, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.tui.state', 'TuiSessionRecord'),
    ),
)
def _process_dataclass__c113ecb0ff991a845e489395faad31c52c559008():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default_factory = __dataclass__spec.fields[1].default.must().fn
        __dataclass__init__fields__2__annotation = __dataclass__spec.fields[2].annotation
        __dataclass__init__fields__2__default_factory = __dataclass__spec.fields[2].default.must().fn
        __dataclass__init__fields__3__annotation = __dataclass__spec.fields[3].annotation
        __dataclass__init__fields__3__default = __dataclass__spec.fields[3].default.must()
        __dataclass__init__fields__4__annotation = __dataclass__spec.fields[4].annotation
        __dataclass__init__fields__4__default = __dataclass__spec.fields[4].default.must()
        __dataclass__init__fields__5__annotation = __dataclass__spec.fields[5].annotation
        __dataclass__init__fields__5__default = __dataclass__spec.fields[5].default.must()
        __dataclass__init__fields__6__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__6__default = __dataclass__spec.fields[6].default.must()
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                summary=self.summary,
                items=self.items,
                item_indices=self.item_indices,
                screen=self.screen,
                loaded=self.loaded,
                unread=self.unread,
                scroll_from_bottom=self.scroll_from_bottom,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.summary == other.summary and
                self.items == other.items and
                self.item_indices == other.item_indices and
                self.screen == other.screen and
                self.loaded == other.loaded and
                self.unread == other.unread and
                self.scroll_from_bottom == other.scroll_from_bottom
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass__set_cls_attr(__class__, '__hash__', None, 'replace')

        def __init__(
            self,
            summary: __dataclass__init__fields__0__annotation,
            items: __dataclass__init__fields__1__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            item_indices: __dataclass__init__fields__2__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            screen: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            loaded: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            unread: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            scroll_from_bottom: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
        ) -> __dataclass__None:
            if items is __dataclass__HAS_DEFAULT_FACTORY:
                items = __dataclass__init__fields__1__default_factory()
            if item_indices is __dataclass__HAS_DEFAULT_FACTORY:
                item_indices = __dataclass__init__fields__2__default_factory()
            self.summary = summary
            self.items = items
            self.item_indices = item_indices
            self.screen = screen
            self.loaded = loaded
            self.unread = unread
            self.scroll_from_bottom = scroll_from_bottom

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"summary={self.summary!r}")
            parts.append(f"items={self.items!r}")
            parts.append(f"item_indices={self.item_indices!r}")
            parts.append(f"screen={self.screen!r}")
            parts.append(f"loaded={self.loaded!r}")
            parts.append(f"unread={self.unread!r}")
            parts.append(f"scroll_from_bottom={self.scroll_from_bottom!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='523fc40f0245d1637c90282e0fcc9addc54a8067',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('text', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'AssistantDeltaMuxEvent'),
        ('omllm.mux.types.events', 'ThoughtDeltaMuxEvent'),
    ),
)
def _process_dataclass__523fc40f0245d1637c90282e0fcc9addc54a8067():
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
                item_id=self.item_id,
                text=self.text,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id and
                self.text == other.text
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
            'text',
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
                self.item_id,
                self.text,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__0__annotation,
            text: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)
            __dataclass__object_setattr(self, 'text', text)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            parts.append(f"text={self.text!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='d3c8e9028a355c8a4f9d27db71bdd91481695b22',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('text', True, True, None, True, True, False, None), 'instance', 'value', Non"
            "e, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (),"
            " (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'AssistantEndMuxEvent'),
    ),
)
def _process_dataclass__d3c8e9028a355c8a4f9d27db71bdd91481695b22():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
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
                item_id=self.item_id,
                text=self.text,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id and
                self.text == other.text
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
            'text',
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
                self.item_id,
                self.text,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__0__annotation,
            text: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)
            __dataclass__object_setattr(self, 'text', text)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            parts.append(f"text={self.text!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a652d577f3c8e91ec9a57d21b3ea66c4e7375fc8',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'AssistantStartMuxEvent'),
    ),
)
def _process_dataclass__a652d577f3c8e91ec9a57d21b3ea66c4e7375fc8():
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
                item_id=self.item_id,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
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
                self.item_id,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='2e9c2c8314bdc172df0c232bdc5c95c17700fd22',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, False, False, False, False, False, False, False, False, Fal"
            "se, False, False, False), (), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), (), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), "
            "(), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'MuxEvent'),
        ('omllm.mux.types.events', 'SessionRemovedMuxEvent'),
        ('omllm.mux.types.events', 'ShutdownMuxEvent'),
        ('omllm.mux.types.specs', 'DriverConfig'),
        ('omllm.mux.types.specs', 'ExecutionTarget'),
        ('omllm.mux.types.specs', 'LocalExecutionTarget'),
    ),
)
def _process_dataclass__2e9c2c8314bdc172df0c232bdc5c95c17700fd22():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__()  # noqa

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return True

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        def __setattr__(self, name, value):
            if (
                type(self) is __class__
            ):
                raise __dataclass__FrozenInstanceError(f"cannot assign to field {name!r}")
            super(__class__, self).__setattr__(name, value)

        __dataclass__set_cls_attr(__class__, '__setattr__', __setattr__, 'raise', set_qualname=True)

        def __delattr__(self, name):
            if (
                type(self) is __class__
            ):
                raise __dataclass__FrozenInstanceError(f"cannot delete field {name!r}")
            super(__class__, self).__delattr__(name)

        __dataclass__set_cls_attr(__class__, '__delattr__', __delattr__, 'raise', set_qualname=True)

        def __hash__(self):
            return hash(())

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
        ) -> __dataclass__None:
            pass

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            return f"{self.__class__.__qualname__}()"

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='8b8ecea080c9c049df43890d5cd1550a1079f7e8',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('seq', True, True, None, True, True, False, None), 'instance', 'missing', None"
            ", False, False, False), (('ts', True, True, None, True, True, False, None), 'instance', 'missing', None, F"
            "alse, False, False), (('session_id', True, True, None, True, True, False, None), 'instance', 'value', None"
            ", False, False, False), (('event', True, True, None, True, True, False, None), 'instance', 'missing', None"
            ", False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), "
            "(False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'MuxEventEnvelope'),
    ),
)
def _process_dataclass__8b8ecea080c9c049df43890d5cd1550a1079f7e8():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                seq=self.seq,
                ts=self.ts,
                session_id=self.session_id,
                event=self.event,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.seq == other.seq and
                self.ts == other.ts and
                self.session_id == other.session_id and
                self.event == other.event
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'seq',
            'ts',
            'session_id',
            'event',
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
                self.seq,
                self.ts,
                self.session_id,
                self.event,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            seq: __dataclass__init__fields__0__annotation,
            ts: __dataclass__init__fields__1__annotation,
            session_id: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            event: __dataclass__init__fields__3__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'seq', seq)
            __dataclass__object_setattr(self, 'ts', ts)
            __dataclass__object_setattr(self, 'session_id', session_id)
            __dataclass__object_setattr(self, 'event', event)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"seq={self.seq!r}")
            parts.append(f"ts={self.ts!r}")
            parts.append(f"session_id={self.session_id!r}")
            parts.append(f"event={self.event!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='76f4d59be9c29429b1fa78feb6c73dabad333873',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('level', True, True, None, True, True, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('text', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (),"
            " (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'NoticeMuxEvent'),
    ),
)
def _process_dataclass__76f4d59be9c29429b1fa78feb6c73dabad333873():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                item_id=self.item_id,
                level=self.level,
                text=self.text,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id and
                self.level == other.level and
                self.text == other.text
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
            'level',
            'text',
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
                self.item_id,
                self.level,
                self.text,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__0__annotation,
            level: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            text: __dataclass__init__fields__2__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)
            __dataclass__object_setattr(self, 'level', level)
            __dataclass__object_setattr(self, 'text', text)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            parts.append(f"level={self.level!r}")
            parts.append(f"text={self.text!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='0365e2c41ad05e8a395fffef8035d75847d43e0f',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('request', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),)"
            ", (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'PermissionRequestedMuxEvent'),
    ),
)
def _process_dataclass__0365e2c41ad05e8a395fffef8035d75847d43e0f():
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
                item_id=self.item_id,
                request=self.request,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id and
                self.request == other.request
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
            'request',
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
                self.item_id,
                self.request,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__0__annotation,
            request: __dataclass__init__fields__1__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)
            __dataclass__object_setattr(self, 'request', request)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            parts.append(f"request={self.request!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='cebaa938f3f2b2f830c54dedd9172dac3b7724b6',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('permission_id', True, True, None, True, True, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('option_id', True, True, None, True, True, False, None), 'instance', '"
            "value', None, False, False, False), (('allow', True, True, None, True, True, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('source', True, True, None, True, True, False, None), 'instance', 'val"
            "ue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), (("
            "),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'PermissionResolvedMuxEvent'),
    ),
)
def _process_dataclass__cebaa938f3f2b2f830c54dedd9172dac3b7724b6():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                permission_id=self.permission_id,
                option_id=self.option_id,
                allow=self.allow,
                source=self.source,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.permission_id == other.permission_id and
                self.option_id == other.option_id and
                self.allow == other.allow and
                self.source == other.source
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'permission_id',
            'option_id',
            'allow',
            'source',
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
                self.permission_id,
                self.option_id,
                self.allow,
                self.source,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            permission_id: __dataclass__init__fields__0__annotation,
            option_id: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            allow: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            source: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'permission_id', permission_id)
            __dataclass__object_setattr(self, 'option_id', option_id)
            __dataclass__object_setattr(self, 'allow', allow)
            __dataclass__object_setattr(self, 'source', source)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"permission_id={self.permission_id!r}")
            parts.append(f"option_id={self.option_id!r}")
            parts.append(f"allow={self.allow!r}")
            parts.append(f"source={self.source!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='39adf8edd4b516052384820038866db90abbadc5',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('steps', True, True, None, True, True, False, None), 'instance', 'missing', No"
            "ne, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'PlanUpdateMuxEvent'),
    ),
)
def _process_dataclass__39adf8edd4b516052384820038866db90abbadc5():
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
                steps=self.steps,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.steps == other.steps
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'steps',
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
                self.steps,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            steps: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'steps', steps)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"steps={self.steps!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a5526aa791a0595f604421de56b23967f5408943',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('screen', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), "
            "(), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'ScreenUpdatedMuxEvent'),
    ),
)
def _process_dataclass__a5526aa791a0595f604421de56b23967f5408943():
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
                screen=self.screen,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.screen == other.screen
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'screen',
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
                self.screen,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            screen: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'screen', screen)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"screen={self.screen!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='e838d59debcaae2565a36049dbcc4742027e532e',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('summary', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'SessionCreatedMuxEvent'),
    ),
)
def _process_dataclass__e838d59debcaae2565a36049dbcc4742027e532e():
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
                summary=self.summary,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.summary == other.summary
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'summary',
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
                self.summary,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            summary: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'summary', summary)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"summary={self.summary!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='d01255f76d6cb531abd5895fd0cb022d816f0ba0',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('state', True, True, None, True, True, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('previous_state', True, True, None, True, True, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('error', True, True, None, True, True, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('attach_command', True, True, None, True, True, False, None), 'instance"
            "', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, "
            "()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'SessionStateMuxEvent'),
    ),
)
def _process_dataclass__d01255f76d6cb531abd5895fd0cb022d816f0ba0():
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
                state=self.state,
                previous_state=self.previous_state,
                error=self.error,
                attach_command=self.attach_command,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.state == other.state and
                self.previous_state == other.previous_state and
                self.error == other.error and
                self.attach_command == other.attach_command
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'state',
            'previous_state',
            'error',
            'attach_command',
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
                self.state,
                self.previous_state,
                self.error,
                self.attach_command,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            state: __dataclass__init__fields__0__annotation,
            previous_state: __dataclass__init__fields__1__annotation,
            error: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            attach_command: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'state', state)
            __dataclass__object_setattr(self, 'previous_state', previous_state)
            __dataclass__object_setattr(self, 'error', error)
            __dataclass__object_setattr(self, 'attach_command', attach_command)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"state={self.state!r}")
            parts.append(f"previous_state={self.previous_state!r}")
            parts.append(f"error={self.error!r}")
            parts.append(f"attach_command={self.attach_command!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='361cfefbd0c6c336bb0cff3c2ef87907239f0152',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('tool_call_id', True, True, None, True, True, False, None), 'instance', 'mis"
            "sing', None, False, False, False), (('name', True, True, None, True, True, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('title', True, True, None, True, True, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('kind', True, True, None, True, True, False, None), 'instance', 'value"
            "', None, False, False, False), (('status', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False), (('raw_input', True, True, None, True, True, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('raw_output', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('diffs', True, True, None, True, True, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('locations', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('is_error', True, True, None, True, True, False, None), 'instance', '"
            "value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()),"
            " ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'ToolCallMuxEvent'),
    ),
)
def _process_dataclass__361cfefbd0c6c336bb0cff3c2ef87907239f0152():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                item_id=self.item_id,
                tool_call_id=self.tool_call_id,
                name=self.name,
                title=self.title,
                kind=self.kind,
                status=self.status,
                raw_input=self.raw_input,
                raw_output=self.raw_output,
                diffs=self.diffs,
                locations=self.locations,
                is_error=self.is_error,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id and
                self.tool_call_id == other.tool_call_id and
                self.name == other.name and
                self.title == other.title and
                self.kind == other.kind and
                self.status == other.status and
                self.raw_input == other.raw_input and
                self.raw_output == other.raw_output and
                self.diffs == other.diffs and
                self.locations == other.locations and
                self.is_error == other.is_error
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
            'tool_call_id',
            'name',
            'title',
            'kind',
            'status',
            'raw_input',
            'raw_output',
            'diffs',
            'locations',
            'is_error',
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
                self.item_id,
                self.tool_call_id,
                self.name,
                self.title,
                self.kind,
                self.status,
                self.raw_input,
                self.raw_output,
                self.diffs,
                self.locations,
                self.is_error,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__00__annotation,
            tool_call_id: __dataclass__init__fields__01__annotation,
            name: __dataclass__init__fields__02__annotation,
            title: __dataclass__init__fields__03__annotation,
            kind: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            status: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            raw_input: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            raw_output: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            diffs: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            locations: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            is_error: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)
            __dataclass__object_setattr(self, 'tool_call_id', tool_call_id)
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'kind', kind)
            __dataclass__object_setattr(self, 'status', status)
            __dataclass__object_setattr(self, 'raw_input', raw_input)
            __dataclass__object_setattr(self, 'raw_output', raw_output)
            __dataclass__object_setattr(self, 'diffs', diffs)
            __dataclass__object_setattr(self, 'locations', locations)
            __dataclass__object_setattr(self, 'is_error', is_error)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            parts.append(f"tool_call_id={self.tool_call_id!r}")
            parts.append(f"name={self.name!r}")
            parts.append(f"title={self.title!r}")
            parts.append(f"kind={self.kind!r}")
            parts.append(f"status={self.status!r}")
            parts.append(f"raw_input={self.raw_input!r}")
            parts.append(f"raw_output={self.raw_output!r}")
            parts.append(f"diffs={self.diffs!r}")
            parts.append(f"locations={self.locations!r}")
            parts.append(f"is_error={self.is_error!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='699941ca884987c6029e5fa0aa253e3d7ade2ad9',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('turn_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('stop_reason', True, True, None, True, True, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('final_text', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('error', True, True, None, True, True, False, None), 'instance', 'val"
            "ue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), (("
            "),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'TurnEndMuxEvent'),
    ),
)
def _process_dataclass__699941ca884987c6029e5fa0aa253e3d7ade2ad9():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                turn_id=self.turn_id,
                stop_reason=self.stop_reason,
                final_text=self.final_text,
                error=self.error,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.turn_id == other.turn_id and
                self.stop_reason == other.stop_reason and
                self.final_text == other.final_text and
                self.error == other.error
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'turn_id',
            'stop_reason',
            'final_text',
            'error',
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
                self.turn_id,
                self.stop_reason,
                self.final_text,
                self.error,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            turn_id: __dataclass__init__fields__0__annotation,
            stop_reason: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            final_text: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            error: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'turn_id', turn_id)
            __dataclass__object_setattr(self, 'stop_reason', stop_reason)
            __dataclass__object_setattr(self, 'final_text', final_text)
            __dataclass__object_setattr(self, 'error', error)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"turn_id={self.turn_id!r}")
            parts.append(f"stop_reason={self.stop_reason!r}")
            parts.append(f"final_text={self.final_text!r}")
            parts.append(f"error={self.error!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='3304ef7f1158559fe5ee00514c34246b188cd299',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('turn_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'TurnStartMuxEvent'),
    ),
)
def _process_dataclass__3304ef7f1158559fe5ee00514c34246b188cd299():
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
                turn_id=self.turn_id,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.turn_id == other.turn_id
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'turn_id',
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
                self.turn_id,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            turn_id: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'turn_id', turn_id)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"turn_id={self.turn_id!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='bcf6c77899c102767de6ac063baa754f171d3f1c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('usage', True, True, None, True, True, False, None), 'instance', 'missing', No"
            "ne, False, False, False),), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'UsageUpdateMuxEvent'),
    ),
)
def _process_dataclass__bcf6c77899c102767de6ac063baa754f171d3f1c():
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
                usage=self.usage,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.usage == other.usage
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'usage',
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
                self.usage,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            usage: __dataclass__init__fields__0__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'usage', usage)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"usage={self.usage!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='5667568da7ddb28c0f91fcfffc2513991256cbbf',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('text', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('source', True, True, None, True, True, False, None), 'instance', 'value', No"
            "ne, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ()"
            ", (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.events', 'UserMessageMuxEvent'),
    ),
)
def _process_dataclass__5667568da7ddb28c0f91fcfffc2513991256cbbf():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                item_id=self.item_id,
                text=self.text,
                source=self.source,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id and
                self.text == other.text and
                self.source == other.source
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
            'text',
            'source',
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
                self.item_id,
                self.text,
                self.source,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__0__annotation,
            text: __dataclass__init__fields__1__annotation,
            source: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)
            __dataclass__object_setattr(self, 'text', text)
            __dataclass__object_setattr(self, 'source', source)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            parts.append(f"text={self.text!r}")
            parts.append(f"source={self.source!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ebf80a10b14c36bdd339fd6c1332ec171829fc6c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('option_id', True, True, None, True, True, False, None), 'instance', 'value', "
            "None, False, False, False), (('allow', True, True, None, True, True, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('source', True, True, None, True, True, False, None), 'instance', 'value', Non"
            "e, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (),"
            " (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'PermissionDecision'),
    ),
)
def _process_dataclass__ebf80a10b14c36bdd339fd6c1332ec171829fc6c():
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
                option_id=self.option_id,
                allow=self.allow,
                source=self.source,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.option_id == other.option_id and
                self.allow == other.allow and
                self.source == other.source
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'option_id',
            'allow',
            'source',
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
                self.option_id,
                self.allow,
                self.source,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            option_id: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            allow: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            source: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'option_id', option_id)
            __dataclass__object_setattr(self, 'allow', allow)
            __dataclass__object_setattr(self, 'source', source)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"option_id={self.option_id!r}")
            parts.append(f"allow={self.allow!r}")
            parts.append(f"source={self.source!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='986a1f7f256e8d5b87db1f8cdefdd01d72ea0e5a',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('option_id', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('label', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('kind', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False), (('key', True, True, None, True, True, False, None), 'instance', 'value', None,"
            " False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (), ("
            "False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'PermissionOption'),
    ),
)
def _process_dataclass__986a1f7f256e8d5b87db1f8cdefdd01d72ea0e5a():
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
                option_id=self.option_id,
                label=self.label,
                kind=self.kind,
                key=self.key,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.option_id == other.option_id and
                self.label == other.label and
                self.kind == other.kind and
                self.key == other.key
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'option_id',
            'label',
            'kind',
            'key',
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
                self.option_id,
                self.label,
                self.kind,
                self.key,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            option_id: __dataclass__init__fields__0__annotation,
            label: __dataclass__init__fields__1__annotation,
            kind: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            key: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'option_id', option_id)
            __dataclass__object_setattr(self, 'label', label)
            __dataclass__object_setattr(self, 'kind', kind)
            __dataclass__object_setattr(self, 'key', key)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"option_id={self.option_id!r}")
            parts.append(f"label={self.label!r}")
            parts.append(f"kind={self.kind!r}")
            parts.append(f"key={self.key!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='42984e41eb90e7414d72ea5ce09ef541c1799f6c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('permission_id', True, True, None, True, True, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('session_id', True, True, None, True, True, False, None), 'instance', "
            "'missing', None, False, False, False), (('title', True, True, None, True, True, False, None), 'instance', "
            "'missing', None, False, False, False), (('description', True, True, None, True, True, False, None), 'insta"
            "nce', 'value', None, False, False, False), (('tool_name', True, True, None, True, True, False, None), 'ins"
            "tance', 'value', None, False, False, False), (('tool_call_id', True, True, None, True, True, False, None),"
            " 'instance', 'value', None, False, False, False), (('preview', True, True, None, True, True, False, None),"
            " 'instance', 'value', None, False, False, False), (('options', True, True, None, True, True, False, None),"
            " 'instance', 'value', None, False, False, False), (('created_at', True, True, None, True, True, False, Non"
            "e), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (F"
            "alse, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'PermissionRequest'),
    ),
)
def _process_dataclass__42984e41eb90e7414d72ea5ce09ef541c1799f6c():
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
                permission_id=self.permission_id,
                session_id=self.session_id,
                title=self.title,
                description=self.description,
                tool_name=self.tool_name,
                tool_call_id=self.tool_call_id,
                preview=self.preview,
                options=self.options,
                created_at=self.created_at,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.permission_id == other.permission_id and
                self.session_id == other.session_id and
                self.title == other.title and
                self.description == other.description and
                self.tool_name == other.tool_name and
                self.tool_call_id == other.tool_call_id and
                self.preview == other.preview and
                self.options == other.options and
                self.created_at == other.created_at
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'permission_id',
            'session_id',
            'title',
            'description',
            'tool_name',
            'tool_call_id',
            'preview',
            'options',
            'created_at',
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
                self.permission_id,
                self.session_id,
                self.title,
                self.description,
                self.tool_name,
                self.tool_call_id,
                self.preview,
                self.options,
                self.created_at,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            permission_id: __dataclass__init__fields__0__annotation,
            session_id: __dataclass__init__fields__1__annotation,
            title: __dataclass__init__fields__2__annotation,
            description: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            tool_name: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            tool_call_id: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            preview: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
            options: __dataclass__init__fields__7__annotation = __dataclass__init__fields__7__default,
            created_at: __dataclass__init__fields__8__annotation = __dataclass__init__fields__8__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'permission_id', permission_id)
            __dataclass__object_setattr(self, 'session_id', session_id)
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'description', description)
            __dataclass__object_setattr(self, 'tool_name', tool_name)
            __dataclass__object_setattr(self, 'tool_call_id', tool_call_id)
            __dataclass__object_setattr(self, 'preview', preview)
            __dataclass__object_setattr(self, 'options', options)
            __dataclass__object_setattr(self, 'created_at', created_at)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"permission_id={self.permission_id!r}")
            parts.append(f"session_id={self.session_id!r}")
            parts.append(f"title={self.title!r}")
            parts.append(f"description={self.description!r}")
            parts.append(f"tool_name={self.tool_name!r}")
            parts.append(f"tool_call_id={self.tool_call_id!r}")
            parts.append(f"preview={self.preview!r}")
            parts.append(f"options={self.options!r}")
            parts.append(f"created_at={self.created_at!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='80493280c56d6488e0a18d4ea5a16fa05d98ff59',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('content', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('status', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False), (('priority', True, True, None, True, True, False, None), 'instance', 'value', "
            "None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), "
            "(), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'PlanStep'),
    ),
)
def _process_dataclass__80493280c56d6488e0a18d4ea5a16fa05d98ff59():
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
                content=self.content,
                status=self.status,
                priority=self.priority,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.content == other.content and
                self.status == other.status and
                self.priority == other.priority
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'content',
            'status',
            'priority',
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
                self.content,
                self.status,
                self.priority,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            content: __dataclass__init__fields__0__annotation,
            status: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            priority: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'content', content)
            __dataclass__object_setattr(self, 'status', status)
            __dataclass__object_setattr(self, 'priority', priority)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"content={self.content!r}")
            parts.append(f"status={self.status!r}")
            parts.append(f"priority={self.priority!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='ec1994db63935a1ed7918e3f6d6fed1d85339bdf',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('summary', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('items', True, True, None, True, True, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('screen', True, True, None, True, True, False, None), 'instance', 'value', Non"
            "e, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (),"
            " (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'SessionDetail'),
    ),
)
def _process_dataclass__ec1994db63935a1ed7918e3f6d6fed1d85339bdf():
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
                summary=self.summary,
                items=self.items,
                screen=self.screen,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.summary == other.summary and
                self.items == other.items and
                self.screen == other.screen
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'summary',
            'items',
            'screen',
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
                self.summary,
                self.items,
                self.screen,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            summary: __dataclass__init__fields__0__annotation,
            items: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            screen: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'summary', summary)
            __dataclass__object_setattr(self, 'items', items)
            __dataclass__object_setattr(self, 'screen', screen)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"summary={self.summary!r}")
            parts.append(f"items={self.items!r}")
            parts.append(f"screen={self.screen!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='a1207e336138c49e6597e75f1b1f1cc1e911a27b',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('session_id', True, True, None, True, True, False, None), 'instance', 'missing"
            "', None, False, False, False), (('name', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('spec', True, True, None, True, True, False, None), 'instance', 'missing',"
            " None, False, False, False), (('state', True, True, None, True, True, False, None), 'instance', 'missing',"
            " None, False, False, False), (('created_at', True, True, None, True, True, False, None), 'instance', 'miss"
            "ing', None, False, False, False), (('updated_at', True, True, None, True, True, False, None), 'instance', "
            "'missing', None, False, False, False), (('last_activity_at', True, True, None, True, True, False, None), '"
            "instance', 'missing', None, False, False, False), (('model', True, True, None, True, True, False, None), '"
            "instance', 'value', None, False, False, False), (('usage', True, True, None, True, True, False, None), 'in"
            "stance', 'factory', None, False, False, False), (('pending_permissions', True, True, None, True, True, Fal"
            "se, None), 'instance', 'value', None, False, False, False), (('plan', True, True, None, True, True, False,"
            " None), 'instance', 'value', None, False, False, False), (('attach_command', True, True, None, True, True,"
            " False, None), 'instance', 'value', None, False, False, False), (('error', True, True, None, True, True, F"
            "alse, None), 'instance', 'value', None, False, False, False), (('item_count', True, True, None, True, True"
            ", False, None), 'instance', 'value', None, False, False, False), (('has_screen', True, True, None, True, T"
            "rue, False, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), ("
            "), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'SessionSummary'),
    ),
)
def _process_dataclass__a1207e336138c49e6597e75f1b1f1cc1e911a27b():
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
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default_factory = __dataclass__spec.fields[8].default.must().fn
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
        __dataclass__HAS_DEFAULT_FACTORY = __dataclass__globals['__dataclass__HAS_DEFAULT_FACTORY']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                session_id=self.session_id,
                name=self.name,
                spec=self.spec,
                state=self.state,
                created_at=self.created_at,
                updated_at=self.updated_at,
                last_activity_at=self.last_activity_at,
                model=self.model,
                usage=self.usage,
                pending_permissions=self.pending_permissions,
                plan=self.plan,
                attach_command=self.attach_command,
                error=self.error,
                item_count=self.item_count,
                has_screen=self.has_screen,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.session_id == other.session_id and
                self.name == other.name and
                self.spec == other.spec and
                self.state == other.state and
                self.created_at == other.created_at and
                self.updated_at == other.updated_at and
                self.last_activity_at == other.last_activity_at and
                self.model == other.model and
                self.usage == other.usage and
                self.pending_permissions == other.pending_permissions and
                self.plan == other.plan and
                self.attach_command == other.attach_command and
                self.error == other.error and
                self.item_count == other.item_count and
                self.has_screen == other.has_screen
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'session_id',
            'name',
            'spec',
            'state',
            'created_at',
            'updated_at',
            'last_activity_at',
            'model',
            'usage',
            'pending_permissions',
            'plan',
            'attach_command',
            'error',
            'item_count',
            'has_screen',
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
                self.session_id,
                self.name,
                self.spec,
                self.state,
                self.created_at,
                self.updated_at,
                self.last_activity_at,
                self.model,
                self.usage,
                self.pending_permissions,
                self.plan,
                self.attach_command,
                self.error,
                self.item_count,
                self.has_screen,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            session_id: __dataclass__init__fields__00__annotation,
            name: __dataclass__init__fields__01__annotation,
            spec: __dataclass__init__fields__02__annotation,
            state: __dataclass__init__fields__03__annotation,
            created_at: __dataclass__init__fields__04__annotation,
            updated_at: __dataclass__init__fields__05__annotation,
            last_activity_at: __dataclass__init__fields__06__annotation,
            model: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            usage: __dataclass__init__fields__08__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            pending_permissions: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            plan: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            attach_command: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
            error: __dataclass__init__fields__12__annotation = __dataclass__init__fields__12__default,
            item_count: __dataclass__init__fields__13__annotation = __dataclass__init__fields__13__default,
            has_screen: __dataclass__init__fields__14__annotation = __dataclass__init__fields__14__default,
        ) -> __dataclass__None:
            if usage is __dataclass__HAS_DEFAULT_FACTORY:
                usage = __dataclass__init__fields__08__default_factory()
            __dataclass__object_setattr(self, 'session_id', session_id)
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'spec', spec)
            __dataclass__object_setattr(self, 'state', state)
            __dataclass__object_setattr(self, 'created_at', created_at)
            __dataclass__object_setattr(self, 'updated_at', updated_at)
            __dataclass__object_setattr(self, 'last_activity_at', last_activity_at)
            __dataclass__object_setattr(self, 'model', model)
            __dataclass__object_setattr(self, 'usage', usage)
            __dataclass__object_setattr(self, 'pending_permissions', pending_permissions)
            __dataclass__object_setattr(self, 'plan', plan)
            __dataclass__object_setattr(self, 'attach_command', attach_command)
            __dataclass__object_setattr(self, 'error', error)
            __dataclass__object_setattr(self, 'item_count', item_count)
            __dataclass__object_setattr(self, 'has_screen', has_screen)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"session_id={self.session_id!r}")
            parts.append(f"name={self.name!r}")
            parts.append(f"spec={self.spec!r}")
            parts.append(f"state={self.state!r}")
            parts.append(f"created_at={self.created_at!r}")
            parts.append(f"updated_at={self.updated_at!r}")
            parts.append(f"last_activity_at={self.last_activity_at!r}")
            parts.append(f"model={self.model!r}")
            parts.append(f"usage={self.usage!r}")
            parts.append(f"pending_permissions={self.pending_permissions!r}")
            parts.append(f"plan={self.plan!r}")
            parts.append(f"attach_command={self.attach_command!r}")
            parts.append(f"error={self.error!r}")
            parts.append(f"item_count={self.item_count!r}")
            parts.append(f"has_screen={self.has_screen!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='0cdc1ff711961369bada613ba0e8084b4a881a81',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('input_tokens', True, True, None, True, True, False, None), 'instance', 'value"
            "', None, False, False, False), (('output_tokens', True, True, None, True, True, False, None), 'instance', "
            "'value', None, False, False, False), (('cache_read_tokens', True, True, None, True, True, False, None), 'i"
            "nstance', 'value', None, False, False, False), (('cache_creation_tokens', True, True, None, True, True, Fa"
            "lse, None), 'instance', 'value', None, False, False, False), (('model', True, True, None, True, True, Fals"
            "e, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False"
            ",), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'TokenUsage'),
    ),
)
def _process_dataclass__0cdc1ff711961369bada613ba0e8084b4a881a81():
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
                input_tokens=self.input_tokens,
                output_tokens=self.output_tokens,
                cache_read_tokens=self.cache_read_tokens,
                cache_creation_tokens=self.cache_creation_tokens,
                model=self.model,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.input_tokens == other.input_tokens and
                self.output_tokens == other.output_tokens and
                self.cache_read_tokens == other.cache_read_tokens and
                self.cache_creation_tokens == other.cache_creation_tokens and
                self.model == other.model
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'input_tokens',
            'output_tokens',
            'cache_read_tokens',
            'cache_creation_tokens',
            'model',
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
                self.input_tokens,
                self.output_tokens,
                self.cache_read_tokens,
                self.cache_creation_tokens,
                self.model,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            input_tokens: __dataclass__init__fields__0__annotation = __dataclass__init__fields__0__default,
            output_tokens: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            cache_read_tokens: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            cache_creation_tokens: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            model: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'input_tokens', input_tokens)
            __dataclass__object_setattr(self, 'output_tokens', output_tokens)
            __dataclass__object_setattr(self, 'cache_read_tokens', cache_read_tokens)
            __dataclass__object_setattr(self, 'cache_creation_tokens', cache_creation_tokens)
            __dataclass__object_setattr(self, 'model', model)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"input_tokens={self.input_tokens!r}")
            parts.append(f"output_tokens={self.output_tokens!r}")
            parts.append(f"cache_read_tokens={self.cache_read_tokens!r}")
            parts.append(f"cache_creation_tokens={self.cache_creation_tokens!r}")
            parts.append(f"model={self.model!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='9532c098734eae5f30c38234c44059aa8589e314',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('tool_call_id', True, True, None, True, True, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('name', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('title', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('kind', True, True, None, True, True, False, None), 'instance', 'value',"
            " None, False, False, False), (('status', True, True, None, True, True, False, None), 'instance', 'value', "
            "None, False, False, False), (('raw_input', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False), (('raw_output', True, True, None, True, True, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('diffs', True, True, None, True, True, False, None), 'instance', 'value"
            "', None, False, False, False), (('locations', True, True, None, True, True, False, None), 'instance', 'val"
            "ue', None, False, False, False), (('is_error', True, True, None, True, True, False, None), 'instance', 'va"
            "lue', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ("
            "(),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'ToolCallRecord'),
    ),
)
def _process_dataclass__9532c098734eae5f30c38234c44059aa8589e314():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                tool_call_id=self.tool_call_id,
                name=self.name,
                title=self.title,
                kind=self.kind,
                status=self.status,
                raw_input=self.raw_input,
                raw_output=self.raw_output,
                diffs=self.diffs,
                locations=self.locations,
                is_error=self.is_error,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.tool_call_id == other.tool_call_id and
                self.name == other.name and
                self.title == other.title and
                self.kind == other.kind and
                self.status == other.status and
                self.raw_input == other.raw_input and
                self.raw_output == other.raw_output and
                self.diffs == other.diffs and
                self.locations == other.locations and
                self.is_error == other.is_error
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'tool_call_id',
            'name',
            'title',
            'kind',
            'status',
            'raw_input',
            'raw_output',
            'diffs',
            'locations',
            'is_error',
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
                self.tool_call_id,
                self.name,
                self.title,
                self.kind,
                self.status,
                self.raw_input,
                self.raw_output,
                self.diffs,
                self.locations,
                self.is_error,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            tool_call_id: __dataclass__init__fields__00__annotation,
            name: __dataclass__init__fields__01__annotation,
            title: __dataclass__init__fields__02__annotation,
            kind: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            status: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            raw_input: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            raw_output: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            diffs: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            locations: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            is_error: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'tool_call_id', tool_call_id)
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'kind', kind)
            __dataclass__object_setattr(self, 'status', status)
            __dataclass__object_setattr(self, 'raw_input', raw_input)
            __dataclass__object_setattr(self, 'raw_output', raw_output)
            __dataclass__object_setattr(self, 'diffs', diffs)
            __dataclass__object_setattr(self, 'locations', locations)
            __dataclass__object_setattr(self, 'is_error', is_error)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"tool_call_id={self.tool_call_id!r}")
            parts.append(f"name={self.name!r}")
            parts.append(f"title={self.title!r}")
            parts.append(f"kind={self.kind!r}")
            parts.append(f"status={self.status!r}")
            parts.append(f"raw_input={self.raw_input!r}")
            parts.append(f"raw_output={self.raw_output!r}")
            parts.append(f"diffs={self.diffs!r}")
            parts.append(f"locations={self.locations!r}")
            parts.append(f"is_error={self.is_error!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='371ef1ac17a3d130dc4697f3ba4f6258c0f8df61',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('path', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('old_text', True, True, None, True, True, False, None), 'instance', 'value', No"
            "ne, False, False, False), (('new_text', True, True, None, True, True, False, None), 'instance', 'missing',"
            " None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),),"
            " (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'ToolDiff'),
    ),
)
def _process_dataclass__371ef1ac17a3d130dc4697f3ba4f6258c0f8df61():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                path=self.path,
                old_text=self.old_text,
                new_text=self.new_text,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.path == other.path and
                self.old_text == other.old_text and
                self.new_text == other.new_text
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'path',
            'old_text',
            'new_text',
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
                self.path,
                self.old_text,
                self.new_text,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            path: __dataclass__init__fields__0__annotation,
            old_text: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            new_text: __dataclass__init__fields__2__annotation,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'path', path)
            __dataclass__object_setattr(self, 'old_text', old_text)
            __dataclass__object_setattr(self, 'new_text', new_text)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"path={self.path!r}")
            parts.append(f"old_text={self.old_text!r}")
            parts.append(f"new_text={self.new_text!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='6153936295a0d2ee7d2477b8d5dd6f00403d2fa3',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('item_id', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('kind', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('created_at', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('text', True, True, None, True, True, False, None), 'instance', 'value',"
            " None, False, False, False), (('source', True, True, None, True, True, False, None), 'instance', 'value', "
            "None, False, False, False), (('streaming', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False), (('tool', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False), (('permission', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False), (('permission_resolved', True, True, None, True, True, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('level', True, True, None, True, True, False, None), 'instance"
            "', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, "
            "()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.messages', 'TranscriptItem'),
    ),
)
def _process_dataclass__6153936295a0d2ee7d2477b8d5dd6f00403d2fa3():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                item_id=self.item_id,
                kind=self.kind,
                created_at=self.created_at,
                text=self.text,
                source=self.source,
                streaming=self.streaming,
                tool=self.tool,
                permission=self.permission,
                permission_resolved=self.permission_resolved,
                level=self.level,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.item_id == other.item_id and
                self.kind == other.kind and
                self.created_at == other.created_at and
                self.text == other.text and
                self.source == other.source and
                self.streaming == other.streaming and
                self.tool == other.tool and
                self.permission == other.permission and
                self.permission_resolved == other.permission_resolved and
                self.level == other.level
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'item_id',
            'kind',
            'created_at',
            'text',
            'source',
            'streaming',
            'tool',
            'permission',
            'permission_resolved',
            'level',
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
                self.item_id,
                self.kind,
                self.created_at,
                self.text,
                self.source,
                self.streaming,
                self.tool,
                self.permission,
                self.permission_resolved,
                self.level,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            item_id: __dataclass__init__fields__00__annotation,
            kind: __dataclass__init__fields__01__annotation,
            created_at: __dataclass__init__fields__02__annotation,
            text: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            source: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            streaming: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            tool: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            permission: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            permission_resolved: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            level: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'item_id', item_id)
            __dataclass__object_setattr(self, 'kind', kind)
            __dataclass__object_setattr(self, 'created_at', created_at)
            __dataclass__object_setattr(self, 'text', text)
            __dataclass__object_setattr(self, 'source', source)
            __dataclass__object_setattr(self, 'streaming', streaming)
            __dataclass__object_setattr(self, 'tool', tool)
            __dataclass__object_setattr(self, 'permission', permission)
            __dataclass__object_setattr(self, 'permission_resolved', permission_resolved)
            __dataclass__object_setattr(self, 'level', level)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"item_id={self.item_id!r}")
            parts.append(f"kind={self.kind!r}")
            parts.append(f"created_at={self.created_at!r}")
            parts.append(f"text={self.text!r}")
            parts.append(f"source={self.source!r}")
            parts.append(f"streaming={self.streaming!r}")
            parts.append(f"tool={self.tool!r}")
            parts.append(f"permission={self.permission!r}")
            parts.append(f"permission_resolved={self.permission_resolved!r}")
            parts.append(f"level={self.level!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='35dcc6d0f3051a3fa95857080d77cee00be2fae0',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('status', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('prompt_line', True, True, None, True, True, False, None), 'instance', 'value"
            "', None, False, False, False), (('status_text', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('permission', True, True, None, True, True, False, None), 'instance',"
            " 'value', None, False, False, False), (('error_text', True, True, None, True, True, False, None), 'instanc"
            "e', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False,"
            " ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.screen', 'ScreenAnalysis'),
    ),
)
def _process_dataclass__35dcc6d0f3051a3fa95857080d77cee00be2fae0():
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
                status=self.status,
                prompt_line=self.prompt_line,
                status_text=self.status_text,
                permission=self.permission,
                error_text=self.error_text,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.status == other.status and
                self.prompt_line == other.prompt_line and
                self.status_text == other.status_text and
                self.permission == other.permission and
                self.error_text == other.error_text
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'status',
            'prompt_line',
            'status_text',
            'permission',
            'error_text',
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
                self.status,
                self.prompt_line,
                self.status_text,
                self.permission,
                self.error_text,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            status: __dataclass__init__fields__0__annotation,
            prompt_line: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            status_text: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            permission: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            error_text: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'status', status)
            __dataclass__object_setattr(self, 'prompt_line', prompt_line)
            __dataclass__object_setattr(self, 'status_text', status_text)
            __dataclass__object_setattr(self, 'permission', permission)
            __dataclass__object_setattr(self, 'error_text', error_text)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"status={self.status!r}")
            parts.append(f"prompt_line={self.prompt_line!r}")
            parts.append(f"status_text={self.status_text!r}")
            parts.append(f"permission={self.permission!r}")
            parts.append(f"error_text={self.error_text!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='17ebdcd33e40bf31c6ab09a191ac503912cbba22',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('option_id', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('label', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('key', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('kind', True, True, None, True, True, False, None), 'instance', 'value', Non"
            "e, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), (),"
            " (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.screen', 'ScreenPermissionChoice'),
    ),
)
def _process_dataclass__17ebdcd33e40bf31c6ab09a191ac503912cbba22():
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
                option_id=self.option_id,
                label=self.label,
                key=self.key,
                kind=self.kind,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.option_id == other.option_id and
                self.label == other.label and
                self.key == other.key and
                self.kind == other.kind
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'option_id',
            'label',
            'key',
            'kind',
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
                self.option_id,
                self.label,
                self.key,
                self.kind,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            option_id: __dataclass__init__fields__0__annotation,
            label: __dataclass__init__fields__1__annotation,
            key: __dataclass__init__fields__2__annotation,
            kind: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'option_id', option_id)
            __dataclass__object_setattr(self, 'label', label)
            __dataclass__object_setattr(self, 'key', key)
            __dataclass__object_setattr(self, 'kind', kind)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"option_id={self.option_id!r}")
            parts.append(f"label={self.label!r}")
            parts.append(f"key={self.key!r}")
            parts.append(f"kind={self.kind!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='bcd5d65cc68a8358d3e9f0ea9c5989216a8e99cf',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('title', True, True, None, True, True, False, None), 'instance', 'missing', No"
            "ne, False, False, False), (('body', True, True, None, True, True, False, None), 'instance', 'value', None,"
            " False, False, False), (('choices', True, True, None, True, True, False, None), 'instance', 'value', None,"
            " False, False, False), (('fingerprint', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),), ("
            "), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.screen', 'ScreenPermissionPrompt'),
    ),
)
def _process_dataclass__bcd5d65cc68a8358d3e9f0ea9c5989216a8e99cf():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                title=self.title,
                body=self.body,
                choices=self.choices,
                fingerprint=self.fingerprint,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.title == other.title and
                self.body == other.body and
                self.choices == other.choices and
                self.fingerprint == other.fingerprint
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'title',
            'body',
            'choices',
            'fingerprint',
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
                self.title,
                self.body,
                self.choices,
                self.fingerprint,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            title: __dataclass__init__fields__0__annotation,
            body: __dataclass__init__fields__1__annotation = __dataclass__init__fields__1__default,
            choices: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            fingerprint: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'body', body)
            __dataclass__object_setattr(self, 'choices', choices)
            __dataclass__object_setattr(self, 'fingerprint', fingerprint)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"title={self.title!r}")
            parts.append(f"body={self.body!r}")
            parts.append(f"choices={self.choices!r}")
            parts.append(f"fingerprint={self.fingerprint!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='49f813bd520deec507a7aef6f6ab6a62efa9fea6',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('rows', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('cols', True, True, None, True, True, False, None), 'instance', 'missing', None"
            ", False, False, False), (('lines', True, True, None, True, True, False, None), 'instance', 'missing', None"
            ", False, False, False), (('cursor_row', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False), (('cursor_col', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False), (('cursor_visible', True, True, None, True, True, False, None), 'instance', "
            "'value', None, False, False, False), (('in_alt_screen', True, True, None, True, True, False, None), 'insta"
            "nce', 'value', None, False, False, False), (('bracketed_paste', True, True, None, True, True, False, None)"
            ", 'instance', 'value', None, False, False, False), (('title', True, True, None, True, True, False, None), "
            "'instance', 'value', None, False, False, False), (('seq', True, True, None, True, True, False, None), 'ins"
            "tance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, Fa"
            "lse, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.screen', 'ScreenSnapshot'),
    ),
)
def _process_dataclass__49f813bd520deec507a7aef6f6ab6a62efa9fea6():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                rows=self.rows,
                cols=self.cols,
                lines=self.lines,
                cursor_row=self.cursor_row,
                cursor_col=self.cursor_col,
                cursor_visible=self.cursor_visible,
                in_alt_screen=self.in_alt_screen,
                bracketed_paste=self.bracketed_paste,
                title=self.title,
                seq=self.seq,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.rows == other.rows and
                self.cols == other.cols and
                self.lines == other.lines and
                self.cursor_row == other.cursor_row and
                self.cursor_col == other.cursor_col and
                self.cursor_visible == other.cursor_visible and
                self.in_alt_screen == other.in_alt_screen and
                self.bracketed_paste == other.bracketed_paste and
                self.title == other.title and
                self.seq == other.seq
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'rows',
            'cols',
            'lines',
            'cursor_row',
            'cursor_col',
            'cursor_visible',
            'in_alt_screen',
            'bracketed_paste',
            'title',
            'seq',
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
                self.rows,
                self.cols,
                self.lines,
                self.cursor_row,
                self.cursor_col,
                self.cursor_visible,
                self.in_alt_screen,
                self.bracketed_paste,
                self.title,
                self.seq,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            rows: __dataclass__init__fields__00__annotation,
            cols: __dataclass__init__fields__01__annotation,
            lines: __dataclass__init__fields__02__annotation,
            cursor_row: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            cursor_col: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            cursor_visible: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            in_alt_screen: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            bracketed_paste: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            title: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            seq: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'rows', rows)
            __dataclass__object_setattr(self, 'cols', cols)
            __dataclass__object_setattr(self, 'lines', lines)
            __dataclass__object_setattr(self, 'cursor_row', cursor_row)
            __dataclass__object_setattr(self, 'cursor_col', cursor_col)
            __dataclass__object_setattr(self, 'cursor_visible', cursor_visible)
            __dataclass__object_setattr(self, 'in_alt_screen', in_alt_screen)
            __dataclass__object_setattr(self, 'bracketed_paste', bracketed_paste)
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'seq', seq)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"rows={self.rows!r}")
            parts.append(f"cols={self.cols!r}")
            parts.append(f"lines={self.lines!r}")
            parts.append(f"cursor_row={self.cursor_row!r}")
            parts.append(f"cursor_col={self.cursor_col!r}")
            parts.append(f"cursor_visible={self.cursor_visible!r}")
            parts.append(f"in_alt_screen={self.in_alt_screen!r}")
            parts.append(f"bracketed_paste={self.bracketed_paste!r}")
            parts.append(f"title={self.title!r}")
            parts.append(f"seq={self.seq!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='286406a6a7b19b1515252956f88e612dcf5ef47c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('argv', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('env', True, True, None, True, True, False, None), 'instance', 'factory', None,"
            " False, False, False), (('protocol_version', True, True, None, True, True, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('startup_timeout_s', True, True, None, True, True, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('request_timeout_s', True, True, None, True, True, False, None"
            "), 'instance', 'value', None, False, False, False), (('prompt_timeout_s', True, True, None, True, True, Fa"
            "lse, None), 'instance', 'value', None, False, False, False), (('resume_session_id', True, True, None, True"
            ", True, False, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,)"
            ", (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.specs', 'AcpDriverConfig'),
    ),
)
def _process_dataclass__286406a6a7b19b1515252956f88e612dcf5ef47c():
    def _process_dataclass(
        __class__,
        __dataclass__spec,
        __dataclass__ctx,
        __dataclass__globals,
    ):
        __dataclass__init__fields__0__annotation = __dataclass__spec.fields[0].annotation
        __dataclass__init__fields__1__annotation = __dataclass__spec.fields[1].annotation
        __dataclass__init__fields__1__default_factory = __dataclass__spec.fields[1].default.must().fn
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
                argv=self.argv,
                env=self.env,
                protocol_version=self.protocol_version,
                startup_timeout_s=self.startup_timeout_s,
                request_timeout_s=self.request_timeout_s,
                prompt_timeout_s=self.prompt_timeout_s,
                resume_session_id=self.resume_session_id,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.argv == other.argv and
                self.env == other.env and
                self.protocol_version == other.protocol_version and
                self.startup_timeout_s == other.startup_timeout_s and
                self.request_timeout_s == other.request_timeout_s and
                self.prompt_timeout_s == other.prompt_timeout_s and
                self.resume_session_id == other.resume_session_id
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'argv',
            'env',
            'protocol_version',
            'startup_timeout_s',
            'request_timeout_s',
            'prompt_timeout_s',
            'resume_session_id',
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
                self.argv,
                self.env,
                self.protocol_version,
                self.startup_timeout_s,
                self.request_timeout_s,
                self.prompt_timeout_s,
                self.resume_session_id,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            argv: __dataclass__init__fields__0__annotation,
            env: __dataclass__init__fields__1__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            protocol_version: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
            startup_timeout_s: __dataclass__init__fields__3__annotation = __dataclass__init__fields__3__default,
            request_timeout_s: __dataclass__init__fields__4__annotation = __dataclass__init__fields__4__default,
            prompt_timeout_s: __dataclass__init__fields__5__annotation = __dataclass__init__fields__5__default,
            resume_session_id: __dataclass__init__fields__6__annotation = __dataclass__init__fields__6__default,
        ) -> __dataclass__None:
            if env is __dataclass__HAS_DEFAULT_FACTORY:
                env = __dataclass__init__fields__1__default_factory()
            __dataclass__object_setattr(self, 'argv', argv)
            __dataclass__object_setattr(self, 'env', env)
            __dataclass__object_setattr(self, 'protocol_version', protocol_version)
            __dataclass__object_setattr(self, 'startup_timeout_s', startup_timeout_s)
            __dataclass__object_setattr(self, 'request_timeout_s', request_timeout_s)
            __dataclass__object_setattr(self, 'prompt_timeout_s', prompt_timeout_s)
            __dataclass__object_setattr(self, 'resume_session_id', resume_session_id)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"argv={self.argv!r}")
            parts.append(f"env={self.env!r}")
            parts.append(f"protocol_version={self.protocol_version!r}")
            parts.append(f"startup_timeout_s={self.startup_timeout_s!r}")
            parts.append(f"request_timeout_s={self.request_timeout_s!r}")
            parts.append(f"prompt_timeout_s={self.prompt_timeout_s!r}")
            parts.append(f"resume_session_id={self.resume_session_id!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='1230a45c4fbb725584f85cf04c3dab396a3cd196',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('container', True, True, None, True, True, False, None), 'instance', 'missing'"
            ", None, False, False, False), (('image', True, True, None, True, True, False, None), 'instance', 'value', "
            "None, False, False, False), (('lifecycle_mode', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('user', True, True, None, True, True, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('workdir', True, True, None, True, True, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('docker_bin', True, True, None, True, True, False, None), 'instance', 'v"
            "alue', None, False, False, False), (('mounts', True, True, None, True, True, False, None), 'instance', 'va"
            "lue', None, False, False, False), (('env_passthrough', True, True, None, True, True, False, None), 'instan"
            "ce', 'value', None, False, False, False), (('env', True, True, None, True, True, False, None), 'instance',"
            " 'factory', None, False, False, False), (('extra_exec_flags', True, True, None, True, True, False, None), "
            "'instance', 'value', None, False, False, False), (('extra_create_flags', True, True, None, True, True, Fal"
            "se, None), 'instance', 'value', None, False, False, False), (('network', True, True, None, True, True, Fal"
            "se, None), 'instance', 'value', None, False, False, False), (('keep_container', True, True, None, True, Tr"
            "ue, False, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), ()"
            ", (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.specs', 'DockerExecutionTarget'),
    ),
)
def _process_dataclass__1230a45c4fbb725584f85cf04c3dab396a3cd196():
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
        __dataclass__init__fields__08__default_factory = __dataclass__spec.fields[8].default.must().fn
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default = __dataclass__spec.fields[9].default.must()
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__10__default = __dataclass__spec.fields[10].default.must()
        __dataclass__init__fields__11__annotation = __dataclass__spec.fields[11].annotation
        __dataclass__init__fields__11__default = __dataclass__spec.fields[11].default.must()
        __dataclass__init__fields__12__annotation = __dataclass__spec.fields[12].annotation
        __dataclass__init__fields__12__default = __dataclass__spec.fields[12].default.must()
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
                container=self.container,
                image=self.image,
                lifecycle_mode=self.lifecycle_mode,
                user=self.user,
                workdir=self.workdir,
                docker_bin=self.docker_bin,
                mounts=self.mounts,
                env_passthrough=self.env_passthrough,
                env=self.env,
                extra_exec_flags=self.extra_exec_flags,
                extra_create_flags=self.extra_create_flags,
                network=self.network,
                keep_container=self.keep_container,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.container == other.container and
                self.image == other.image and
                self.lifecycle_mode == other.lifecycle_mode and
                self.user == other.user and
                self.workdir == other.workdir and
                self.docker_bin == other.docker_bin and
                self.mounts == other.mounts and
                self.env_passthrough == other.env_passthrough and
                self.env == other.env and
                self.extra_exec_flags == other.extra_exec_flags and
                self.extra_create_flags == other.extra_create_flags and
                self.network == other.network and
                self.keep_container == other.keep_container
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'container',
            'image',
            'lifecycle_mode',
            'user',
            'workdir',
            'docker_bin',
            'mounts',
            'env_passthrough',
            'env',
            'extra_exec_flags',
            'extra_create_flags',
            'network',
            'keep_container',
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
                self.container,
                self.image,
                self.lifecycle_mode,
                self.user,
                self.workdir,
                self.docker_bin,
                self.mounts,
                self.env_passthrough,
                self.env,
                self.extra_exec_flags,
                self.extra_create_flags,
                self.network,
                self.keep_container,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            container: __dataclass__init__fields__00__annotation,
            image: __dataclass__init__fields__01__annotation = __dataclass__init__fields__01__default,
            lifecycle_mode: __dataclass__init__fields__02__annotation = __dataclass__init__fields__02__default,
            user: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            workdir: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            docker_bin: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            mounts: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            env_passthrough: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            env: __dataclass__init__fields__08__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            extra_exec_flags: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            extra_create_flags: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            network: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
            keep_container: __dataclass__init__fields__12__annotation = __dataclass__init__fields__12__default,
        ) -> __dataclass__None:
            if env is __dataclass__HAS_DEFAULT_FACTORY:
                env = __dataclass__init__fields__08__default_factory()
            __dataclass__object_setattr(self, 'container', container)
            __dataclass__object_setattr(self, 'image', image)
            __dataclass__object_setattr(self, 'lifecycle_mode', lifecycle_mode)
            __dataclass__object_setattr(self, 'user', user)
            __dataclass__object_setattr(self, 'workdir', workdir)
            __dataclass__object_setattr(self, 'docker_bin', docker_bin)
            __dataclass__object_setattr(self, 'mounts', mounts)
            __dataclass__object_setattr(self, 'env_passthrough', env_passthrough)
            __dataclass__object_setattr(self, 'env', env)
            __dataclass__object_setattr(self, 'extra_exec_flags', extra_exec_flags)
            __dataclass__object_setattr(self, 'extra_create_flags', extra_create_flags)
            __dataclass__object_setattr(self, 'network', network)
            __dataclass__object_setattr(self, 'keep_container', keep_container)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"container={self.container!r}")
            parts.append(f"image={self.image!r}")
            parts.append(f"lifecycle_mode={self.lifecycle_mode!r}")
            parts.append(f"user={self.user!r}")
            parts.append(f"workdir={self.workdir!r}")
            parts.append(f"docker_bin={self.docker_bin!r}")
            parts.append(f"mounts={self.mounts!r}")
            parts.append(f"env_passthrough={self.env_passthrough!r}")
            parts.append(f"env={self.env!r}")
            parts.append(f"extra_exec_flags={self.extra_exec_flags!r}")
            parts.append(f"extra_create_flags={self.extra_create_flags!r}")
            parts.append(f"network={self.network!r}")
            parts.append(f"keep_container={self.keep_container!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='d10a528221adfd8ba75785c54ff748702b9f9310',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('source', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('target', True, True, None, True, True, False, None), 'instance', 'missing', "
            "None, False, False, False), (('read_only', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),)"
            ", (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.specs', 'DockerMount'),
    ),
)
def _process_dataclass__d10a528221adfd8ba75785c54ff748702b9f9310():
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
        __dataclass__FrozenInstanceError = __dataclass__globals['__dataclass__FrozenInstanceError']
        __dataclass__None = __dataclass__globals['__dataclass__None']
        __dataclass___recursive_repr = __dataclass__globals['__dataclass___recursive_repr']
        __dataclass__object_setattr = __dataclass__globals['__dataclass__object_setattr']
        __dataclass__set_cls_attr = __dataclass__globals['__dataclass__set_cls_attr']

        def __copy__(self):
            if self.__class__ is not __class__:
                raise TypeError(self)
            return __class__(  # noqa
                source=self.source,
                target=self.target,
                read_only=self.read_only,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.source == other.source and
                self.target == other.target and
                self.read_only == other.read_only
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'source',
            'target',
            'read_only',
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
                self.source,
                self.target,
                self.read_only,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            source: __dataclass__init__fields__0__annotation,
            target: __dataclass__init__fields__1__annotation,
            read_only: __dataclass__init__fields__2__annotation = __dataclass__init__fields__2__default,
        ) -> __dataclass__None:
            __dataclass__object_setattr(self, 'source', source)
            __dataclass__object_setattr(self, 'target', target)
            __dataclass__object_setattr(self, 'read_only', read_only)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"source={self.source!r}")
            parts.append(f"target={self.target!r}")
            parts.append(f"read_only={self.read_only!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='5a322d18cfe625d284b604eb7641bbd4434aac7c',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('name', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('title', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('description', True, True, None, True, True, False, None), 'instance', 'missing"
            "', None, False, False, False), (('harness', True, True, None, True, True, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('driver_kind', True, True, None, True, True, False, None), 'instance', "
            "'missing', None, False, False, False), (('default_argv', True, True, None, True, True, False, None), 'inst"
            "ance', 'missing', None, False, False, False), (('analyzer', True, True, None, True, True, False, None), 'i"
            "nstance', 'value', None, False, False, False), (('log_parser', True, True, None, True, True, False, None),"
            " 'instance', 'value', None, False, False, False), (('default_log_root', True, True, None, True, True, Fals"
            "e, None), 'instance', 'value', None, False, False, False), (('default_env', True, True, None, True, True, "
            "False, None), 'instance', 'factory', None, False, False, False), (('is_fake', True, True, None, True, True"
            ", False, None), 'instance', 'value', None, False, False, False)), False, 0, ()), ((False,), (False,), (), "
            "(False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.specs', 'HarnessPreset'),
    ),
)
def _process_dataclass__5a322d18cfe625d284b604eb7641bbd4434aac7c():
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
        __dataclass__init__fields__06__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default = __dataclass__spec.fields[8].default.must()
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default_factory = __dataclass__spec.fields[9].default.must().fn
        __dataclass__init__fields__10__annotation = __dataclass__spec.fields[10].annotation
        __dataclass__init__fields__10__default = __dataclass__spec.fields[10].default.must()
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
                name=self.name,
                title=self.title,
                description=self.description,
                harness=self.harness,
                driver_kind=self.driver_kind,
                default_argv=self.default_argv,
                analyzer=self.analyzer,
                log_parser=self.log_parser,
                default_log_root=self.default_log_root,
                default_env=self.default_env,
                is_fake=self.is_fake,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.name == other.name and
                self.title == other.title and
                self.description == other.description and
                self.harness == other.harness and
                self.driver_kind == other.driver_kind and
                self.default_argv == other.default_argv and
                self.analyzer == other.analyzer and
                self.log_parser == other.log_parser and
                self.default_log_root == other.default_log_root and
                self.default_env == other.default_env and
                self.is_fake == other.is_fake
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'name',
            'title',
            'description',
            'harness',
            'driver_kind',
            'default_argv',
            'analyzer',
            'log_parser',
            'default_log_root',
            'default_env',
            'is_fake',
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
                self.title,
                self.description,
                self.harness,
                self.driver_kind,
                self.default_argv,
                self.analyzer,
                self.log_parser,
                self.default_log_root,
                self.default_env,
                self.is_fake,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            name: __dataclass__init__fields__00__annotation,
            title: __dataclass__init__fields__01__annotation,
            description: __dataclass__init__fields__02__annotation,
            harness: __dataclass__init__fields__03__annotation,
            driver_kind: __dataclass__init__fields__04__annotation,
            default_argv: __dataclass__init__fields__05__annotation,
            analyzer: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            log_parser: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            default_log_root: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            default_env: __dataclass__init__fields__09__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            is_fake: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
        ) -> __dataclass__None:
            if default_env is __dataclass__HAS_DEFAULT_FACTORY:
                default_env = __dataclass__init__fields__09__default_factory()
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'title', title)
            __dataclass__object_setattr(self, 'description', description)
            __dataclass__object_setattr(self, 'harness', harness)
            __dataclass__object_setattr(self, 'driver_kind', driver_kind)
            __dataclass__object_setattr(self, 'default_argv', default_argv)
            __dataclass__object_setattr(self, 'analyzer', analyzer)
            __dataclass__object_setattr(self, 'log_parser', log_parser)
            __dataclass__object_setattr(self, 'default_log_root', default_log_root)
            __dataclass__object_setattr(self, 'default_env', default_env)
            __dataclass__object_setattr(self, 'is_fake', is_fake)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"name={self.name!r}")
            parts.append(f"title={self.title!r}")
            parts.append(f"description={self.description!r}")
            parts.append(f"harness={self.harness!r}")
            parts.append(f"driver_kind={self.driver_kind!r}")
            parts.append(f"default_argv={self.default_argv!r}")
            parts.append(f"analyzer={self.analyzer!r}")
            parts.append(f"log_parser={self.log_parser!r}")
            parts.append(f"default_log_root={self.default_log_root!r}")
            parts.append(f"default_env={self.default_env!r}")
            parts.append(f"is_fake={self.is_fake!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='8c93c447fe100a27f3cd64769bb43b8e87180385',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('name', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('harness', True, True, None, True, True, False, None), 'instance', 'missing', N"
            "one, False, False, False), (('driver_kind', True, True, None, True, True, False, None), 'instance', 'missi"
            "ng', None, False, False, False), (('cwd', True, True, None, True, True, False, None), 'instance', 'missing"
            "', None, False, False, False), (('driver', True, True, None, True, True, False, None), 'instance', 'missin"
            "g', None, False, False, False), (('target', True, True, None, True, True, False, None), 'instance', 'facto"
            "ry', None, False, False, False), (('preset', True, True, None, True, True, False, None), 'instance', 'valu"
            "e', None, False, False, False), (('model', True, True, None, True, True, False, None), 'instance', 'value'"
            ", None, False, False, False), (('tags', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False), (('auto_notify', True, True, None, True, True, False, None), 'instance', 'value"
            "', None, False, False, False)), False, 0, ()), ((False,), (False,), (), (False,), (False, False, ()), ((),"
            "), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.specs', 'SessionSpec'),
    ),
)
def _process_dataclass__8c93c447fe100a27f3cd64769bb43b8e87180385():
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
        __dataclass__init__fields__05__default_factory = __dataclass__spec.fields[5].default.must().fn
        __dataclass__init__fields__06__annotation = __dataclass__spec.fields[6].annotation
        __dataclass__init__fields__06__default = __dataclass__spec.fields[6].default.must()
        __dataclass__init__fields__07__annotation = __dataclass__spec.fields[7].annotation
        __dataclass__init__fields__07__default = __dataclass__spec.fields[7].default.must()
        __dataclass__init__fields__08__annotation = __dataclass__spec.fields[8].annotation
        __dataclass__init__fields__08__default = __dataclass__spec.fields[8].default.must()
        __dataclass__init__fields__09__annotation = __dataclass__spec.fields[9].annotation
        __dataclass__init__fields__09__default = __dataclass__spec.fields[9].default.must()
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
                name=self.name,
                harness=self.harness,
                driver_kind=self.driver_kind,
                cwd=self.cwd,
                driver=self.driver,
                target=self.target,
                preset=self.preset,
                model=self.model,
                tags=self.tags,
                auto_notify=self.auto_notify,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.name == other.name and
                self.harness == other.harness and
                self.driver_kind == other.driver_kind and
                self.cwd == other.cwd and
                self.driver == other.driver and
                self.target == other.target and
                self.preset == other.preset and
                self.model == other.model and
                self.tags == other.tags and
                self.auto_notify == other.auto_notify
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'name',
            'harness',
            'driver_kind',
            'cwd',
            'driver',
            'target',
            'preset',
            'model',
            'tags',
            'auto_notify',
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
                self.harness,
                self.driver_kind,
                self.cwd,
                self.driver,
                self.target,
                self.preset,
                self.model,
                self.tags,
                self.auto_notify,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            name: __dataclass__init__fields__00__annotation,
            harness: __dataclass__init__fields__01__annotation,
            driver_kind: __dataclass__init__fields__02__annotation,
            cwd: __dataclass__init__fields__03__annotation,
            driver: __dataclass__init__fields__04__annotation,
            target: __dataclass__init__fields__05__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            preset: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            model: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            tags: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            auto_notify: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
        ) -> __dataclass__None:
            if target is __dataclass__HAS_DEFAULT_FACTORY:
                target = __dataclass__init__fields__05__default_factory()
            __dataclass__object_setattr(self, 'name', name)
            __dataclass__object_setattr(self, 'harness', harness)
            __dataclass__object_setattr(self, 'driver_kind', driver_kind)
            __dataclass__object_setattr(self, 'cwd', cwd)
            __dataclass__object_setattr(self, 'driver', driver)
            __dataclass__object_setattr(self, 'target', target)
            __dataclass__object_setattr(self, 'preset', preset)
            __dataclass__object_setattr(self, 'model', model)
            __dataclass__object_setattr(self, 'tags', tags)
            __dataclass__object_setattr(self, 'auto_notify', auto_notify)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"name={self.name!r}")
            parts.append(f"harness={self.harness!r}")
            parts.append(f"driver_kind={self.driver_kind!r}")
            parts.append(f"cwd={self.cwd!r}")
            parts.append(f"driver={self.driver!r}")
            parts.append(f"target={self.target!r}")
            parts.append(f"preset={self.preset!r}")
            parts.append(f"model={self.model!r}")
            parts.append(f"tags={self.tags!r}")
            parts.append(f"auto_notify={self.auto_notify!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass


@_register(
    installer_sha1='5cd2d9b3605eb472d680a94e6c453974e90d7bee',
    spec_keys=(
        (
            "(((True, True, True, False, False, True, True, True, False, False, False, False, False, False, False, Fals"
            "e, False, False, False), ((('argv', True, True, None, True, True, False, None), 'instance', 'missing', Non"
            "e, False, False, False), (('transport', True, True, None, True, True, False, None), 'instance', 'value', N"
            "one, False, False, False), (('env', True, True, None, True, True, False, None), 'instance', 'factory', Non"
            "e, False, False, False), (('rows', True, True, None, True, True, False, None), 'instance', 'value', None, "
            "False, False, False), (('cols', True, True, None, True, True, False, None), 'instance', 'value', None, Fal"
            "se, False, False), (('term', True, True, None, True, True, False, None), 'instance', 'value', None, False,"
            " False, False), (('analyzer', True, True, None, True, True, False, None), 'instance', 'value', None, False"
            ", False, False), (('prompt_pattern', True, True, None, True, True, False, None), 'instance', 'value', None"
            ", False, False, False), (('busy_pattern', True, True, None, True, True, False, None), 'instance', 'value',"
            " None, False, False, False), (('permission_pattern', True, True, None, True, True, False, None), 'instance"
            "', 'value', None, False, False, False), (('log_parser', True, True, None, True, True, False, None), 'insta"
            "nce', 'value', None, False, False, False), (('log_root', True, True, None, True, True, False, None), 'inst"
            "ance', 'value', None, False, False, False), (('screen_poll_interval_s', True, True, None, True, True, Fals"
            "e, None), 'instance', 'value', None, False, False, False), (('log_poll_interval_s', True, True, None, True"
            ", True, False, None), 'instance', 'value', None, False, False, False), (('quiescence_s', True, True, None,"
            " True, True, False, None), 'instance', 'value', None, False, False, False), (('startup_timeout_s', True, T"
            "rue, None, True, True, False, None), 'instance', 'value', None, False, False, False), (('tmux_socket', Tru"
            "e, True, None, True, True, False, None), 'instance', 'value', None, False, False, False), (('tmux_bin', Tr"
            "ue, True, None, True, True, False, None), 'instance', 'value', None, False, False, False)), False, 0, ()),"
            " ((False,), (False,), (), (False,), (False, False, ()), ((),), (), (False,)))"
        ),
    ),
    cls_names=(
        ('omllm.mux.types.specs', 'TuiDriverConfig'),
    ),
)
def _process_dataclass__5cd2d9b3605eb472d680a94e6c453974e90d7bee():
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
        __dataclass__init__fields__02__default_factory = __dataclass__spec.fields[2].default.must().fn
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
                argv=self.argv,
                transport=self.transport,
                env=self.env,
                rows=self.rows,
                cols=self.cols,
                term=self.term,
                analyzer=self.analyzer,
                prompt_pattern=self.prompt_pattern,
                busy_pattern=self.busy_pattern,
                permission_pattern=self.permission_pattern,
                log_parser=self.log_parser,
                log_root=self.log_root,
                screen_poll_interval_s=self.screen_poll_interval_s,
                log_poll_interval_s=self.log_poll_interval_s,
                quiescence_s=self.quiescence_s,
                startup_timeout_s=self.startup_timeout_s,
                tmux_socket=self.tmux_socket,
                tmux_bin=self.tmux_bin,
            )

        __dataclass__set_cls_attr(__class__, '__copy__', __copy__, 'raise', set_qualname=True)

        def __eq__(self, other):
            if self is other:
                return True
            if self.__class__ is not other.__class__:
                return NotImplemented
            return (
                self.argv == other.argv and
                self.transport == other.transport and
                self.env == other.env and
                self.rows == other.rows and
                self.cols == other.cols and
                self.term == other.term and
                self.analyzer == other.analyzer and
                self.prompt_pattern == other.prompt_pattern and
                self.busy_pattern == other.busy_pattern and
                self.permission_pattern == other.permission_pattern and
                self.log_parser == other.log_parser and
                self.log_root == other.log_root and
                self.screen_poll_interval_s == other.screen_poll_interval_s and
                self.log_poll_interval_s == other.log_poll_interval_s and
                self.quiescence_s == other.quiescence_s and
                self.startup_timeout_s == other.startup_timeout_s and
                self.tmux_socket == other.tmux_socket and
                self.tmux_bin == other.tmux_bin
            )

        __dataclass__set_cls_attr(__class__, '__eq__', __eq__, 'raise', set_qualname=True)

        __dataclass___frozen_fields = {
            'argv',
            'transport',
            'env',
            'rows',
            'cols',
            'term',
            'analyzer',
            'prompt_pattern',
            'busy_pattern',
            'permission_pattern',
            'log_parser',
            'log_root',
            'screen_poll_interval_s',
            'log_poll_interval_s',
            'quiescence_s',
            'startup_timeout_s',
            'tmux_socket',
            'tmux_bin',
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
                self.argv,
                self.transport,
                self.env,
                self.rows,
                self.cols,
                self.term,
                self.analyzer,
                self.prompt_pattern,
                self.busy_pattern,
                self.permission_pattern,
                self.log_parser,
                self.log_root,
                self.screen_poll_interval_s,
                self.log_poll_interval_s,
                self.quiescence_s,
                self.startup_timeout_s,
                self.tmux_socket,
                self.tmux_bin,
            ))

        __dataclass__set_cls_attr(__class__, '__hash__', __hash__, 'replace', set_qualname=True)

        def __init__(
            self,
            *,
            argv: __dataclass__init__fields__00__annotation,
            transport: __dataclass__init__fields__01__annotation = __dataclass__init__fields__01__default,
            env: __dataclass__init__fields__02__annotation = __dataclass__HAS_DEFAULT_FACTORY,
            rows: __dataclass__init__fields__03__annotation = __dataclass__init__fields__03__default,
            cols: __dataclass__init__fields__04__annotation = __dataclass__init__fields__04__default,
            term: __dataclass__init__fields__05__annotation = __dataclass__init__fields__05__default,
            analyzer: __dataclass__init__fields__06__annotation = __dataclass__init__fields__06__default,
            prompt_pattern: __dataclass__init__fields__07__annotation = __dataclass__init__fields__07__default,
            busy_pattern: __dataclass__init__fields__08__annotation = __dataclass__init__fields__08__default,
            permission_pattern: __dataclass__init__fields__09__annotation = __dataclass__init__fields__09__default,
            log_parser: __dataclass__init__fields__10__annotation = __dataclass__init__fields__10__default,
            log_root: __dataclass__init__fields__11__annotation = __dataclass__init__fields__11__default,
            screen_poll_interval_s: __dataclass__init__fields__12__annotation = __dataclass__init__fields__12__default,
            log_poll_interval_s: __dataclass__init__fields__13__annotation = __dataclass__init__fields__13__default,
            quiescence_s: __dataclass__init__fields__14__annotation = __dataclass__init__fields__14__default,
            startup_timeout_s: __dataclass__init__fields__15__annotation = __dataclass__init__fields__15__default,
            tmux_socket: __dataclass__init__fields__16__annotation = __dataclass__init__fields__16__default,
            tmux_bin: __dataclass__init__fields__17__annotation = __dataclass__init__fields__17__default,
        ) -> __dataclass__None:
            if env is __dataclass__HAS_DEFAULT_FACTORY:
                env = __dataclass__init__fields__02__default_factory()
            __dataclass__object_setattr(self, 'argv', argv)
            __dataclass__object_setattr(self, 'transport', transport)
            __dataclass__object_setattr(self, 'env', env)
            __dataclass__object_setattr(self, 'rows', rows)
            __dataclass__object_setattr(self, 'cols', cols)
            __dataclass__object_setattr(self, 'term', term)
            __dataclass__object_setattr(self, 'analyzer', analyzer)
            __dataclass__object_setattr(self, 'prompt_pattern', prompt_pattern)
            __dataclass__object_setattr(self, 'busy_pattern', busy_pattern)
            __dataclass__object_setattr(self, 'permission_pattern', permission_pattern)
            __dataclass__object_setattr(self, 'log_parser', log_parser)
            __dataclass__object_setattr(self, 'log_root', log_root)
            __dataclass__object_setattr(self, 'screen_poll_interval_s', screen_poll_interval_s)
            __dataclass__object_setattr(self, 'log_poll_interval_s', log_poll_interval_s)
            __dataclass__object_setattr(self, 'quiescence_s', quiescence_s)
            __dataclass__object_setattr(self, 'startup_timeout_s', startup_timeout_s)
            __dataclass__object_setattr(self, 'tmux_socket', tmux_socket)
            __dataclass__object_setattr(self, 'tmux_bin', tmux_bin)

        __dataclass__set_cls_attr(__class__, '__init__', __init__, 'raise', set_qualname=True)

        @__dataclass___recursive_repr()
        def __repr__(self):
            parts = []
            parts.append(f"argv={self.argv!r}")
            parts.append(f"transport={self.transport!r}")
            parts.append(f"env={self.env!r}")
            parts.append(f"rows={self.rows!r}")
            parts.append(f"cols={self.cols!r}")
            parts.append(f"term={self.term!r}")
            parts.append(f"analyzer={self.analyzer!r}")
            parts.append(f"prompt_pattern={self.prompt_pattern!r}")
            parts.append(f"busy_pattern={self.busy_pattern!r}")
            parts.append(f"permission_pattern={self.permission_pattern!r}")
            parts.append(f"log_parser={self.log_parser!r}")
            parts.append(f"log_root={self.log_root!r}")
            parts.append(f"screen_poll_interval_s={self.screen_poll_interval_s!r}")
            parts.append(f"log_poll_interval_s={self.log_poll_interval_s!r}")
            parts.append(f"quiescence_s={self.quiescence_s!r}")
            parts.append(f"startup_timeout_s={self.startup_timeout_s!r}")
            parts.append(f"tmux_socket={self.tmux_socket!r}")
            parts.append(f"tmux_bin={self.tmux_bin!r}")
            return (
                f"{self.__class__.__qualname__}("
                f"{', '.join(parts)}"
                f")"
            )

        __dataclass__set_cls_attr(__class__, '__repr__', __repr__, 'raise', set_qualname=True)

    return _process_dataclass
