# @om-lite
# ruff: noqa: FURB188 UP006 UP007 UP045
import signal


##


class SignalNameError(ValueError):
    pass


def parse_signal_name(value: str) -> int:
    if not value or not value.strip():
        raise SignalNameError(value)
    name = value.upper()
    if not name.startswith('SIG'):
        name = f'SIG{name}'
    sig = signal.Signals.__members__.get(name)
    if sig is None or int(sig) <= 0:
        raise SignalNameError(value)
    return int(sig)


def normalize_signal_name(value: str) -> str:
    signal_number = parse_signal_name(value)
    name = signal.Signals(signal_number).name
    return name[3:] if name.startswith('SIG') else name


def signal_is_catchable(value: str) -> bool:
    signal_number = parse_signal_name(value)
    return signal_number not in {signal.SIGKILL, signal.SIGSTOP}
