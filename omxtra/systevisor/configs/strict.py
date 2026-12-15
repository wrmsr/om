# @om-lite
# ruff: noqa: UP006 UP007 UP045
import collections.abc
import dataclasses as dc
import enum
import math
import typing as ta

from omcore.lite.reflect import get_optional_alias_arg
from omcore.lite.reflect import is_optional_alias

from .diagnostics import ConfigDiagnostic
from .diagnostics import ConfigDiagnosticSeverity
from .diagnostics import ConfigDiagnosticStage
from .models import RequirementConfig


##


_STRICT_TYPE_HINT_CACHE: ta.Dict[type, ta.Dict[str, ta.Any]] = {}


def _strict_type_hints(cls: type) -> ta.Mapping[str, ta.Any]:
    cached = _STRICT_TYPE_HINT_CACHE.get(cls)
    if cached is None:
        cached = ta.get_type_hints(cls)
        _STRICT_TYPE_HINT_CACHE[cls] = cached
    return cached


def _strict_origin(ann: ta.Any) -> ta.Any:
    return getattr(ann, '__origin__', None)


def _strict_args(ann: ta.Any) -> ta.Tuple[ta.Any, ...]:
    return tuple(getattr(ann, '__args__', ()))


def _strict_error(
        message: str,
        path: ta.Tuple[str, ...],
        errors: ta.List[ConfigDiagnostic],
) -> None:
    errors.append(ConfigDiagnostic(
        severity=ConfigDiagnosticSeverity.ERROR,
        stage=ConfigDiagnosticStage.UNMARSHAL,
        code='invalid_shape',
        message=message,
        object_path=path,
    ))


def _strict_check_any_finite(
        value: ta.Any,
        path: ta.Tuple[str, ...],
        errors: ta.List[ConfigDiagnostic],
) -> None:
    if isinstance(value, float) and not math.isfinite(value):
        _strict_error(f'non-finite float is not allowed: {value!r}', path, errors)
    elif isinstance(value, ta.Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                _strict_error(f'mapping key must be a string: {key!r}', path, errors)
                continue
            _strict_check_any_finite(item, (*path, key), errors)
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _strict_check_any_finite(item, (*path, str(index)), errors)


def _strict_check_requirement(
        value: ta.Any,
        path: ta.Tuple[str, ...],
        errors: ta.List[ConfigDiagnostic],
) -> None:
    if isinstance(value, str):
        return
    if not isinstance(value, ta.Mapping):
        _strict_error(f'expected string or requirement mapping, got {type(value).__name__}', path, errors)
        return
    for key in value:
        if not isinstance(key, str):
            _strict_error(f'requirement field name must be a string: {key!r}', path, errors)
            return
    unknown = sorted(set(value) - {'condition', 'follow'})
    if unknown:
        _strict_error(f'unknown requirement field(s): {", ".join(unknown)}', path, errors)
    if 'condition' not in value:
        _strict_error('a requirement needs a condition', path, errors)
    elif not isinstance(value['condition'], str):
        _strict_error(
            f'requirement condition must be a string, got {type(value["condition"]).__name__}',
            (*path, 'condition'),
            errors,
        )
    if 'follow' in value:
        follow = value['follow']
        if isinstance(follow, (str, bytes)) or not isinstance(follow, (list, tuple)):
            _strict_error(
                f'requirement follow must be a list of strings, got {type(follow).__name__}',
                (*path, 'follow'),
                errors,
            )
        else:
            for index, item in enumerate(follow):
                if not isinstance(item, str):
                    _strict_error(
                        f'requirement follow item must be a string, got {type(item).__name__}',
                        (*path, 'follow', str(index)),
                        errors,
                    )


def _strict_check_value(
        value: ta.Any,
        expected: ta.Any,
        path: ta.Tuple[str, ...],
        errors: ta.List[ConfigDiagnostic],
) -> None:
    if expected is ta.Any:
        _strict_check_any_finite(value, path, errors)
        return

    if is_optional_alias(expected):
        if value is None:
            return
        expected = get_optional_alias_arg(expected)

    if expected is RequirementConfig:
        _strict_check_requirement(value, path, errors)
        return

    if expected is bool:
        if not isinstance(value, bool):
            _strict_error(f'expected bool, got {type(value).__name__}', path, errors)
        return

    if expected is int:
        if isinstance(value, bool) or not isinstance(value, int):
            _strict_error(f'expected int, got {type(value).__name__}', path, errors)
        return

    if expected is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            _strict_error(f'expected number, got {type(value).__name__}', path, errors)
            return
        if not math.isfinite(float(value)):
            _strict_error(f'expected finite number, got {value!r}', path, errors)
        return

    if expected is str:
        if not isinstance(value, str):
            _strict_error(f'expected string, got {type(value).__name__}', path, errors)
        return

    if isinstance(expected, type) and issubclass(expected, enum.Enum):
        if not isinstance(value, str):
            _strict_error(f'expected {expected.__name__} string, got {type(value).__name__}', path, errors)
        return

    if isinstance(expected, type) and dc.is_dataclass(expected):
        if not isinstance(value, ta.Mapping):
            _strict_error(f'expected mapping for {expected.__name__}, got {type(value).__name__}', path, errors)
            return
        hints = _strict_type_hints(expected)
        fields = {field.name: field for field in dc.fields(expected)}
        for key in value:
            if not isinstance(key, str):
                _strict_error(f'mapping key must be a string: {key!r}', path, errors)
                continue
            if key not in fields:
                _strict_error(f'unknown field: {key!r}', (*path, key), errors)
                continue
            _strict_check_value(value[key], hints[key], (*path, key), errors)
        for name, field in fields.items():
            if (
                    name not in value and
                    field.default is dc.MISSING and
                    field.default_factory is dc.MISSING
            ):
                _strict_error(f'missing required field: {name!r}', (*path, name), errors)
        return

    origin = _strict_origin(expected)
    args = _strict_args(expected)

    if origin in (list, tuple, collections.abc.Sequence):
        if isinstance(value, (str, bytes)) or not isinstance(value, (list, tuple)):
            _strict_error(f'expected list, got {type(value).__name__}', path, errors)
            return
        if args:
            elem_type = args[0]
            for index, item in enumerate(value):
                _strict_check_value(item, elem_type, (*path, str(index)), errors)
        return

    if origin in (dict, collections.abc.Mapping):
        if not isinstance(value, ta.Mapping):
            _strict_error(f'expected mapping, got {type(value).__name__}', path, errors)
            return
        key_type = args[0] if len(args) >= 1 else str
        val_type = args[1] if len(args) >= 2 else ta.Any
        for key, item in value.items():
            if key_type is str and not isinstance(key, str):
                _strict_error(f'mapping key must be a string: {key!r}', path, errors)
                continue
            _strict_check_value(item, val_type, (*path, str(key)), errors)
        return


def validate_raw_config_shape(raw: ta.Any, root_type: type) -> ta.Tuple[ConfigDiagnostic, ...]:
    """
    Strictly validate raw parsed config data before omcore.lite.marshal unmarshals it.

    Prevents permissive coercions such as "false" -> True, "/bin/true" -> ('/', 'b', ...), "077" -> 77,
    True -> 1, and non-finite NaN/Inf floats from silently passing configuration compilation.
    """

    errors: ta.List[ConfigDiagnostic] = []
    _strict_check_value(raw, root_type, (), errors)
    return tuple(errors)
