##


class MuxError(Exception):
    pass


class SessionNotFoundError(MuxError):
    def __init__(self, session_ref: str) -> None:
        super().__init__(f'Session not found: {session_ref}')

        self.session_ref = session_ref


class SessionAlreadyExistsError(MuxError):
    def __init__(self, name: str) -> None:
        super().__init__(f'Session already exists: {name}')

        self.name = name


class SessionBusyError(MuxError):
    def __init__(self, session_id: str) -> None:
        super().__init__(f'Session is busy: {session_id}')

        self.session_id = session_id


class SessionStateError(MuxError):
    def __init__(self, session_id: str, state: str, action: str) -> None:
        super().__init__(f'Cannot {action} session {session_id} in state {state}')

        self.session_id = session_id
        self.state = state
        self.action = action


class PermissionNotFoundError(MuxError):
    def __init__(self, permission_id: str) -> None:
        super().__init__(f'Permission request not found: {permission_id}')

        self.permission_id = permission_id


class PresetNotFoundError(MuxError):
    def __init__(self, preset_name: str) -> None:
        super().__init__(f'Harness preset not found: {preset_name}')

        self.preset_name = preset_name


class DriverError(MuxError):
    pass


class DockerError(MuxError):
    pass


class TelegramError(MuxError):
    pass
