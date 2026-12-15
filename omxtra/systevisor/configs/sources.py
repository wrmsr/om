# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import dataclasses as dc
import json
import os
import os.path
import typing as ta

from omcore.configs.formats import TomlConfigLoader
from omcore.configs.formats import YamlConfigLoader
from omcore.formats.yaml.goyaml.backend import GoyamlYamlBackend
from omcore.formats.yaml.goyaml.decoding import ImmediateYamlBytesReader
from omcore.formats.yaml.goyaml.decoding import YamlDecoder
from omcore.formats.yaml.goyaml.errors import EofYamlError
from omcore.formats.yaml.goyaml.errors import YamlError
from omcore.lite.abstract import Abstract


##


_CONFIG_SOURCE_EXTENSIONS = frozenset({'.json', '.toml', '.yaml', '.yml'})


class GoyamlConfigLoader(YamlConfigLoader):
    # Pinned rather than left to the default backend search: the amalgamated artifact has no package for the default
    # goyaml backend to be imported relative to, and a config must not parse differently when pyyaml is installed.
    backend = GoyamlYamlBackend()


_CONFIG_TOML_LOADER = TomlConfigLoader()


@dc.dataclass(frozen=True)
class ConfigSourceDocument:
    path: str
    data: ta.Mapping[str, ta.Any]


@dc.dataclass(frozen=True)
class ConfigProvenance:
    object_path: ta.Sequence[str]
    source: str


class ConfigSourceError(Exception):
    def __init__(self, path: str, message: str) -> None:
        super().__init__(message)

        self.path = path
        self.message = message


class ConfigMergeError(Exception):
    def __init__(self, object_path: ta.Sequence[str], first_source: str, second_source: str) -> None:
        super().__init__('.'.join(object_path))

        self.object_path = tuple(object_path)
        self.first_source = first_source
        self.second_source = second_source


def _config_source_extension(path: str) -> str:
    # Use splitext on the basename so multi-dot names (app.prod.yml), dotfiles (.systevisor.yml), and uppercase
    # extensions (CONFIG.YML) all resolve by their final extension.
    _, ext = os.path.splitext(os.path.basename(path))
    return ext.lower()


