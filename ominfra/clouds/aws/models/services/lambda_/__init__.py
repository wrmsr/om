# flake8: noqa: E501
# ruff: noqa: N801 S105
# fmt: off
# @om-generated
import typing as _ta  # noqa

from omcore import dataclasses as _dc  # noqa

from ... import base as _base  # noqa


_dc.init_package(
    globals(),
    codegen=True,
)


##


AcceleratorMemoryGB = _ta.NewType('AcceleratorMemoryGB', int)


class ApplicationLogLevel(_base.Enum):
    TRACE = 'TRACE'
    DEBUG = 'DEBUG'
    INFO = 'INFO'
    WARN = 'WARN'
    ERROR = 'ERROR'
    FATAL = 'FATAL'


class Architecture(_base.Enum):
    X86_64 = 'x86_64'
    ARM64 = 'arm64'


Arn = _ta.NewType('Arn', str)

CapacityProviderArn = _ta.NewType('CapacityProviderArn', str)

Description = _ta.NewType('Description', str)


class DirectS3Read(_base.Enum):
    ENABLED = 'ENABLED'
    DISABLED = 'DISABLED'
    AUTO = 'AUTO'


EnvironmentVariableName = _ta.NewType('EnvironmentVariableName', str)

EnvironmentVariableValue = _ta.NewType('EnvironmentVariableValue', str)

EphemeralStorageSize = _ta.NewType('EphemeralStorageSize', int)

ExecutionEnvironmentMemoryGiBPerVCpu = _ta.NewType('ExecutionEnvironmentMemoryGiBPerVCpu', float)

ExecutionTimeout = _ta.NewType('ExecutionTimeout', int)

FileSystemArn = _ta.NewType('FileSystemArn', str)

FunctionArn = _ta.NewType('FunctionArn', str)

FunctionRuntimeAlias = _ta.NewType('FunctionRuntimeAlias', str)

FunctionRuntimeArn = _ta.NewType('FunctionRuntimeArn', str)


class FunctionVersion(_base.Enum):
    ALL = 'ALL'


Handler = _ta.NewType('Handler', str)

KMSKeyArn = _ta.NewType('KMSKeyArn', str)


class LastUpdateStatus(_base.Enum):
    SUCCESSFUL = 'Successful'
    FAILED = 'Failed'
    IN_PROGRESS = 'InProgress'


LastUpdateStatusReason = _ta.NewType('LastUpdateStatusReason', str)


class LastUpdateStatusReasonCode(_base.Enum):
    ENI_LIMIT_EXCEEDED = 'EniLimitExceeded'
    INSUFFICIENT_ROLE_PERMISSIONS = 'InsufficientRolePermissions'
    INVALID_CONFIGURATION = 'InvalidConfiguration'
    INTERNAL_ERROR = 'InternalError'
    SUBNET_OUT_OF_IP_ADDRESSES = 'SubnetOutOfIPAddresses'
    INVALID_SUBNET = 'InvalidSubnet'
    INVALID_SECURITY_GROUP = 'InvalidSecurityGroup'
    IMAGE_DELETED = 'ImageDeleted'
    IMAGE_ACCESS_DENIED = 'ImageAccessDenied'
    INVALID_IMAGE = 'InvalidImage'
    KMS_KEY_ACCESS_DENIED = 'KMSKeyAccessDenied'
    KMS_KEY_NOT_FOUND = 'KMSKeyNotFound'
    INVALID_STATE_KMS_KEY = 'InvalidStateKMSKey'
    DISABLED_KMS_KEY = 'DisabledKMSKey'
    EFS_IO_ERROR = 'EFSIOError'
    EFS_MOUNT_CONNECTIVITY_ERROR = 'EFSMountConnectivityError'
    EFS_MOUNT_FAILURE = 'EFSMountFailure'
    EFS_MOUNT_TIMEOUT = 'EFSMountTimeout'
    INVALID_RUNTIME = 'InvalidRuntime'
    INVALID_ZIP_FILE_EXCEPTION = 'InvalidZipFileException'
    FUNCTION_ERROR = 'FunctionError'
    SERVICE_QUOTA_EXCEEDED_EXCEPTION = 'ServiceQuotaExceededException'
    VCPU_LIMIT_EXCEEDED = 'VcpuLimitExceeded'
    CAPACITY_PROVIDER_SCALING_LIMIT_EXCEEDED = 'CapacityProviderScalingLimitExceeded'
    INSUFFICIENT_CAPACITY = 'InsufficientCapacity'
    E_C2_REQUEST_LIMIT_EXCEEDED = 'EC2RequestLimitExceeded'
    FUNCTION_ERROR__INIT_TIMEOUT = 'FunctionError.InitTimeout'
    FUNCTION_ERROR__RUNTIME_INIT_ERROR = 'FunctionError.RuntimeInitError'
    FUNCTION_ERROR__EXTENSION_INIT_ERROR = 'FunctionError.ExtensionInitError'
    FUNCTION_ERROR__INVALID_ENTRY_POINT = 'FunctionError.InvalidEntryPoint'
    FUNCTION_ERROR__INVALID_WORKING_DIRECTORY = 'FunctionError.InvalidWorkingDirectory'
    FUNCTION_ERROR__PERMISSION_DENIED = 'FunctionError.PermissionDenied'
    FUNCTION_ERROR__TOO_MANY_EXTENSIONS = 'FunctionError.TooManyExtensions'
    FUNCTION_ERROR__INIT_RESOURCE_EXHAUSTED = 'FunctionError.InitResourceExhausted'
    DISALLOWED_BY_VPC_ENCRYPTION_CONTROL = 'DisallowedByVpcEncryptionControl'
    INCOMPATIBLE_ACCELERATOR_INSTANCE_TYPES = 'IncompatibleAcceleratorInstanceTypes'
    DEPENDENCY_ERROR = 'DependencyError'


