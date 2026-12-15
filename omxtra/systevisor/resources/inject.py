# @om-lite
# ruff: noqa: UP006 UP007 UP045
import typing as ta

from omcore.lite.inject import InjectorBindingOrBindings
from omcore.lite.inject import InjectorBindings
from omcore.lite.inject import inj

from ..configs.participants import ConfigParticipant
from ..handoff.spi import HandoffParticipant
from ..runtime.proc_spec import ChildModifier
from .cgroups import CgroupFs
from .cgroups import CgroupManager
from .cgroups import SystemCgroupFs
from .namespaces import LinuxNamespaceBackend
from .namespaces import NamespaceBackend
from .namespaces import NamespaceChildModifier
from .runtime import ResourceObserver
from .sampling import ProcessResourceSampler
from .sampling import SystemProcessResourceSampler
from .sockets import InheritedSocketChildModifier
from .sockets import InheritedSocketRegistry


##


def _resources_inject_provide_socket_registry() -> InheritedSocketRegistry:
    return InheritedSocketRegistry()


def _resources_inject_provide_cgroup_manager(
        cgroup_fs: CgroupFs,
) -> CgroupManager:
    return CgroupManager(cgroup_fs)


def bind_resources() -> InjectorBindings:
    bindings: ta.List[InjectorBindingOrBindings] = [
        inj.bind(SystemCgroupFs, singleton=True),
        inj.bind(CgroupFs, to_key=SystemCgroupFs),
        inj.bind(_resources_inject_provide_cgroup_manager, singleton=True),
        inj.bind(ChildModifier, to_key=CgroupManager, array=True),
        inj.bind(HandoffParticipant, to_key=CgroupManager, array=True),

        inj.bind(LinuxNamespaceBackend, singleton=True),
        inj.bind(NamespaceBackend, to_key=LinuxNamespaceBackend),
        inj.bind(NamespaceChildModifier, singleton=True),
        inj.bind(ChildModifier, to_key=NamespaceChildModifier, array=True),

        inj.bind(_resources_inject_provide_socket_registry, singleton=True),
        inj.bind(HandoffParticipant, to_key=InheritedSocketRegistry, array=True),
        inj.bind(InheritedSocketChildModifier, singleton=True),
        inj.bind(ChildModifier, to_key=InheritedSocketChildModifier, array=True),

        inj.bind(SystemProcessResourceSampler, singleton=True),
        inj.bind(ProcessResourceSampler, to_key=SystemProcessResourceSampler),

        inj.bind(ResourceObserver, singleton=True),
        inj.bind(ConfigParticipant, to_key=ResourceObserver, array=True),
    ]
    return inj.as_bindings(*bindings)
