import os.path
import pickle
import tempfile
import threading
import typing as ta

import pytest

from .. import pyio as _pyio


pyio: ta.Any = _pyio
_IOBase: ta.Any = pyio.IOBase
_RawIOBase: ta.Any = pyio.RawIOBase
_BufferedIOBase: ta.Any = pyio.BufferedIOBase


##


def test_iobase_readline_respects_size_with_peek():
    class ShortReadStream(_IOBase):
        def __init__(self, data: bytes) -> None:
            self._data = data
            self._pos = 0

        def peek(self, size: int = 0) -> bytes:
            return self._data[self._pos:]

        def read(self, size: int = -1) -> bytes:
            if size < 0:
                size = len(self._data) - self._pos
            # First read returns a short chunk so readline loops and calls nreadahead() again.
            if self._pos == 0:
                size = min(size, 2)
            out = self._data[self._pos:self._pos + size]
            self._pos += len(out)
            return out

    s = ShortReadStream(b'abcdefghij\n')
    assert s.readline(5) == b'abcde'
    assert s.readline() == b'fghij\n'


def test_rawiobase_read_and_readall():
    class ChunkedRaw(_RawIOBase):
        def __init__(self, chunks: list[bytes]) -> None:
            self._chunks = list(chunks)

        def readable(self) -> bool:
            return True

        def readinto(self, b: bytearray) -> int:
            if not self._chunks:
                return 0
            chunk = self._chunks.pop(0)
            n = min(len(b), len(chunk))
            b[:n] = chunk[:n]
            if n < len(chunk):
                self._chunks.insert(0, chunk[n:])
            return n

    r = ChunkedRaw([b'hello ', b'world'])
    assert r.read(4) == b'hell'
    assert r.readall() == b'o world'
    assert r.readall() == b''


##


def test_bytesio_pickle_and_locking():
    bio = pyio.BytesIO(b'hello world')
    assert bio.read(3) == b'hel'

    state = bio.__getstate__()
    assert '_lock' not in state

    restored = pickle.loads(pickle.dumps(bio))  # noqa: S301
    assert restored.tell() == 3
    assert restored.read() == b'lo world'
    assert restored.seek(-5, 2) == 6
    assert restored.read(2) == b'wo'
    assert restored.seek(-1, 1) == 7
    assert restored.truncate(8) == 8
    assert restored.getvalue() == b'hello wo'


def test_bytesio_concurrent_ops():
    bio = pyio.BytesIO(b'0123456789' * 10)
    errors: list[BaseException] = []

    def worker(i: int) -> None:
        try:
            for _ in range(50):
                bio.seek(i % 10)
                bio.write(b'abcd')
                bio.seek(-2, 1)
                bio.peek(4)
                bio.read(3)
                bio.seek(0, 2)
                bio.truncate(50)
        except BaseException as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors


def test_bytesio_close_with_exported_buffer():
    bio = pyio.BytesIO(b'abcdef')
    mv = bio.getbuffer()
    try:
        bio.close()
        assert bio.closed
        assert bytes(mv) == b'abcdef'
    finally:
        mv.release()


def test_bytesio_peek():
    data = b'0123456789'
    bio = pyio.BytesIO(data)
    assert bio.peek(4) == b'0123'
    assert bio.tell() == 0
    assert bio.peek(0) == data
    assert bio.peek(-1) == data
    assert bio.peek() == data

    bio.seek(8)
    assert bio.peek(10) == b'89'
    bio.seek(20)
    assert bio.peek(4) == b''

    with pytest.raises(TypeError):
        bio.peek('3')

    big = pyio.BytesIO(b'x' * (pyio.DEFAULT_BUFFER_SIZE + 100))
    assert len(big.peek()) == pyio.DEFAULT_BUFFER_SIZE

    bio.close()
    with pytest.raises(ValueError, match='closed'):
        bio.peek()


##


def test_fileio_modes_and_readall():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, 'sample.bin')

        with pyio.FileIO(p, 'xb+') as f:
            assert f.mode == 'xb+'
            f.write(b'initial')

        with pyio.FileIO(p, 'wb+') as f:
            assert f.mode == 'wb+'
            f.write(b'hello fileio')
            f.seek(0)
            assert f.readall() == b'hello fileio'

        with pyio.FileIO(p, 'rb+') as f:
            assert f.mode == 'rb+'
            assert f.readall() == b'hello fileio'

        with pyio.FileIO(p, 'ab+') as f:
            assert f.mode == 'ab+'

        with pyio.FileIO(p, 'wb') as f:
            assert f.mode == 'wb'

        with pyio.FileIO(p, 'rb') as f:
            assert f.mode == 'rb'


##