LayerVersionArn = _ta.NewType('LayerVersionArn', str)

LocalMountPath = _ta.NewType('LocalMountPath', str)


class LogFormat(_base.Enum):
    JSON = 'JSON'
    TEXT = 'Text'


LogGroup = _ta.NewType('LogGroup', str)

MasterRegion = _ta.NewType('MasterRegion', str)

MaxListItems = _ta.NewType('MaxListItems', int)

MemorySize = _ta.NewType('MemorySize', int)

NameSpacedFunctionArn = _ta.NewType('NameSpacedFunctionArn', str)

NamespacedFunctionName = _ta.NewType('NamespacedFunctionName', str)

NullableBoolean = _ta.NewType('NullableBoolean', bool)


class PackageType(_base.Enum):
    ZIP = 'Zip'
    IMAGE = 'Image'


PerExecutionEnvironmentMaxConcurrency = _ta.NewType('PerExecutionEnvironmentMaxConcurrency', int)

ResourceArn = _ta.NewType('ResourceArn', str)

RetentionPeriodInDays = _ta.NewType('RetentionPeriodInDays', int)

RoleArn = _ta.NewType('RoleArn', str)


class Runtime(_base.Enum):
    NODEJS = 'nodejs'
    NODEJS4_3 = 'nodejs4.3'
    NODEJS6_10 = 'nodejs6.10'
    NODEJS8_10 = 'nodejs8.10'
    NODEJS10_X = 'nodejs10.x'
    NODEJS12_X = 'nodejs12.x'
    NODEJS14_X = 'nodejs14.x'
    NODEJS16_X = 'nodejs16.x'
    NODEJS18_X = 'nodejs18.x'
    NODEJS20_X = 'nodejs20.x'
    NODEJS22_X = 'nodejs22.x'
    NODEJS24_X = 'nodejs24.x'
    JAVA8 = 'java8'
    JAVA8_AL2 = 'java8.al2'
    JAVA11 = 'java11'
    JAVA17 = 'java17'
    JAVA21 = 'java21'
    JAVA25 = 'java25'
    PYTHON2_7 = 'python2.7'
    PYTHON3_6 = 'python3.6'
    PYTHON3_7 = 'python3.7'
    PYTHON3_8 = 'python3.8'
    PYTHON3_9 = 'python3.9'
    PYTHON3_10 = 'python3.10'
    PYTHON3_11 = 'python3.11'
    PYTHON3_12 = 'python3.12'
    PYTHON3_13 = 'python3.13'
    PYTHON3_14 = 'python3.14'
    DOTNETCORE1_0 = 'dotnetcore1.0'
    DOTNETCORE2_0 = 'dotnetcore2.0'
    DOTNETCORE2_1 = 'dotnetcore2.1'
    DOTNETCORE3_1 = 'dotnetcore3.1'
    DOTNET6 = 'dotnet6'
    DOTNET8 = 'dotnet8'
    DOTNET10 = 'dotnet10'
    NODEJS4_3_EDGE = 'nodejs4.3-edge'
    GO1_X = 'go1.x'
    RUBY2_5 = 'ruby2.5'
    RUBY2_7 = 'ruby2.7'
    RUBY3_2 = 'ruby3.2'
    RUBY3_3 = 'ruby3.3'
    RUBY3_4 = 'ruby3.4'
    RUBY4_0 = 'ruby4.0'
    PROVIDED = 'provided'
    PROVIDED_AL2 = 'provided.al2'
    PROVIDED_AL2023 = 'provided.al2023'
    NODEJS26_X = 'nodejs26.x'
    PYTHON3_15 = 'python3.15'
    JAVA8_AL2023 = 'java8.al2023'
    JAVA11_AL2023 = 'java11.al2023'
    JAVA17_AL2023 = 'java17.al2023'
    CUSTOM = 'custom'


