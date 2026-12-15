"""
Arbitrary blackbox TUI coding harness with NO ACP and NO JSONL log files.

Exists to exercise and verify `omllm.mux`'s pure VT100 terminal screen-scraping, state detection, screen-diff output
extraction, and interactive approval handling on unknown third-party harnesses.
"""
import argparse
import signal
import sys
import time


##


def _emit(s: str) -> None:
    sys.stdout.write(s)
    sys.stdout.flush()


def _run_blackbox(*, delay_s: float) -> None:
    interrupted = False

    def _on_sigint(_signum, _frame) -> None:
        nonlocal interrupted
        interrupted = True

    signal.signal(signal.SIGINT, _on_sigint)

    _emit('\x1b]2;Blackbox Agent\x07')
    _emit('\x1b[1;35mBlackbox Agent TUI\x1b[0m (no ACP, no JSONL)\n')
    _emit('blackbox> ')

    turn = 0
    while True:
        interrupted = False
        try:
            line = sys.stdin.readline()
        except KeyboardInterrupt:
            _emit('\n(interrupted)\nblackbox> ')
            continue
        if line == '':
            break
        prompt = line.strip()
        if not prompt:
            _emit('blackbox> ')
            continue
        if prompt in ('/quit', 'exit'):
            _emit('Shutting down blackbox.\n')
            break

        turn += 1
        low = prompt.lower()
        _emit('\n\x1b[33m\u280b Working...\x1b[0m\n')
        time.sleep(delay_s)
        _emit('\x1b[1A\r\x1b[2K')
        if interrupted:
            _emit('Cancelled.\nblackbox> ')
            continue

        if any(k in low for k in ('approve', 'confirm', 'permission')):
            _emit('Confirm dangerous action? [y/n] ')
            ans = sys.stdin.readline()
            if ans == '':
                break
            _emit('\x1b[1A\r\x1b[2K')
            if ans.strip().lower().startswith('y'):
                _emit(f'Blackbox confirmed and completed turn {turn} for: {prompt}\n')
            else:
                _emit(f'Blackbox cancelled action on turn {turn}.\n')
        else:
            _emit(f'Blackbox response #{turn}: analyzed "{prompt}" purely via terminal output.\n')

        _emit('blackbox> ')


def _main() -> None:
    parser = argparse.ArgumentParser(description='Fake blackbox TUI harness (no ACP, no JSONL).')
    parser.add_argument('--delay', type=float, default=0.04)
    args = parser.parse_args()
    _run_blackbox(delay_s=args.delay)


if __name__ == '__main__':
    _main()
