import io
import os
import unittest
from tempfile import TemporaryDirectory

import numpy as np

import nrrd


class TestRoundtrip(unittest.TestCase):
    def test_read_case_insensitive_encoding(self):
        expected = np.arange(6, dtype='>i2').reshape(2, 3)
        for encoding in ('raw', 'gzip', 'gz', 'bzip2', 'bz2', 'ascii', 'text', 'txt'):
            with self.subTest(encoding=encoding):
                fh = io.BytesIO()
                nrrd.write(fh, expected, {'encoding': encoding})
                encoded = encoding.swapcase()
                # Change only the header; the data is produced by the ordinary writer.
                content = fh.getvalue().replace(
                    f'encoding: {encoding}\n'.encode('ascii'),
                    f'encoding: {encoded}\n'.encode('ascii'), 1)
                fh = io.BytesIO(content)
                header = nrrd.read_header(fh)
                self.assertEqual(header['encoding'], encoded)
                np.testing.assert_array_equal(nrrd.read_data(header, fh), expected)

    def test_write_case_insensitive_encoding(self):
        expected = np.arange(6, dtype='>i2').reshape(2, 3)
        encodings = {'RAW': '.raw', 'GZip': '.raw.gz', 'GZ': '.raw.gz',
                     'BZip2': '.raw.bz2', 'BZ2': '.raw.bz2', 'aScIi': '.txt',
                     'TeXt': '.txt', 'TxT': '.txt', 'ASCII': '.txt'}
        for encoding, suffix in encodings.items():
            for extension in ('.nrrd', '.nhdr'):
                with self.subTest(encoding=encoding, extension=extension), TemporaryDirectory() as tmpdir:
                    header = {'encoding': encoding}
                    filename = os.path.join(tmpdir, 'image' + extension)
                    nrrd.write(filename, expected, header)
                    data, read_header = nrrd.read(filename)
                    self.assertEqual(read_header['encoding'], encoding)
                    np.testing.assert_array_equal(data, expected)
                    if extension == '.nhdr':
                        self.assertEqual(read_header['data file'], 'image' + suffix)
                        self.assertTrue(os.path.isfile(os.path.join(tmpdir, 'image' + suffix)))

    def test_header_separators(self):
        # Values may contain ": " and ":=", custom keys may contain ":"
        headers = [
            {'content': 'a: b:=c'},
            {'content': ''},
            {'labels': ['x: y', 'z:=w']},
            {'units': [':', ': ']},
            {'a:b': 'x'},
            {'a::': 'x'},
            {'key': 'a:=b'},
            {'key': 'c: d'},
            {'key': ''},
        ]
        for header in headers:
            with self.subTest(header=header):
                fh = io.BytesIO()
                nrrd.write(fh, np.zeros((2, 2)), dict(header))
                fh.seek(0)

                read_header = nrrd.read_header(fh)
                self.assertEqual({field: read_header[field] for field in header}, header)


if __name__ == '__main__':
    unittest.main()