RuntimeVersionArn = _ta.NewType('RuntimeVersionArn', str)

SecurityGroupId = _ta.NewType('SecurityGroupId', str)

SensitiveString = _ta.NewType('SensitiveString', str)


class SnapStartApplyOn(_base.Enum):
    PUBLISHED_VERSIONS = 'PublishedVersions'
    NONE = 'None'


class SnapStartOptimizationStatus(_base.Enum):
    ON = 'On'
    OFF = 'Off'


class State(_base.Enum):
    PENDING = 'Pending'
    ACTIVE = 'Active'
    INACTIVE = 'Inactive'
    FAILED = 'Failed'
    DEACTIVATING = 'Deactivating'
    DEACTIVATED = 'Deactivated'
    ACTIVE_NON_INVOCABLE = 'ActiveNonInvocable'
    DELETING = 'Deleting'


StateReason = _ta.NewType('StateReason', str)


class StateReasonCode(_base.Enum):
    IDLE = 'Idle'
    CREATING = 'Creating'
    RESTORING = 'Restoring'
    ENI_LIMIT_EXCEEDED = 'EniLimitExceeded'
    INSUFFICIENT_ROLE_PERMISSIONS = 'InsufficientRolePermissions'
    INVALID_CONFIGURATION = 'InvalidConfiguration'
    INTERNAL_ERROR = 'InternalError'
    SUBNET_OUT_OF_IP_ADDRESSES = 'SubnetOutOfIPAddresses'
    INVALID_SUBNET = 'InvalidSubnet'
    INVALID_SECURITY_GROUP = 'InvalidSecurityGroup'
    IMAGE_DELETED = 'ImageDeleted'
    IMAGE_ACCESS_DENIED = 'ImageAccessDenied'
    INVALID_IMAGE = 'InvalidImage'
    KMS_KEY_ACCESS_DENIED = 'KMSKeyAccessDenied'
    KMS_KEY_NOT_FOUND = 'KMSKeyNotFound'
    INVALID_STATE_KMS_KEY = 'InvalidStateKMSKey'
    DISABLED_KMS_KEY = 'DisabledKMSKey'
    EFS_IO_ERROR = 'EFSIOError'
    EFS_MOUNT_CONNECTIVITY_ERROR = 'EFSMountConnectivityError'
    EFS_MOUNT_FAILURE = 'EFSMountFailure'
    EFS_MOUNT_TIMEOUT = 'EFSMountTimeout'
    INVALID_RUNTIME = 'InvalidRuntime'
    INVALID_ZIP_FILE_EXCEPTION = 'InvalidZipFileException'
    FUNCTION_ERROR = 'FunctionError'
    SERVICE_QUOTA_EXCEEDED_EXCEPTION = 'ServiceQuotaExceededException'
    VCPU_LIMIT_EXCEEDED = 'VcpuLimitExceeded'
    CAPACITY_PROVIDER_SCALING_LIMIT_EXCEEDED = 'CapacityProviderScalingLimitExceeded'
    INSUFFICIENT_CAPACITY = 'InsufficientCapacity'
    E_C2_REQUEST_LIMIT_EXCEEDED = 'EC2RequestLimitExceeded'
    FUNCTION_ERROR__INIT_TIMEOUT = 'FunctionError.InitTimeout'
    FUNCTION_ERROR__RUNTIME_INIT_ERROR = 'FunctionError.RuntimeInitError'
    FUNCTION_ERROR__EXTENSION_INIT_ERROR = 'FunctionError.ExtensionInitError'
    FUNCTION_ERROR__INVALID_ENTRY_POINT = 'FunctionError.InvalidEntryPoint'
    FUNCTION_ERROR__INVALID_WORKING_DIRECTORY = 'FunctionError.InvalidWorkingDirectory'
    FUNCTION_ERROR__PERMISSION_DENIED = 'FunctionError.PermissionDenied'
    FUNCTION_ERROR__TOO_MANY_EXTENSIONS = 'FunctionError.TooManyExtensions'
    FUNCTION_ERROR__INIT_RESOURCE_EXHAUSTED = 'FunctionError.InitResourceExhausted'
    DISALLOWED_BY_VPC_ENCRYPTION_CONTROL = 'DisallowedByVpcEncryptionControl'
    DRAINING_DURABLE_EXECUTIONS = 'DrainingDurableExecutions'
    INCOMPATIBLE_ACCELERATOR_INSTANCE_TYPES = 'IncompatibleAcceleratorInstanceTypes'
    DEPENDENCY_ERROR = 'DependencyError'


