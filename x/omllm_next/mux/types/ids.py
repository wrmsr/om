import uuid

from omcore import check


##


def new_session_id() -> str:
    return str(uuid.uuid7())


def new_item_id() -> str:
    return str(uuid.uuid7())


def new_permission_id() -> str:
    return str(uuid.uuid7())


def short_id(raw_id: str, length: int = 8) -> str:
    """Return a short random-biased suffix suitable for UUIDv7 display (whose prefix is timestamp-shared)."""

    check.non_empty_str(raw_id)
    cleaned = raw_id.replace('-', '')
    return cleaned[-length:]
