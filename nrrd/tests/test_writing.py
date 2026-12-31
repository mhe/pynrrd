import io
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import ClassVar
from unittest import mock

import numpy as np
from typing_extensions import Literal

import nrrd
from nrrd.tests.util import *


class Abstract:
    class TestWritingFunctions(unittest.TestCase):
        index_order: ClassVar[Literal['F', 'C']]

        def setUp(self):
            # The header comment holds the time of the write at one-second resolution. Pin the writer's clock so that
            # tests comparing the raw output of separate writes do not fail when a second ticks over between them.
            clock = mock.Mock()
            clock.now.return_value = datetime(2000, 1, 1, tzinfo=timezone.utc)
            patcher = mock.patch('nrrd.writer.datetime', new=clock)
            patcher.start()
            self.addCleanup(patcher.stop)

            self.temp_write_dir = tempfile.mkdtemp('nrrdtest')
            self.data_input, _ = nrrd.read(RAW_NRRD_FILE_PATH, index_order=self.index_order)

            with open(RAW_DATA_FILE_PATH, 'rb') as fh:
                self.expected_data = fh.read()

        def test_write_default_header(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_default.nrrd')
            nrrd.write(output_filename, self.data_input, {}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header.get('encoding'), 'gzip')  # default is gzip if not specified

        def test_write_path(self):
            for name, detached in [('single.nrrd', False), ('header.nhdr', False), ('split.nrrd', True)]:
                with self.subTest(name=name):
                    path = Path(self.temp_write_dir) / name
                    nrrd.write(path, self.data_input, {'encoding': 'raw'}, detached_header=detached,
                               index_order=self.index_order)
                    filename = path.with_suffix('.nhdr') if detached else path
                    data, header = nrrd.read(filename, index_order=self.index_order)
                    np.testing.assert_array_equal(data, self.data_input)
                    self.assertEqual('data file' in header, filename.suffix == '.nhdr')

        def test_write_detached_header_path(self):
            path = Path(self.temp_write_dir) / 'header.nhdr'
            payload = path.with_name('custom.raw')
            nrrd.write(path, self.data_input, {'encoding': 'raw'}, detached_header=payload,
                       index_order=self.index_order)

            self.assertFalse(path.with_suffix('.raw').exists())
            self.assertEqual(payload.read_bytes(), self.expected_data)
            self.assertEqual(nrrd.read_header(str(path))['data file'], payload.name)

        def test_write_raw(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_raw.nrrd')
            nrrd.write(output_filename, self.data_input, {'encoding': 'raw'}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header.get('encoding'), 'raw')

        def test_write_gz(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_gzip.nrrd')
            nrrd.write(output_filename, self.data_input, {'encoding': 'gzip'}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header.get('encoding'), 'gzip')

        def test_write_bzip2(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_bzip2.nrrd')
            nrrd.write(output_filename, self.data_input, {'encoding': 'bzip2'}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header.get('encoding'), 'bzip2')

        def test_write_gz_level1(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_gzip_1.nrrd')
            nrrd.write(output_filename, self.data_input, {'encoding': 'gzip'}, compression_level=1,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header.get('encoding'), 'gzip')
            self.assertLess(os.path.getsize(GZ_NRRD_FILE_PATH), os.path.getsize(output_filename))

        def test_write_bzip2_level1(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_bzip2_1.nrrd')
            nrrd.write(output_filename, self.data_input, {'encoding': 'bzip2'}, compression_level=1,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header.get('encoding'), 'bzip2')

            # note: we don't currently assert reduction here, because with the binary ball test data,
            #       the output size does not change at different bz2 levels.
            # self.assertLess(os.path.getsize(BZ2_NRRD_FILE_PATH), os.path.getsize(output_filename))

        def test_write_ascii_1d(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_ascii_1d.nrrd')

            x = np.arange(1, 28)
            nrrd.write(output_filename, x, {'encoding': 'ascii'}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['encoding'], 'ascii')
            np.testing.assert_equal(data, x)

        def test_write_ascii_2d(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_ascii_2d.nrrd')

            x = np.arange(1, 28).reshape((3, 9), order=self.index_order)
            nrrd.write(output_filename, x, {'encoding': 'ascii'}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['encoding'], 'ascii')
            np.testing.assert_equal(data, x)

        def test_write_ascii_3d(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_ascii_3d.nrrd')

            x = np.arange(1, 28).reshape((3, 3, 3), order=self.index_order)
            nrrd.write(output_filename, x, {'encoding': 'ascii'}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['encoding'], 'ascii')
            np.testing.assert_equal(x, data)

        def test_write_ascii_64bit_integers(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_ascii_integers.nrrd')

            for dtype in (np.int64, np.uint64):
                limits = np.iinfo(dtype)
                values = np.array([limits.min, limits.max, 2 ** 53 + 1, 2 ** 53 + 3,
                                   0, 1, 42, 2 ** 53 - 1], dtype=dtype)
                for shape in ((8,), (2, 4), (2, 2, 2)):
                    with self.subTest(dtype=dtype, shape=shape):
                        expected = values.reshape(shape)
                        nrrd.write(output_filename, expected, {'encoding': 'ascii'}, index_order=self.index_order)

                        data, _ = nrrd.read(output_filename, index_order=self.index_order)
                        self.assertEqual(data.dtype, expected.dtype)
                        np.testing.assert_array_equal(data, expected)

        def test_write_ascii_float_precision(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_ascii_float.nrrd')
            expected = np.array([[0.1, 1.0 / 3.0], [1e-100, 1e100]], dtype=np.float64)

            nrrd.write(output_filename, expected, {'encoding': 'ascii'}, index_order=self.index_order)

            data, _ = nrrd.read(output_filename, index_order=self.index_order)
            np.testing.assert_array_equal(data, expected)

        def test_write_custom_fields_without_custom_field_map(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_custom_fields.nrrd')

            data, header = nrrd.read(ASCII_1D_CUSTOM_FIELDS_FILE_PATH, index_order=self.index_order)
            nrrd.write(output_filename, data, header, index_order=self.index_order)

            with open(output_filename) as fh:
                lines = fh.readlines()

                # Strip newline from end of line
                lines = [line.rstrip() for line in lines]

                self.assertEqual(lines[5], 'type: uint8')
                self.assertEqual(lines[6], 'dimension: 1')
                self.assertEqual(lines[7], 'sizes: 27')
                self.assertEqual(lines[8], 'kinds: domain')
                self.assertEqual(lines[9], 'encoding: ASCII')
                self.assertEqual(lines[10], 'spacings: 1.0458000000000001')
                self.assertEqual(lines[11], 'int:=24')
                self.assertEqual(lines[12], 'double:=25.5566')
                self.assertEqual(lines[13], 'string:=This is a long string of information that is important.')
                self.assertEqual(lines[14], 'int list:=1 2 3 4 5 100')
                self.assertEqual(lines[15], 'double list:=0.2 0.502 0.8')
                self.assertEqual(lines[16], 'string list:=words are split by space in list')
                self.assertEqual(lines[17], 'int vector:=(100, 200, -300)')
                self.assertEqual(lines[18], 'double vector:=(100.5,200.3,-300.99)')
                self.assertEqual(lines[19], 'int matrix:=(1,0,0) (0,1,0) (0,0,1)')
                self.assertEqual(lines[20], 'double matrix:=(1.2,0.3,0) (0,1.5,0) (0,-0.55,1.6)')

        def test_write_custom_fields_with_custom_field_map(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_custom_fields.nrrd')

            custom_field_map = {'int': 'int',
                                'double': 'double',
                                'string': 'string',
                                'int list': 'int list',
                                'double list': 'double list',
                                'string list': 'string list',
                                'int vector': 'int vector',
                                'double vector': 'double vector',
                                'int matrix': 'int matrix',
                                'double matrix': 'double matrix'}

            data, header = nrrd.read(ASCII_1D_CUSTOM_FIELDS_FILE_PATH, custom_field_map, index_order=self.index_order)
            nrrd.write(output_filename, data, header, custom_field_map=custom_field_map, index_order=self.index_order)

            with open(output_filename) as fh:
                lines = fh.readlines()

                # Strip newline from end of line
                lines = [line.rstrip() for line in lines]

                self.assertEqual(lines[5], 'type: uint8')
                self.assertEqual(lines[6], 'dimension: 1')
                self.assertEqual(lines[7], 'sizes: 27')
                self.assertEqual(lines[8], 'kinds: domain')
                self.assertEqual(lines[9], 'encoding: ASCII')
                self.assertEqual(lines[10], 'spacings: 1.0458000000000001')
                self.assertEqual(lines[11], 'int:=24')
                self.assertEqual(lines[12], 'double:=25.5566')
                self.assertEqual(lines[13], 'string:=This is a long string of information that is important.')
                self.assertEqual(lines[14], 'int list:=1 2 3 4 5 100')
                self.assertEqual(lines[15], 'double list:=0.20000000000000001 0.502 0.80000000000000004')
                self.assertEqual(lines[16], 'string list:=words are split by space in list')
                self.assertEqual(lines[17], 'int vector:=(100,200,-300)')
                self.assertEqual(lines[18], 'double vector:=(100.5,200.30000000000001,-300.99000000000001)')
                self.assertEqual(lines[19], 'int matrix:=(1,0,0) (0,1,0) (0,0,1)')
                self.assertEqual(lines[20], 'double matrix:=(1.2,0.29999999999999999,0) (0,1.5,0) (0,'
                                            '-0.55000000000000004,1.6000000000000001)')

        def test_write_detached_raw_as_nrrd(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nhdr')
            output_data_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nrrd')

            nrrd.write(output_data_filename, self.data_input, {'encoding': 'raw'}, detached_header=True,
                       relative_data_path=False, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header['encoding'], 'raw')
            # The absolute path is written with forward slashes on every operating system
            self.assertEqual(header['data file'], output_data_filename.replace(os.sep, '/'))

        def test_write_detached_raw_odd_extension(self):
            output_data_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nrrd2')

            nrrd.write(output_data_filename, self.data_input, {'encoding': 'raw'}, detached_header=True,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_data_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header['encoding'], 'raw')
            self.assertEqual('data file' in header, False)

        def test_write_fake_encoding(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nhdr')

            with self.assertRaisesRegex(nrrd.NRRDError, 'Invalid encoding specification while writing NRRD file: fake'):
                nrrd.write(output_filename, self.data_input, {'encoding': 'fake'}, index_order=self.index_order)

        def test_write_detached_raw(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nhdr')

            # Data & header are still detached even though detached_header is False because the filename is .nhdr
            # Test also checks detached data filename that it is relative (default value)
            nrrd.write(output_filename, self.data_input, {'encoding': 'raw'}, detached_header=False,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header['encoding'], 'raw')
            self.assertEqual(header['data file'], 'testfile_detached_raw.raw')

        def test_write_detached_gz(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nhdr')
            output_data_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.raw.gz')

            # Data & header are still detached even though detached_header is False because the filename is .nhdr
            # Test also checks detached data filename that it is absolute
            nrrd.write(output_filename, self.data_input, {'encoding': 'gz'}, detached_header=False,
                       relative_data_path=False, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header['encoding'], 'gz')
            self.assertEqual(header['data file'], output_data_filename.replace(os.sep, '/'))

        def test_write_detached_bz2(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nhdr')

            # Data & header are still detached even though detached_header is False because the filename is .nhdr
            # Test also checks detached data filename that it is relative (default value)
            nrrd.write(output_filename, self.data_input, {'encoding': 'bz2'}, detached_header=False,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header['encoding'], 'bz2')
            self.assertEqual(header['data file'], 'testfile_detached_raw.raw.bz2')

        def test_write_detached_ascii(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached_raw.nhdr')

            # Data & header are still detached even though detached_header is False because the filename is .nhdr
            # Test also checks detached data filename that it is relative (default value)
            nrrd.write(output_filename, self.data_input, {'encoding': 'txt'}, detached_header=False,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(header['encoding'], 'txt')
            self.assertEqual(header['data file'], 'testfile_detached_raw.txt')

        def test_invalid_custom_field(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_invalid_custom_field.nrrd')
            header = {'int': 12}
            custom_field_map = {'int': 'fake'}

            with self.assertRaisesRegex(nrrd.NRRDError, 'Invalid field type given: fake'):
                nrrd.write(output_filename, np.zeros((3, 9)), header, custom_field_map=custom_field_map,
                           index_order=self.index_order)

        def test_remove_endianness(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_remove_endianness.nrrd')

            x = np.arange(1, 28)
            nrrd.write(output_filename, x, {'encoding': 'ascii', 'endian': 'little', 'space': 'right-anterior-superior',
                                            'space dimension': 3}, index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['encoding'], 'ascii')

            # Check for endian and space dimension, both of these should have been removed from the header
            # Endian because it is an ASCII encoded file and space dimension because space is specified
            self.assertFalse('endian' in header)
            self.assertFalse('space dimension' in header)
            np.testing.assert_equal(data, x)

        def test_unsupported_encoding(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_unsupported_encoding.nrrd')
            header = {'encoding': 'fake'}

            with self.assertRaisesRegex(nrrd.NRRDError, 'Unsupported encoding: fake'):
                nrrd.write(output_filename, np.zeros((3, 9)), header, index_order=self.index_order)

        def test_invalid_index_order(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_invalid_index_order.nrrd')

            with self.assertRaisesRegex(nrrd.NRRDError, 'Invalid index order'):
                nrrd.write(output_filename, np.zeros((3, 9)), index_order=None)

        def test_quoted_string_list_header(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_ascii_3d.nrrd')

            x = np.arange(1, 28).reshape((3, 3, 3), order=self.index_order)
            nrrd.write(output_filename, x, {
                'encoding': 'ascii',
                'units': ['mm', 'cm', 'in'],
                'space units': ['mm', 'cm', 'in'],
                'labels': ['X', 'Y', 'f(log(X, 10), Y)'],
            }, index_order=self.index_order)

            with open(output_filename) as fh:
                lines = fh.readlines()

                # Strip newline from end of line
                lines = [line.rstrip() for line in lines]

                # Note the order of the lines dont matter, we just want to verify they are outputted correctly
                self.assertTrue('units: "mm" "cm" "in"' in lines)
                self.assertTrue('space units: "mm" "cm" "in"' in lines)
                self.assertTrue('labels: "X" "Y" "f(log(X, 10), Y)"' in lines)

        def test_quoted_string_list_header_with_quotes(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_quoted_string_list_quotes.nrrd')

            labels = ['say "hi"', '"', 'f(x)']
            units = ['inch (")', 'mm', 'cm']
            nrrd.write(output_filename, np.zeros((2, 2, 2)), {'encoding': 'ascii', 'labels': labels, 'units': units},
                       index_order=self.index_order)

            with open(output_filename) as fh:
                lines = [line.rstrip() for line in fh.readlines()]
                self.assertTrue('labels: "say \\"hi\\"" "\\"" "f(x)"' in lines)
                self.assertTrue('units: "inch (\\")" "mm" "cm"' in lines)

            # Read back the same file
            _, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['labels'], labels)
            self.assertEqual(header['units'], units)

        def test_header_separators(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_header_separators.nrrd')

            # Values may contain ": " and ":=", custom keys may contain ":"
            header = {'encoding': 'ascii', 'content': 'a: b:=c', 'labels': ['x: y', 'z:=w'], 'units': [':', ': '],
                      'a:b': 'x', 'a::': 'x', 'key': 'a:=b', 'other': 'c: d', 'empty': ''}
            nrrd.write(output_filename, np.zeros((2, 2)), header, index_order=self.index_order)

            with open(output_filename, 'rb') as fh:
                lines = fh.read().split(b'\n')
                for line in [b'content: a: b:=c', b'labels: "x: y" "z:=w"', b'units: ":" ": "', b'a:b:=x', b'a:::=x',
                             b'key:=a:=b', b'other:=c: d', b'empty:=']:
                    self.assertIn(line, lines)

        def test_empty_content(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_empty_content.nrrd')

            nrrd.write(output_filename, np.zeros((2, 2)), {'encoding': 'ascii', 'content': ''},
                       index_order=self.index_order)

            # The field keeps its ": " separator even though the value is empty
            with open(output_filename, 'rb') as fh:
                self.assertIn(b'content: ', fh.read().split(b'\n'))

        def test_write_detached_datafile_check(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached.nhdr')

            nrrd.write(output_filename, self.data_input, {'datafile': 'testfile_detachedWRONG.gz'},
                       detached_header=True,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['data file'], 'testfile_detached.raw.gz')

        def test_write_detached_datafile_check2(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached.nhdr')

            nrrd.write(output_filename, self.data_input, {'data file': 'testfile_detachedWRONG.gz'},
                       detached_header=True,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['data file'], 'testfile_detached.raw.gz')

        def test_write_detached_datafile_custom_name(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_detached.nhdr')
            # Specify a custom path to write the
            output_header_filename = os.path.join(self.temp_write_dir, 'testfile_detachedDifferent.gz')

            nrrd.write(output_filename, self.data_input, detached_header=output_header_filename,
                       index_order=self.index_order)

            # Read back the same file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertEqual(header['data file'], 'testfile_detachedDifferent.gz')

        def _check_detached_data_path(self, header_dir, data_dir, expected_dir):
            os.makedirs(header_dir, exist_ok=True)
            os.makedirs(data_dir, exist_ok=True)
            header_path = os.path.join(header_dir, 'scan.nhdr')
            data_path = os.path.join(data_dir, 'scan.raw.gz')

            nrrd.write(header_path, self.data_input, detached_header=data_path, index_order=self.index_order)

            data, header = nrrd.read(header_path, index_order=self.index_order)
            self.assertEqual(header['data file'], f'{expected_dir}/scan.raw.gz')
            np.testing.assert_array_equal(data, self.data_input)

        def test_write_detached_data_in_subdirectory(self):
            data_dir = os.path.join(self.temp_write_dir, 'volumes')
            self._check_detached_data_path(self.temp_write_dir, data_dir, 'volumes')

        def test_write_detached_data_in_parent_directory(self):
            header_dir = os.path.join(self.temp_write_dir, 'headers')
            self._check_detached_data_path(header_dir, self.temp_write_dir, '..')

        def test_write_detached_data_in_sibling_directory(self):
            header_dir = os.path.join(self.temp_write_dir, 'headers')
            data_dir = os.path.join(self.temp_write_dir, 'volumes')
            self._check_detached_data_path(header_dir, data_dir, '../volumes')

        def test_write_check_remove_datafile(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile.nrrd')

            nrrd.write(output_filename, self.data_input, {'data file': 'testfile_detached.gz'}, detached_header=False,
                       index_order=self.index_order)

            # Read back the same file
            # The 'data file' parameter should be missing since this is NOT a detached file
            data, header = nrrd.read(output_filename, index_order=self.index_order)
            self.assertFalse('data file' in header)

        def test_write_memory_default(self):
            kwargs = {
                'header': {},
                'index_order': self.index_order
            }

            memory_nrrd_file = io.BytesIO()
            nrrd.write(memory_nrrd_file, self.data_input, **kwargs)
            memory_nrrd_file.seek(0)
            memory_nrrd = memory_nrrd_file.readlines()

            expected_filename = os.path.join(self.temp_write_dir, 'testfile_expected.nrrd')
            nrrd.write(expected_filename, self.data_input, **kwargs)
            with open(expected_filename, 'rb') as fh:
                expected_nrrd = fh.readlines()

            self.assertEqual(expected_nrrd, memory_nrrd)

        def test_write_memory_raw(self):
            kwargs = {
                'header': {
                    'encoding': 'raw'
                },
                'index_order': self.index_order
            }

            memory_nrrd_file = io.BytesIO()
            nrrd.write(memory_nrrd_file, self.data_input, **kwargs)
            memory_nrrd_file.seek(0)
            memory_nrrd = memory_nrrd_file.readlines()

            expected_filename = os.path.join(self.temp_write_dir, 'testfile_expected.nrrd')
            nrrd.write(expected_filename, self.data_input, **kwargs)
            with open(expected_filename, 'rb') as fh:
                expected_nrrd = fh.readlines()

            self.assertEqual(expected_nrrd, memory_nrrd)

        def test_write_memory_gzip(self):
            kwargs = {
                'header': {
                    'encoding': 'gzip'
                },
                'index_order': self.index_order
            }

            memory_nrrd_file = io.BytesIO()
            nrrd.write(memory_nrrd_file, self.data_input, **kwargs)
            memory_nrrd_file.seek(0)
            memory_nrrd = memory_nrrd_file.readlines()

            expected_filename = os.path.join(self.temp_write_dir, 'testfile_expected.nrrd')
            nrrd.write(expected_filename, self.data_input, **kwargs)
            with open(expected_filename, 'rb') as fh:
                expected_nrrd = fh.readlines()

            self.assertEqual(expected_nrrd, memory_nrrd)

        def test_write_memory_bzip2(self):
            kwargs = {
                'header': {
                    'encoding': 'bzip2'
                },
                'index_order': self.index_order
            }

            memory_nrrd_file = io.BytesIO()
            nrrd.write(memory_nrrd_file, self.data_input, **kwargs)
            memory_nrrd_file.seek(0)
            memory_nrrd = memory_nrrd_file.readlines()

            expected_filename = os.path.join(self.temp_write_dir, 'testfile_expected.nrrd')
            nrrd.write(expected_filename, self.data_input, **kwargs)
            with open(expected_filename, 'rb') as fh:
                expected_nrrd = fh.readlines()

            self.assertEqual(expected_nrrd, memory_nrrd)

        def test_write_memory_file_handle(self):
            default_output_filename = os.path.join(self.temp_write_dir, 'testfile_default_filename.nrrd')
            nrrd.write(default_output_filename, self.data_input, {}, index_order=self.index_order)

            default_output_memory_filename = os.path.join(self.temp_write_dir, 'testfile_default_memory_filename.nrrd')

            with open(default_output_memory_filename, mode='wb') as memory_nrrd:
                nrrd.write(memory_nrrd, self.data_input, {}, index_order=self.index_order)

            data, header = nrrd.read(default_output_filename, index_order=self.index_order)

            with open(default_output_memory_filename, mode='rb') as memory_nrrd:
                memory_header = nrrd.read_header(memory_nrrd)
                memory_data = nrrd.read_data(header=memory_header, fh=memory_nrrd, filename=None,
                                             index_order=self.index_order)

            self.assertEqual(self.expected_data, data.tobytes(order=self.index_order))
            self.assertEqual(self.expected_data, memory_data.tobytes(order=self.index_order))
            self.assertEqual(header.pop('sizes').all(), memory_header.pop('sizes').all())
            self.assertSequenceEqual(header, memory_header)

        def test_space_directions_header(self):
            space_directions_list = [np.array([1.5, 0., 0.]),
                                     np.array([0., 1.5, 0.]),
                                     np.array([0., 0., 1.]),
                                     None]
            space_directions_matrix = np.array([[1.5, 0., 0.],
                                               [0., 1.5, 0.],
                                               [0., 0., 1.],
                                               [np.nan, np.nan, np.nan]])

            with self.subTest('double matrix -> double matrix'):
                nrrd.SPACE_DIRECTIONS_TYPE = 'double matrix'
                test_output_filename = os.path.join(self.temp_write_dir, 'testfile_space_directions_matrix.nrrd')
                nrrd.write(test_output_filename, self.data_input, {'space directions': space_directions_matrix},
                           index_order=self.index_order)
                _, header = nrrd.read(test_output_filename, index_order=self.index_order)
                np.testing.assert_equal(header['space directions'], space_directions_matrix)

            with self.subTest('double matrix -> double vector list'):
                nrrd.SPACE_DIRECTIONS_TYPE = 'double matrix'
                test_output_filename = os.path.join(self.temp_write_dir, 'testfile_space_directions_matrix.nrrd')
                nrrd.write(test_output_filename, self.data_input, {'space directions': space_directions_matrix},
                           index_order=self.index_order)
                nrrd.SPACE_DIRECTIONS_TYPE = 'double vector list'
                _, header = nrrd.read(test_output_filename, index_order=self.index_order)
                np.testing.assert_equal(header['space directions'], space_directions_list)

            with self.subTest('double vector list'):
                nrrd.SPACE_DIRECTIONS_TYPE = 'double vector list'
                test_output_filename = os.path.join(self.temp_write_dir, 'testfile_space_directions_list.nrrd')
                nrrd.write(test_output_filename, self.data_input, {'space directions': space_directions_list},
                           index_order=self.index_order)
                _, header = nrrd.read(test_output_filename, index_order=self.index_order)
                np.testing.assert_equal(header['space directions'], space_directions_list)

            with self.subTest('double vector list -> double matrix'):
                nrrd.SPACE_DIRECTIONS_TYPE = 'double vector list'
                test_output_filename = os.path.join(self.temp_write_dir, 'testfile_space_directions_list.nrrd')
                nrrd.write(test_output_filename, self.data_input, {'space directions': space_directions_list},
                           index_order=self.index_order)
                nrrd.SPACE_DIRECTIONS_TYPE = 'double matrix'
                _, header = nrrd.read(test_output_filename, index_order=self.index_order)
                np.testing.assert_equal(header['space directions'], space_directions_matrix)

        def test_write_standard_field_names(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_standard_fields.nrrd')
            fields = {'sampleunits': 'mm', 'centers': 'cell cell'}

            nrrd.write(output_filename, np.zeros((2, 2)), {'encoding': 'raw', **fields, 'mykey': 'value'},
                       index_order=self.index_order)

            with open(output_filename, 'rb') as fh:
                lines = fh.read().split(b'\n\n')[0].decode('ascii').split('\n')

            for field, value in fields.items():
                self.assertIn(f'{field}: {value}', lines)
            self.assertIn('mykey:=value', lines)

        def test_write_centers_list(self):
            output_filename = os.path.join(self.temp_write_dir, 'testfile_centers_list.nrrd')

            nrrd.write(output_filename, np.zeros((2, 2)), {'encoding': 'raw', 'centers': ['cell', None]},
                       index_order=self.index_order)

            self.assertEqual(nrrd.read_header(output_filename)['centers'], 'cell ???')
            with open(output_filename, 'rb') as fh:
                self.assertIn(b'\ncenters: cell ???\n', fh.read())


class TestWritingFunctionsFortran(Abstract.TestWritingFunctions):
    index_order = 'F'


class TestWritingFunctionsC(Abstract.TestWritingFunctions):
    index_order = 'C'


if __name__ == '__main__':
    unittest.main()