SubnetId = _ta.NewType('SubnetId', str)


class SystemLogLevel(_base.Enum):
    DEBUG = 'DEBUG'
    INFO = 'INFO'
    WARN = 'WARN'


class TenantIsolationMode(_base.Enum):
    PER_TENANT = 'PER_TENANT'


class ThrottleReason(_base.Enum):
    CONCURRENT_INVOCATION_LIMIT_EXCEEDED = 'ConcurrentInvocationLimitExceeded'
    FUNCTION_INVOCATION_RATE_LIMIT_EXCEEDED = 'FunctionInvocationRateLimitExceeded'
    RESERVED_FUNCTION_CONCURRENT_INVOCATION_LIMIT_EXCEEDED = 'ReservedFunctionConcurrentInvocationLimitExceeded'
    RESERVED_FUNCTION_INVOCATION_RATE_LIMIT_EXCEEDED = 'ReservedFunctionInvocationRateLimitExceeded'
    CALLER_RATE_LIMIT_EXCEEDED = 'CallerRateLimitExceeded'
    CONCURRENT_SNAPSHOT_CREATE_LIMIT_EXCEEDED = 'ConcurrentSnapshotCreateLimitExceeded'
    CONCURRENT_JOB_LIMIT_EXCEEDED = 'ConcurrentJobLimitExceeded'


Timeout = _ta.NewType('Timeout', int)

Timestamp = _ta.NewType('Timestamp', str)


class TracingMode(_base.Enum):
    ACTIVE = 'Active'
    PASS_THROUGH = 'PassThrough'


Version = _ta.NewType('Version', str)

VpcId = _ta.NewType('VpcId', str)

WorkingDirectory = _ta.NewType('WorkingDirectory', str)


@_dc.dataclass(frozen=True, kw_only=True)
class AcceleratorConfig(
    _base.Shape,
    shape_name='AcceleratorConfig',
):
    accelerator_memory_size: AcceleratorMemoryGB = _dc.field(metadata=_base.field_metadata(
        member_name='AcceleratorMemorySize',
        shape_name='AcceleratorMemoryGB',
    ))


ArchitecturesList: _ta.TypeAlias = _ta.Sequence[Architecture]


