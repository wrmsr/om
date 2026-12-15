# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc
import dataclasses as dc
import typing as ta

from omcore.lite.abstract import Abstract

from .diagnostics import ConfigDiagnostic
from .diagnostics import ConfigDiagnosticSeverity
from .diagnostics import ConfigDiagnosticStage
from .marshal import unmarshal_config
from .models import Config
from .snapshots import ConfigSnapshot
from .snapshots import build_config_snapshot
from .sources import ConfigMergeError
from .sources import ConfigProvenance
from .sources import ConfigSourceDocument
from .sources import ConfigSourceError
from .sources import ConfigSourceLoader
from .sources import FileConfigSourceLoader
from .sources import merge_config_documents
from .strict import validate_raw_config_shape
from .validation import validate_config
from .validation_common import attach_provenance


##


@dc.dataclass(frozen=True)
class ConfigCompileResult:
    snapshot: ta.Optional[ConfigSnapshot]
    diagnostics: ta.Sequence[ConfigDiagnostic]
    discovered_paths: ta.Sequence[str]

    @property
    def is_valid(self) -> bool:
        return self.snapshot is not None


class ConfigCompiler(Abstract):
    @abc.abstractmethod
    def compile(self, paths: ta.Iterable[str], *, recursive: bool = False) -> ConfigCompileResult:
        raise NotImplementedError

    @abc.abstractmethod
    def compile_raw(
            self,
            raw: ta.Mapping[str, ta.Any],
            *,
            source_paths: ta.Sequence[str] = (),
            provenance: ta.Sequence[ConfigProvenance] = (),
    ) -> ConfigCompileResult:
        raise NotImplementedError


class DefaultConfigCompiler(ConfigCompiler):
    def __init__(self, source_loader: ta.Optional[ConfigSourceLoader] = None) -> None:
        super().__init__()

        self._source_loader = source_loader if source_loader is not None else FileConfigSourceLoader()

    def compile_raw(
            self,
            raw: ta.Mapping[str, ta.Any],
            *,
            source_paths: ta.Sequence[str] = (),
            provenance: ta.Sequence[ConfigProvenance] = (),
    ) -> ConfigCompileResult:
        discovered = tuple(source_paths)
        shape_errors = validate_raw_config_shape(raw, Config)
        if shape_errors:
            return ConfigCompileResult(
                snapshot=None,
                diagnostics=attach_provenance(shape_errors, provenance),
                discovered_paths=discovered,
            )

        try:
            config: Config = unmarshal_config(raw, Config)
        except Exception as exc:  # noqa: BLE001
            diagnostics = (ConfigDiagnostic(
                severity=ConfigDiagnosticSeverity.ERROR,
                stage=ConfigDiagnosticStage.UNMARSHAL,
                code='invalid_shape',
                message=f'{type(exc).__name__}: {exc}',
            ),)
            return ConfigCompileResult(
                snapshot=None,
                diagnostics=attach_provenance(diagnostics, provenance),
                discovered_paths=discovered,
            )

        validation_errors = validate_config(config)
        if validation_errors:
            return ConfigCompileResult(
                snapshot=None,
                diagnostics=attach_provenance(validation_errors, provenance),
                discovered_paths=discovered,
            )

        return ConfigCompileResult(
            snapshot=build_config_snapshot(config, discovered, provenance, raw_config=raw),
            diagnostics=(),
            discovered_paths=discovered,
        )

    def compile(self, paths: ta.Iterable[str], *, recursive: bool = False) -> ConfigCompileResult:
        diagnostics: ta.List[ConfigDiagnostic] = []
        try:
            discovered_paths = self._source_loader.discover(paths, recursive=recursive)
        except ConfigSourceError as exc:
            diagnostics.append(ConfigDiagnostic(
                severity=ConfigDiagnosticSeverity.ERROR,
                stage=ConfigDiagnosticStage.DISCOVERY,
                code='source_not_found',
                message=exc.message,
                source=exc.path,
            ))
            return ConfigCompileResult(snapshot=None, diagnostics=tuple(diagnostics), discovered_paths=())

        documents: ta.List[ConfigSourceDocument] = []
        for discovered_path in discovered_paths:
            try:
                documents.append(self._source_loader.load(discovered_path))
            except ConfigSourceError as exc:
                diagnostics.append(ConfigDiagnostic(
                    severity=ConfigDiagnosticSeverity.ERROR,
                    stage=ConfigDiagnosticStage.PARSE,
                    code='parse_error',
                    message=exc.message,
                    source=exc.path,
                ))
        if diagnostics:
            return ConfigCompileResult(
                snapshot=None,
                diagnostics=tuple(diagnostics),
                discovered_paths=discovered_paths,
            )

        try:
            merged, provenance = merge_config_documents(documents)
        except ConfigMergeError as exc:
            diagnostics.append(ConfigDiagnostic(
                severity=ConfigDiagnosticSeverity.ERROR,
                stage=ConfigDiagnosticStage.MERGE,
                code='duplicate_definition',
                message=f'configuration value was defined by both {exc.first_source!r} and {exc.second_source!r}',
                source=exc.second_source,
                object_path=exc.object_path,
            ))
            return ConfigCompileResult(
                snapshot=None,
                diagnostics=tuple(diagnostics),
                discovered_paths=discovered_paths,
            )
        except (TypeError, ValueError) as exc:
            diagnostics.append(ConfigDiagnostic(
                severity=ConfigDiagnosticSeverity.ERROR,
                stage=ConfigDiagnosticStage.MERGE,
                code='invalid_mapping',
                message=str(exc),
            ))
            return ConfigCompileResult(
                snapshot=None,
                diagnostics=tuple(diagnostics),
                discovered_paths=discovered_paths,
            )

        return self.compile_raw(
            merged,
            source_paths=discovered_paths,
            provenance=provenance,
        )
