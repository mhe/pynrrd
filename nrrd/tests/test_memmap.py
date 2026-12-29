import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import nrrd
from nrrd.errors import NRRDError


class TestReadMemmap(unittest.TestCase):
    def test_read_memmap_matches_read(self):
        for suffix, index_order, dtype in product(['.nrrd', '.nhdr'], ['F', 'C'], ['<i2', '>i2', 'u1']):
            with self.subTest(suffix=suffix, index_order=index_order, dtype=dtype), TemporaryDirectory() as directory:
                filename = Path(directory) / ('image' + suffix)
                original = np.arange(24, dtype=dtype).reshape((2, 3, 4))
                nrrd.write(str(filename), original, header={'encoding': 'raw'}, index_order=index_order)
                expected, expected_header = nrrd.read(str(filename), index_order=index_order)
                data, header = nrrd.read_memmap(str(filename), index_order=index_order)

                self.assertIsInstance(data, np.memmap)
                self.assertFalse(data.flags.writeable)
                np.testing.assert_array_equal(data, expected)
                np.testing.assert_array_equal(header['sizes'], expected_header['sizes'])
                self.assertEqual(data.dtype, expected.dtype)
                self.assertEqual(data.shape, original.shape)
                with self.assertRaises(ValueError):
                    data.flat[0] = 123
                del data

    def test_read_memmap_skip(self):
        for detached, byte_skip in product([False, True], [-1, 5, 0]):
            with self.subTest(detached=detached, byte_skip=byte_skip), TemporaryDirectory() as directory:
                tmp_path = Path(directory)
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

    def test_read_memmap_rejects_nonraw(self):
        for encoding in ['gzip', 'bzip2', 'ascii']:
            with self.subTest(encoding=encoding), TemporaryDirectory() as directory:
                filename = str(Path(directory) / 'image.nrrd')
                nrrd.write(filename, np.arange(6, dtype=np.uint8), header={'encoding': encoding})
                with self.assertRaisesRegex(NRRDError, 'raw encoding'):
                    nrrd.read_memmap(filename)

    def test_read_memmap_rejects_wrong_data_size(self):
        for payload in [b'\x01', b'\x01\x02\x03']:
            with self.subTest(payload=payload), TemporaryDirectory() as directory:
                filename = Path(directory) / 'bad.nrrd'
                filename.write_bytes(b'NRRD0005\ntype: uchar\ndimension: 1\nsizes: 2\nencoding: raw\n\n' + payload)
                with self.assertRaisesRegex(NRRDError, 'Size of the data'):
                    nrrd.read_memmap(filename)

    def test_memmap_invalid_index_order(self):
        with TemporaryDirectory() as directory:
            filename = str(Path(directory) / 'image.nrrd')
            nrrd.write(filename, np.arange(2), header={'encoding': 'raw'})
            with self.assertRaisesRegex(NRRDError, 'Invalid index order'):
                nrrd.read_memmap(filename, index_order='X')

    def test_read_memmap_rejects_byte_skip_into_header(self):
        with TemporaryDirectory() as directory:
            filename = Path(directory) / 'bad.nrrd'
            filename.write_bytes(b'NRRD0005\ntype: uchar\ndimension: 1\nsizes: 1000\nencoding: raw\nbyte skip: -1\n\n'
                                 b'\x01')
            with self.assertRaisesRegex(NRRDError, 'Size of the data'):
                nrrd.read_memmap(filename)

    def test_read_memmap_rejects_exhausted_line_skip(self):
        with TemporaryDirectory() as directory:
            filename = Path(directory) / 'bad.nrrd'
            filename.write_bytes(b'NRRD0005\ntype: uchar\ndimension: 1\nsizes: 1\nencoding: raw\nline skip: 2\n\n')
            with self.assertRaisesRegex(NRRDError, 'Line skip'):
                nrrd.read_memmap(filename)