@_dc.dataclass(frozen=True, kw_only=True)
class DeadLetterConfig(
    _base.Shape,
    shape_name='DeadLetterConfig',
):
    target_arn: ResourceArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='TargetArn',
        shape_name='ResourceArn',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class DurableConfig(
    _base.Shape,
    shape_name='DurableConfig',
):
    kms_key_arn: KMSKeyArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='KMSKeyArn',
        shape_name='KMSKeyArn',
    ))

    retention_period_in_days: RetentionPeriodInDays | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='RetentionPeriodInDays',
        shape_name='RetentionPeriodInDays',
    ))

    execution_timeout: ExecutionTimeout | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ExecutionTimeout',
        shape_name='ExecutionTimeout',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class EnvironmentError_(
    _base.Shape,
    shape_name='EnvironmentError',
):
    error_code: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ErrorCode',
        shape_name='String',
    ))

    message: SensitiveString | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Message',
        shape_name='SensitiveString',
    ))


EnvironmentVariables: _ta.TypeAlias = _ta.Mapping[EnvironmentVariableName, EnvironmentVariableValue]


@_dc.dataclass(frozen=True, kw_only=True)
class EphemeralStorage(
    _base.Shape,
    shape_name='EphemeralStorage',
):
    size: EphemeralStorageSize = _dc.field(metadata=_base.field_metadata(
        member_name='Size',
        shape_name='EphemeralStorageSize',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class FunctionRuntimeConfig(
    _base.Shape,
    shape_name='FunctionRuntimeConfig',
):
    runtime_arn: FunctionRuntimeArn = _dc.field(metadata=_base.field_metadata(
        member_name='RuntimeArn',
        shape_name='FunctionRuntimeArn',
    ))

    runtime_alias: FunctionRuntimeAlias = _dc.field(metadata=_base.field_metadata(
        member_name='RuntimeAlias',
        shape_name='FunctionRuntimeAlias',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class ImageConfigError(
    _base.Shape,
    shape_name='ImageConfigError',
):
    error_code: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ErrorCode',
        shape_name='String',
    ))

    message: SensitiveString | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Message',
        shape_name='SensitiveString',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class InvalidParameterValueException(
    _base.Shape,
    shape_name='InvalidParameterValueException',
):
    type: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Type',
        shape_name='String',
    ))

    message: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='message',
        shape_name='String',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class LambdaManagedInstancesCapacityProviderConfig(
    _base.Shape,
    shape_name='LambdaManagedInstancesCapacityProviderConfig',
):
    capacity_provider_arn: CapacityProviderArn = _dc.field(metadata=_base.field_metadata(
        member_name='CapacityProviderArn',
        shape_name='CapacityProviderArn',
    ))

    per_execution_environment_max_concurrency: PerExecutionEnvironmentMaxConcurrency | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='PerExecutionEnvironmentMaxConcurrency',
        shape_name='PerExecutionEnvironmentMaxConcurrency',
    ))

    execution_environment_memory_gib_per_vcpu: ExecutionEnvironmentMemoryGiBPerVCpu | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ExecutionEnvironmentMemoryGiBPerVCpu',
        shape_name='ExecutionEnvironmentMemoryGiBPerVCpu',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class Layer(
    _base.Shape,
    shape_name='Layer',
):
    arn: LayerVersionArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Arn',
        shape_name='LayerVersionArn',
    ))

    code_size: int | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='CodeSize',
        shape_name='Long',
    ))

    signing_profile_version_arn: Arn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SigningProfileVersionArn',
        shape_name='Arn',
    ))

    signing_job_arn: Arn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SigningJobArn',
        shape_name='Arn',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class ListFunctionsRequest(
    _base.Shape,
    shape_name='ListFunctionsRequest',
):
    master_region: MasterRegion | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='MasterRegion',
        serialization_name='MasterRegion',
        location='querystring',
        shape_name='MasterRegion',
    ))

    function_version: FunctionVersion | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='FunctionVersion',
        serialization_name='FunctionVersion',
        location='querystring',
        shape_name='FunctionVersion',
    ))

    marker: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Marker',
        serialization_name='Marker',
        location='querystring',
        shape_name='String',
    ))

    max_items: MaxListItems | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='MaxItems',
        serialization_name='MaxItems',
        location='querystring',
        shape_name='MaxListItems',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class LoggingConfig(
    _base.Shape,
    shape_name='LoggingConfig',
):
    log_format: LogFormat | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='LogFormat',
        shape_name='LogFormat',
    ))

    application_log_level: ApplicationLogLevel | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ApplicationLogLevel',
        shape_name='ApplicationLogLevel',
    ))

    system_log_level: SystemLogLevel | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SystemLogLevel',
        shape_name='SystemLogLevel',
    ))

    log_group: LogGroup | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='LogGroup',
        shape_name='LogGroup',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class RuntimeVersionError(
    _base.Shape,
    shape_name='RuntimeVersionError',
):
    error_code: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ErrorCode',
        shape_name='String',
    ))

    message: SensitiveString | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Message',
        shape_name='SensitiveString',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class S3FilesConfig(
    _base.Shape,
    shape_name='S3FilesConfig',
):
    direct_s3_read: DirectS3Read | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='DirectS3Read',
        shape_name='DirectS3Read',
    ))


