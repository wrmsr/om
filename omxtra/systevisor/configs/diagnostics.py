# ruff: noqa: UP006 UP007 UP045
import dataclasses as dc
import enum
import typing as ta


##


class ConfigDiagnosticSeverity(enum.Enum):
    ERROR = 'error'
    WARNING = 'warning'


class ConfigDiagnosticStage(enum.Enum):
    DISCOVERY = 'discovery'
    PARSE = 'parse'
    MERGE = 'merge'
    UNMARSHAL = 'unmarshal'
    VALIDATE = 'validate'
    PREPARE = 'prepare'


@dc.dataclass(frozen=True)
class ConfigDiagnostic:
    severity: ConfigDiagnosticSeverity
    stage: ConfigDiagnosticStage
    code: str
    message: str
    source: ta.Optional[str] = None
    object_path: ta.Sequence[str] = ()


class ConfigCompileError(Exception):
    pass