def test_buffered_iobase_readinto_nonblocking_none():
    class NonBlockingBuffered(_BufferedIOBase):
        def read(self, size: int = -1) -> bytes | None:
            return None

        def read1(self, size: int = -1) -> bytes | None:
            return None

    b = NonBlockingBuffered()
    buf = bytearray(4)
    assert b.readinto(buf) is None
    assert b.readinto1(buf) is None


def test_buffered_reader_readinto_remaining_space():
    class ChunkedRaw(_RawIOBase):
        def __init__(self, chunks: list[bytes]) -> None:
            self._chunks = list(chunks)

        def readable(self) -> bool:
            return True

        def read(self, size: int = -1) -> bytes:
            if not self._chunks:
                return b''
            return self._chunks.pop(0)

    raw = ChunkedRaw([b'abc', b'defg'])
    reader = pyio.BufferedReader(raw, buffer_size=6)
    buf = bytearray(5)
    assert reader.readinto(buf) == 5
    assert bytes(buf) == b'abcde'
    assert reader.read() == b'fg'


def test_buffered_reader_readinto_nonblocking_none():
    class NonBlockingRaw(_RawIOBase):
        def __init__(self, chunks: list[bytes | None]) -> None:
            self._chunks = list(chunks)

        def readable(self) -> bool:
            return True

        def read(self, size: int = -1) -> bytes | None:
            if not self._chunks:
                return b''
            return self._chunks.pop(0)

        def readinto(self, b: bytearray) -> int | None:
            chunk = self.read(len(b))
            if chunk is None:
                return None
            n = min(len(b), len(chunk))
            b[:n] = chunk[:n]
            return n

    # Small buffer path (refill internal buffer) returning None when nothing written yet
    r1 = pyio.BufferedReader(NonBlockingRaw([None]), buffer_size=4)
    assert r1.readinto(bytearray(2)) is None

    # Large buffer path (direct raw.readinto) returning None when nothing written yet
    r2 = pyio.BufferedReader(NonBlockingRaw([None]), buffer_size=4)
    assert r2.readinto(bytearray(8)) is None

    # Partial read followed by None returns bytes read so far
    r3 = pyio.BufferedReader(NonBlockingRaw([b'ab', None]), buffer_size=4)
    buf = bytearray(4)
    assert r3.readinto(buf) == 2
    assert bytes(buf[:2]) == b'ab'


def test_buffered_rwpair_readline_and_reinit():
    r = pyio.BytesIO(b'line1\nline2\n')
    w = pyio.BytesIO()
    pair = pyio.BufferedRWPair(r, w)
    assert pair.readline(4) == b'line'
    assert pair.readline() == b'1\n'
    assert pair.readline() == b'line2\n'

    # Re-initializing flushes the previous writer before closing a shared raw stream.
    events: list[str] = []

    class SharedRaw(_RawIOBase):
        def __init__(self) -> None:
            self._written = bytearray()

        def readable(self) -> bool:
            return True

        def writable(self) -> bool:
            return True

        def read(self, size: int = -1) -> bytes:
            return b''

        def write(self, b: bytes) -> int:
            if self.closed:
                raise ValueError('write to closed raw')
            events.append('write')
            self._written.extend(b)
            return len(b)

        def close(self) -> None:
            if not self.closed:
                events.append('close')
            super().close()

    shared = SharedRaw()
    rw = pyio.BufferedRWPair(shared, shared, buffer_size=64)
    rw.write(b'buffered')
    assert not shared._written  # noqa: SLF001

    rw.__init__(pyio.BytesIO(), pyio.BytesIO())  # noqa: PLC2801
    assert bytes(shared._written) == b'buffered'  # noqa: SLF001
    assert events == ['write', 'close']


##


def test_textiobase_readline_signature():
    tb = pyio.TextIOBase()
    with pytest.raises(pyio.UnsupportedOperation):
        tb.readline(10)
    with pytest.raises(TypeError):
        tb.readline(size=10)


def test_textiowrapper_tell_skip_estimate_bounds():
    # Trigger a tell() cookie with bytes_to_feed=0, need_eof=True, chars_to_skip=1 via a trailing CR in universal
    # newlines mode, then seek() back to it while _b2cratio > 0 from multi-byte UTF-8 input.
    data = '😀' * 10 + '\r'
    raw = pyio.BytesIO(data.encode('utf-8'))
    tw = pyio.TextIOWrapper(raw, encoding='utf-8', newline=None)
    tw._CHUNK_SIZE = 41  # noqa: SLF001 - first chunk includes trailing '\r' (pendingcr), second read hits EOF

    assert tw.read(10) == '😀' * 10
    assert tw.read(1) == '\n'
    pos = tw.tell()

    # Re-read multi-byte chunk to establish _b2cratio = 4.0, then seek to cookie where len(next_input) == 0.
    tw.seek(0)
    assert tw.read(1) == '😀'
    tw.seek(pos)
    assert tw.tell() == pos
