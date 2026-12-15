# @om-lite
# ruff: noqa: UP006 UP007 UP045
import abc

from omcore.lite.abstract import Abstract

from ..configs.models import ScheduleActionConfig


##


class ScheduleTriggerSink(Abstract):
    """Narrow boundary through which the scheduler queries and triggers control actions."""

    @abc.abstractmethod
    def is_operation_pending(self, operation_id: str) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def trigger_schedule_action(self, action: ScheduleActionConfig) -> str:
        """Execute a scheduled action and return the resulting operation id."""

        raise NotImplementedError