def _config_json_object_pairs(pairs: ta.List[ta.Tuple[str, ta.Any]]) -> ta.Dict[str, ta.Any]:
    result: ta.Dict[str, ta.Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON key: {key!r}')
        result[key] = value
    return result


def _config_json_reject_constant(token: str) -> ta.NoReturn:
    raise ValueError(f'non-standard JSON constant is not allowed: {token!r}')


def _config_parse_json(text: str) -> ta.Any:
    return json.loads(
        text,
        object_pairs_hook=_config_json_object_pairs,
        parse_constant=_config_json_reject_constant,
    )


def _config_parse_yaml(text: str) -> ta.Any:
    decoder = YamlDecoder(ImmediateYamlBytesReader(text.encode('utf-8')))
    docs: ta.List[ta.Any] = []
    while True:
        value = decoder.decode()
        if isinstance(value, EofYamlError):
            break
        if isinstance(value, YamlError):
            raise value
        docs.append(value)
    if not docs:
        return {}
    if len(docs) > 1:
        raise ValueError('multi-document YAML is not supported')
    if docs[0] is None:
        return {}
    return docs[0]


def _config_parse_toml(text: str) -> ta.Any:
    return _CONFIG_TOML_LOADER.load_str(text).as_map()


def discover_config_files(paths: ta.Iterable[str], *, recursive: bool = False) -> ta.Sequence[str]:
    discovered: ta.List[str] = []
    seen: ta.Set[str] = set()

    for input_path in paths:
        path = os.path.abspath(input_path)
        if os.path.isfile(path):
            if _config_source_extension(path) not in _CONFIG_SOURCE_EXTENSIONS:
                raise ConfigSourceError(path, 'unsupported config source extension')
            candidates = [path]
        elif os.path.isdir(path):
            if recursive:
                candidates = []

                def on_walk_error(exc: OSError) -> None:
                    raise ConfigSourceError(exc.filename or path, str(exc)) from exc

                for directory, directory_names, file_names in os.walk(path, onerror=on_walk_error):
                    directory_names.sort()
                    candidates.extend(os.path.join(directory, file_name) for file_name in sorted(file_names))
            else:
                try:
                    entries = sorted(os.listdir(path))
                except OSError as exc:
                    raise ConfigSourceError(path, str(exc)) from exc
                candidates = [os.path.join(path, file_name) for file_name in entries]
        else:
            raise ConfigSourceError(path, 'config source does not exist')

        for candidate in candidates:
            if not os.path.isfile(candidate):
                continue
            if _config_source_extension(candidate) not in _CONFIG_SOURCE_EXTENSIONS:
                continue
            canonical = os.path.realpath(candidate)
            if canonical in seen:
                continue
            seen.add(canonical)
            discovered.append(candidate)

    return tuple(discovered)


def load_config_document(path: str) -> ConfigSourceDocument:
    ext = _config_source_extension(path)
    if ext not in _CONFIG_SOURCE_EXTENSIONS:
        raise ConfigSourceError(path, f'unsupported config source extension: {ext!r}')
    try:
        with open(path, encoding='utf-8') as handle:
            text = handle.read()
        if ext == '.json':
            parsed = _config_parse_json(text)
        elif ext == '.toml':
            parsed = _config_parse_toml(text)
        else:
            parsed = _config_parse_yaml(text)
    except ConfigSourceError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ConfigSourceError(path, str(exc) or type(exc).__name__) from exc

    if not isinstance(parsed, ta.Mapping):
        raise ConfigSourceError(path, f'configuration root must be a mapping, got {type(parsed).__name__}')

    return ConfigSourceDocument(path=path, data=dict(parsed))


class ConfigSourceLoader(Abstract):
    @abc.abstractmethod
    def discover(self, paths: ta.Iterable[str], *, recursive: bool = False) -> ta.Sequence[str]:
        raise NotImplementedError

    @abc.abstractmethod
    def load(self, path: str) -> ConfigSourceDocument:
        raise NotImplementedError


class FileConfigSourceLoader(ConfigSourceLoader):
    def discover(self, paths: ta.Iterable[str], *, recursive: bool = False) -> ta.Sequence[str]:
        return discover_config_files(paths, recursive=recursive)

    def load(self, path: str) -> ConfigSourceDocument:
        return load_config_document(path)


def _config_sources_record_provenance(
        value: ta.Any,
        object_path: ta.Tuple[str, ...],
        source: str,
        provenance: ta.MutableMapping[ta.Tuple[str, ...], str],
) -> None:
    if isinstance(value, dict):
        if not value:
            provenance[object_path] = source
        for key, child in value.items():
            _config_sources_record_provenance(child, (*object_path, str(key)), source, provenance)
    else:
        provenance[object_path] = source


def _config_sources_merge_value(
        target: ta.MutableMapping[str, ta.Any],
        value: ta.Mapping[str, ta.Any],
        object_path: ta.Tuple[str, ...],
        source: str,
        provenance: ta.MutableMapping[ta.Tuple[str, ...], str],
) -> None:
    for key, incoming in value.items():
        if not isinstance(key, str):
            raise TypeError(f'config mapping key must be a string at {object_path!r}: {key!r}')

        child_path = (*object_path, key)
        if key not in target:
            if isinstance(incoming, dict):
                child: ta.MutableMapping[str, ta.Any] = {}
                target[key] = child
                _config_sources_merge_value(child, incoming, child_path, source, provenance)
                if not incoming:
                    provenance[child_path] = source
            else:
                target[key] = incoming
                _config_sources_record_provenance(incoming, child_path, source, provenance)
            continue

        current = target[key]
        if isinstance(current, dict) and isinstance(incoming, dict):
            _config_sources_merge_value(current, incoming, child_path, source, provenance)
            continue

        first_source = provenance.get(child_path)
        if first_source is None:
            first_source = next(
                (
                    value_source
                    for value_path, value_source in provenance.items()
                    if value_path[:len(child_path)] == child_path
                ),
                '<unknown>',
            )
        raise ConfigMergeError(child_path, first_source, source)


def merge_config_documents(
        documents: ta.Iterable[ConfigSourceDocument],
) -> ta.Tuple[ta.Mapping[str, ta.Any], ta.Sequence[ConfigProvenance]]:
    merged: ta.MutableMapping[str, ta.Any] = {}
    provenance: ta.MutableMapping[ta.Tuple[str, ...], str] = {}
    for document in documents:
        _config_sources_merge_value(merged, document.data, (), document.path, provenance)

    return (
        dict(merged),
        tuple(
            ConfigProvenance(object_path=object_path, source=source)
            for object_path, source in sorted(provenance.items())
        ),
    )
