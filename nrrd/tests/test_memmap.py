import numpy as np
import pytest

import nrrd
from nrrd.errors import NRRDError


@pytest.mark.parametrize('suffix', ['.nrrd', '.nhdr'])
@pytest.mark.parametrize('index_order', ['F', 'C'])
@pytest.mark.parametrize('dtype', ['<i2', '>i2', 'u1'])
def test_read_memmap_matches_read(tmp_path, suffix, index_order, dtype):
    filename = tmp_path / ('image' + suffix)
    original = np.arange(24, dtype=dtype).reshape((2, 3, 4))
    nrrd.write(str(filename), original, header={'encoding': 'raw'}, index_order=index_order)
    expected, expected_header = nrrd.read(str(filename), index_order=index_order)
    data, header = nrrd.read_memmap(str(filename), index_order=index_order)

    assert isinstance(data, np.memmap)
    assert not data.flags.writeable
    np.testing.assert_array_equal(data, expected)
    np.testing.assert_array_equal(header['sizes'], expected_header['sizes'])
    assert data.dtype == expected.dtype
    assert data.shape == original.shape
    with pytest.raises(ValueError):
        data.flat[0] = 123
    del data


@pytest.mark.parametrize('detached', [False, True])
@pytest.mark.parametrize('byte_skip', [-1, 5, 0])
def test_read_memmap_skip(tmp_path, detached, byte_skip):
    filename = tmp_path / ('header.nhdr' if detached else 'image.nrrd')
    data = np.arange(6, dtype='>i2')
    raw = b'first skipped line\n' + (b'12345' if byte_skip != 0 else b'') + data.tobytes()
    header = (b'NRRD0005\ntype: short\ndimension: 2\nsizes: 2 3\n'
              b'encoding: raw\nendian: big\nline skip: 1\nbyte skip: ' + str(byte_skip).encode() + b'\n')
    if detached:
        filename.write_bytes(header + b'data file: payload.raw\n\n')
        (tmp_path / 'payload.raw').write_bytes(raw)
    else:
        filename.write_bytes(header + b'\n' + raw)
    actual, _ = nrrd.read_memmap(filename)
    expected, _ = nrrd.read(filename)
    np.testing.assert_array_equal(actual, expected)
    del actual


@pytest.mark.parametrize('encoding', ['gzip', 'bzip2', 'ascii'])
def test_read_memmap_rejects_nonraw(tmp_path, encoding):
    filename = str(tmp_path / 'image.nrrd')
    nrrd.write(filename, np.arange(6, dtype=np.uint8), header={'encoding': encoding})
    with pytest.raises(NRRDError, match='raw encoding'):
        nrrd.read_memmap(filename)


@pytest.mark.parametrize('payload', [b'\x01', b'\x01\x02\x03'])
def test_read_memmap_rejects_wrong_data_size(tmp_path, payload):
    filename = tmp_path / 'bad.nrrd'
    filename.write_bytes(b'NRRD0005\ntype: uchar\ndimension: 1\nsizes: 2\nencoding: raw\n\n' + payload)
    with pytest.raises(NRRDError, match='Size of the data'):
        nrrd.read_memmap(filename)


def test_memmap_invalid_index_order(tmp_path):
    filename = str(tmp_path / 'image.nrrd')
    nrrd.write(filename, np.arange(2), header={'encoding': 'raw'})
    with pytest.raises(NRRDError, match='Invalid index order'):
        nrrd.read_memmap(filename, index_order='X')


def test_read_memmap_rejects_byte_skip_into_header(tmp_path):
    filename = tmp_path / 'bad.nrrd'
    filename.write_bytes(b'NRRD0005\ntype: uchar\ndimension: 1\nsizes: 1000\nencoding: raw\nbyte skip: -1\n\n'
                         b'\x01')
    with pytest.raises(NRRDError, match='Size of the data'):
        nrrd.read_memmap(filename)


def test_read_memmap_rejects_exhausted_line_skip(tmp_path):
    filename = tmp_path / 'bad.nrrd'
    filename.write_bytes(b'NRRD0005\ntype: uchar\ndimension: 1\nsizes: 1\nencoding: raw\nline skip: 2\n\n')
    with pytest.raises(NRRDError, match='Line skip'):
        nrrd.read_memmap(filename)