SecurityGroupIds: _ta.TypeAlias = _ta.Sequence[SecurityGroupId]


@_dc.dataclass(frozen=True, kw_only=True)
class ServiceException(
    _base.Shape,
    shape_name='ServiceException',
):
    type: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Type',
        shape_name='String',
    ))

    message: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Message',
        shape_name='String',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class SnapStartResponse(
    _base.Shape,
    shape_name='SnapStartResponse',
):
    apply_on: SnapStartApplyOn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ApplyOn',
        shape_name='SnapStartApplyOn',
    ))

    optimization_status: SnapStartOptimizationStatus | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='OptimizationStatus',
        shape_name='SnapStartOptimizationStatus',
    ))


StringList: _ta.TypeAlias = _ta.Sequence[str]

SubnetIds: _ta.TypeAlias = _ta.Sequence[SubnetId]


@_dc.dataclass(frozen=True, kw_only=True)
class TenancyConfig(
    _base.Shape,
    shape_name='TenancyConfig',
):
    tenant_isolation_mode: TenantIsolationMode = _dc.field(metadata=_base.field_metadata(
        member_name='TenantIsolationMode',
        shape_name='TenantIsolationMode',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class TooManyRequestsException(
    _base.Shape,
    shape_name='TooManyRequestsException',
):
    retry_after_seconds: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='retryAfterSeconds',
        serialization_name='Retry-After',
        location='header',
        shape_name='String',
    ))

    type: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Type',
        shape_name='String',
    ))

    message: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='message',
        shape_name='String',
    ))

    reason: ThrottleReason | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Reason',
        shape_name='ThrottleReason',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class TracingConfigResponse(
    _base.Shape,
    shape_name='TracingConfigResponse',
):
    mode: TracingMode | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Mode',
        shape_name='TracingMode',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class CapacityProviderConfig(
    _base.Shape,
    shape_name='CapacityProviderConfig',
):
    lambda_managed_instances_capacity_provider_config: LambdaManagedInstancesCapacityProviderConfig = _dc.field(metadata=_base.field_metadata(
        member_name='LambdaManagedInstancesCapacityProviderConfig',
        shape_name='LambdaManagedInstancesCapacityProviderConfig',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class EnvironmentResponse(
    _base.Shape,
    shape_name='EnvironmentResponse',
):
    variables: EnvironmentVariables | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Variables',
        value_type=_base.MapValueType(EnvironmentVariableName, EnvironmentVariableValue),
        shape_name='EnvironmentVariables',
    ))

    error: EnvironmentError_ | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Error',
        shape_name='EnvironmentError',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class FileSystemConfig(
    _base.Shape,
    shape_name='FileSystemConfig',
):
    arn: FileSystemArn = _dc.field(metadata=_base.field_metadata(
        member_name='Arn',
        shape_name='FileSystemArn',
    ))

    local_mount_path: LocalMountPath = _dc.field(metadata=_base.field_metadata(
        member_name='LocalMountPath',
        shape_name='LocalMountPath',
    ))

    s3_files_config: S3FilesConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='S3FilesConfig',
        shape_name='S3FilesConfig',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class ImageConfig(
    _base.Shape,
    shape_name='ImageConfig',
):
    entry_point: StringList | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='EntryPoint',
        value_type=_base.ListValueType(str),
        shape_name='StringList',
    ))

    command: StringList | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Command',
        value_type=_base.ListValueType(str),
        shape_name='StringList',
    ))

    working_directory: WorkingDirectory | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='WorkingDirectory',
        shape_name='WorkingDirectory',
    ))


