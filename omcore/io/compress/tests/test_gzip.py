import gzip
import zlib

import pytest

from .... import lang
from ...transforms.funcs import run_stream_transform
from ...transforms.pump import PumpedByteStreamTransform
from ..gzip import COMPRESS_LEVEL_TRADEOFF
from ..gzip import GzipCompression
from ..gzip import IncrementalGzipCompressor
from .helpers import run_transform_chunked as _run


_MTIME = 1733266027
_LEVEL = 7
_DEC_DATA = b'foobar' * 128
_ENC_DATA = gzip.compress(_DEC_DATA, compresslevel=_LEVEL, mtime=_MTIME)


##


def test_gzip_inc_compressor():
    out = _run(GzipCompression(level=_LEVEL, mtime=_MTIME).compress_incremental(), _DEC_DATA)
    assert out == _ENC_DATA


def test_gzip_inc_compressor_empty():
    out = _run(GzipCompression(mtime=0).compress_incremental(), b'')
    assert gzip.decompress(out) == b''


def test_gzip_inc_compressor_bytearray():
    t = GzipCompression(level=_LEVEL, mtime=_MTIME).compress_incremental()
    out = b''.join(run_stream_transform(t, [bytearray(_DEC_DATA[:100]), bytearray(_DEC_DATA[100:])]))
    assert out == _ENC_DATA


def test_gzip_default_level():
    assert GzipCompression().level == COMPRESS_LEVEL_TRADEOFF
    out = _run(GzipCompression(mtime=_MTIME).compress_incremental(), _DEC_DATA)
    assert out == gzip.compress(_DEC_DATA, mtime=_MTIME)


@pytest.mark.parametrize('mtime', [-1, 2**32])
def test_gzip_inc_compressor_mtime_out_of_range(mtime):
    out = _run(GzipCompression(level=_LEVEL, mtime=mtime).compress_incremental(), _DEC_DATA)
    t = GzipCompression().decompress_incremental()
    assert _run(t, out) == _DEC_DATA
    assert t.result == lang.just(0)


def test_gzip_inc_compressor_and_decompressor_fname():
    out = _run(PumpedByteStreamTransform(IncrementalGzipCompressor(name='hello.txt.gz', mtime=_MTIME).run), _DEC_DATA)
    assert gzip.decompress(out) == _DEC_DATA
    t = GzipCompression().decompress_incremental()
    assert _run(t, out) == _DEC_DATA
    assert t.result == lang.just(_MTIME)


##


def test_gzip_inc_decompressor():
    t = GzipCompression().decompress_incremental()
    assert _run(t, _ENC_DATA) == _DEC_DATA
    assert t.eof
    assert t.result == lang.just(_MTIME)
    assert t.unused_data == b''


@pytest.mark.parametrize('chunk_size', [1, 13, 65536])
def test_gzip_inc_decompressor_multi_member(chunk_size):
    dec2 = b'barbaz' * 77
    enc = _ENC_DATA + gzip.compress(dec2, compresslevel=_LEVEL, mtime=_MTIME)
    assert gzip.decompress(enc) == _DEC_DATA + dec2

    assert _run(GzipCompression().decompress_incremental(), enc, chunk_size=chunk_size) == _DEC_DATA + dec2


def test_gzip_inc_decompressor_padded():
    # Gzip streams may be zero-padded - see http://www.gzip.org/#faq8
    assert _run(GzipCompression().decompress_incremental(), _ENC_DATA + b'\x00' * 27) == _DEC_DATA


def test_gzip_inc_decompressor_empty():
    assert _run(GzipCompression().decompress_incremental(), b'') == b''


@pytest.mark.parametrize('cut', [5, 12, len(_ENC_DATA) - 7, len(_ENC_DATA) - 1])
def test_gzip_inc_decompressor_truncated(cut):
    with pytest.raises(EOFError):
        _run(GzipCompression().decompress_incremental(), _ENC_DATA[:cut])


def test_gzip_inc_decompressor_trailing_junk_magic():
    with pytest.raises(gzip.BadGzipFile):
        _run(GzipCompression().decompress_incremental(), _ENC_DATA + b'\x1f')


@pytest.mark.parametrize('header', [
    b'\x1f\x8b\x08\x00\x00\x00\x00\x00\x00',              # Missing OS byte
    b'\x1f\x8b\x08\x02\x00\x00\x00\x00\x00\xff',          # FHCRC, but no checksum
    b'\x1f\x8b\x08\x04\x00\x00\x00\x00\x00\xff',          # FEXTRA, but no xlen
    b'\x1f\x8b\x08\x04\x00\x00\x00\x00\x00\xff\xaa\x00',  # FEXTRA, xlen, but no data
    b'\x1f\x8b\x08\x08\x00\x00\x00\x00\x00\xff',          # FNAME, but no fname
    b'\x1f\x8b\x08\x10\x00\x00\x00\x00\x00\xff',          # FCOMMENT, but no fcomment
])
def test_gzip_inc_decompressor_truncated_header(header):
    with pytest.raises(EOFError):
        _run(GzipCompression().decompress_incremental(), header)


def test_gzip_inc_decompressor_corrupted_header_crc():
    header = (
        b'\x1f\x8b\x08\x1f\x00\x00\x00\x00\x00\xff'  # All flags set
        b'\x05\x00'  # Xlen = 5
        b'extra'
        b'name\x00'
        b'comment\x00'
    )
    true_crc = zlib.crc32(header) & 0xFFFF
    corrupted_crc = true_crc ^ 0xFFFF
    corrupted_header = header + corrupted_crc.to_bytes(2, 'little')
    with pytest.raises(gzip.BadGzipFile) as exc_info:
        _run(GzipCompression().decompress_incremental(), corrupted_header)
    assert str(exc_info.value) == (
        f'Corrupted gzip header. Checksums do not match: {true_crc:04x} != {corrupted_crc:04x}'
    )


@pytest.mark.parametrize('chunk_size', [1, 13, 65536])
def test_gzip_inc_decompressor_valid_header_crc(chunk_size):
    header = (
        b'\x1f\x8b\x08\x1f\x00\x00\x00\x00\x00\xff'  # All flags set
        b'\x05\x00'  # Xlen = 5
        b'extra'
        b'name\x00'
        b'comment\x00'
    )
    valid_crc = zlib.crc32(header) & 0xFFFF
    payload = header + valid_crc.to_bytes(2, 'little') + _ENC_DATA[10:]
    assert gzip.decompress(payload) == _DEC_DATA
    assert _run(GzipCompression().decompress_incremental(), payload, chunk_size=chunk_size) == _DEC_DATA


def test_gzip_inc_decompressor_empty_extra_with_header_crc():
    header = (
        b'\x1f\x8b\x08\x06\x00\x00\x00\x00\x00\xff'  # FHCRC | FEXTRA
        b'\x00\x00'  # Xlen = 0
    )
    valid_crc = zlib.crc32(header) & 0xFFFF
    payload = header + valid_crc.to_bytes(2, 'little') + _ENC_DATA[10:]
    assert gzip.decompress(payload) == _DEC_DATA
    assert _run(GzipCompression().decompress_incremental(), payload) == _DEC_DATA

    bad_crc = valid_crc ^ 0xFFFF
    with pytest.raises(gzip.BadGzipFile, match='Corrupted gzip header'):
        _run(GzipCompression().decompress_incremental(), header + bad_crc.to_bytes(2, 'little') + _ENC_DATA[10:])