LayersReferenceList: _ta.TypeAlias = _ta.Sequence[Layer]


@_dc.dataclass(frozen=True, kw_only=True)
class RuntimeVersionConfig(
    _base.Shape,
    shape_name='RuntimeVersionConfig',
):
    runtime_version_arn: RuntimeVersionArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='RuntimeVersionArn',
        shape_name='RuntimeVersionArn',
    ))

    error: RuntimeVersionError | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Error',
        shape_name='RuntimeVersionError',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class VpcConfigResponse(
    _base.Shape,
    shape_name='VpcConfigResponse',
):
    subnet_ids: SubnetIds | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SubnetIds',
        value_type=_base.ListValueType(SubnetId),
        shape_name='SubnetIds',
    ))

    security_group_ids: SecurityGroupIds | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SecurityGroupIds',
        value_type=_base.ListValueType(SecurityGroupId),
        shape_name='SecurityGroupIds',
    ))

    vpc_id: VpcId | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='VpcId',
        shape_name='VpcId',
    ))

    ipv6_allowed_for_dual_stack: NullableBoolean | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Ipv6AllowedForDualStack',
        shape_name='NullableBoolean',
    ))


FileSystemConfigList: _ta.TypeAlias = _ta.Sequence[FileSystemConfig]


@_dc.dataclass(frozen=True, kw_only=True)
class ImageConfigResponse(
    _base.Shape,
    shape_name='ImageConfigResponse',
):
    image_config: ImageConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ImageConfig',
        shape_name='ImageConfig',
    ))

    error: ImageConfigError | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Error',
        shape_name='ImageConfigError',
    ))


@_dc.dataclass(frozen=True, kw_only=True)
class FunctionConfiguration(
    _base.Shape,
    shape_name='FunctionConfiguration',
):
    function_name: NamespacedFunctionName | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='FunctionName',
        shape_name='NamespacedFunctionName',
    ))

    function_arn: NameSpacedFunctionArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='FunctionArn',
        shape_name='NameSpacedFunctionArn',
    ))

    runtime: Runtime | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Runtime',
        shape_name='Runtime',
    ))

    role: RoleArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Role',
        shape_name='RoleArn',
    ))

    handler: Handler | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Handler',
        shape_name='Handler',
    ))

    code_size: int | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='CodeSize',
        shape_name='Long',
    ))

    description: Description | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Description',
        shape_name='Description',
    ))

    timeout: Timeout | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Timeout',
        shape_name='Timeout',
    ))

    memory_size: MemorySize | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='MemorySize',
        shape_name='MemorySize',
    ))

    last_modified: Timestamp | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='LastModified',
        shape_name='Timestamp',
    ))

    code_sha256: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='CodeSha256',
        shape_name='String',
    ))

    version: Version | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Version',
        shape_name='Version',
    ))

    vpc_config: VpcConfigResponse | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='VpcConfig',
        shape_name='VpcConfigResponse',
    ))

    dead_letter_config: DeadLetterConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='DeadLetterConfig',
        shape_name='DeadLetterConfig',
    ))

    environment: EnvironmentResponse | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Environment',
        shape_name='EnvironmentResponse',
    ))

    kms_key_arn: KMSKeyArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='KMSKeyArn',
        shape_name='KMSKeyArn',
    ))

    tracing_config: TracingConfigResponse | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='TracingConfig',
        shape_name='TracingConfigResponse',
    ))

    master_arn: FunctionArn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='MasterArn',
        shape_name='FunctionArn',
    ))

    revision_id: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='RevisionId',
        shape_name='String',
    ))

    layers: LayersReferenceList | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Layers',
        value_type=_base.ListValueType(Layer),
        shape_name='LayersReferenceList',
    ))

    state: State | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='State',
        shape_name='State',
    ))

    state_reason: StateReason | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='StateReason',
        shape_name='StateReason',
    ))

    state_reason_code: StateReasonCode | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='StateReasonCode',
        shape_name='StateReasonCode',
    ))

    last_update_status: LastUpdateStatus | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='LastUpdateStatus',
        shape_name='LastUpdateStatus',
    ))

    last_update_status_reason: LastUpdateStatusReason | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='LastUpdateStatusReason',
        shape_name='LastUpdateStatusReason',
    ))

    last_update_status_reason_code: LastUpdateStatusReasonCode | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='LastUpdateStatusReasonCode',
        shape_name='LastUpdateStatusReasonCode',
    ))

    file_system_configs: FileSystemConfigList | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='FileSystemConfigs',
        value_type=_base.ListValueType(FileSystemConfig),
        shape_name='FileSystemConfigList',
    ))

    signing_profile_version_arn: Arn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SigningProfileVersionArn',
        shape_name='Arn',
    ))

    signing_job_arn: Arn | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SigningJobArn',
        shape_name='Arn',
    ))

    package_type: PackageType | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='PackageType',
        shape_name='PackageType',
    ))

    image_config_response: ImageConfigResponse | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ImageConfigResponse',
        shape_name='ImageConfigResponse',
    ))

    architectures: ArchitecturesList | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Architectures',
        value_type=_base.ListValueType(Architecture),
        shape_name='ArchitecturesList',
    ))

    ephemeral_storage: EphemeralStorage | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='EphemeralStorage',
        shape_name='EphemeralStorage',
    ))

    snap_start: SnapStartResponse | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='SnapStart',
        shape_name='SnapStartResponse',
    ))

    runtime_version_config: RuntimeVersionConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='RuntimeVersionConfig',
        shape_name='RuntimeVersionConfig',
    ))

    logging_config: LoggingConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='LoggingConfig',
        shape_name='LoggingConfig',
    ))

    tenancy_config: TenancyConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='TenancyConfig',
        shape_name='TenancyConfig',
    ))

    capacity_provider_config: CapacityProviderConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='CapacityProviderConfig',
        shape_name='CapacityProviderConfig',
    ))

    config_sha256: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='ConfigSha256',
        shape_name='String',
    ))

    durable_config: DurableConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='DurableConfig',
        shape_name='DurableConfig',
    ))

    runtime_config: FunctionRuntimeConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='RuntimeConfig',
        shape_name='FunctionRuntimeConfig',
    ))

    accelerator_config: AcceleratorConfig | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='AcceleratorConfig',
        shape_name='AcceleratorConfig',
    ))


FunctionList: _ta.TypeAlias = _ta.Sequence[FunctionConfiguration]


@_dc.dataclass(frozen=True, kw_only=True)
class ListFunctionsResponse(
    _base.Shape,
    shape_name='ListFunctionsResponse',
):
    next_marker: str | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='NextMarker',
        shape_name='String',
    ))

    functions: FunctionList | None = _dc.field(default=None, metadata=_base.field_metadata(
        member_name='Functions',
        value_type=_base.ListValueType(FunctionConfiguration),
        shape_name='FunctionList',
    ))


ALL_SHAPES: frozenset[type[_base.Shape]] = frozenset([
    AcceleratorConfig,
    CapacityProviderConfig,
    DeadLetterConfig,
    DurableConfig,
    EnvironmentError_,
    EnvironmentResponse,
    EphemeralStorage,
    FileSystemConfig,
    FunctionConfiguration,
    FunctionRuntimeConfig,
    ImageConfig,
    ImageConfigError,
    ImageConfigResponse,
    InvalidParameterValueException,
    LambdaManagedInstancesCapacityProviderConfig,
    Layer,
    ListFunctionsRequest,
    ListFunctionsResponse,
    LoggingConfig,
    RuntimeVersionConfig,
    RuntimeVersionError,
    S3FilesConfig,
    ServiceException,
    SnapStartResponse,
    TenancyConfig,
    TooManyRequestsException,
    TracingConfigResponse,
    VpcConfigResponse,
])


##


LIST_FUNCTIONS = _base.Operation(
    name='ListFunctions',
    input=ListFunctionsRequest,
    output=ListFunctionsResponse,
    errors=[
        InvalidParameterValueException,
        ServiceException,
        TooManyRequestsException,
    ],
    http_method='GET',
    http_request_uri='/2015-03-31/functions',
    http_response_code=200,
)


ALL_OPERATIONS: frozenset[_base.Operation] = frozenset([
    LIST_FUNCTIONS,
])
