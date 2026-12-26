import io
import unittest

import numpy as np

import nrrd


class TestRoundtrip(unittest.TestCase):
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

    def test_read_block(self):
        payload = b'abc\x00\x01\xff'
        for block_field in ('block size', 'blocksize'):
            with self.subTest(block_field=block_field):
                header_bytes = ('NRRD0005\ntype: block\nencoding: raw\n'
                                'dimension: 1\nsizes: 2\n' + block_field + ': 3\n\n').encode('ascii')
                fh = io.BytesIO(header_bytes + payload)
                header = nrrd.read_header(fh)
                self.assertEqual(header[block_field], 3)
                data = nrrd.read_data(header, fh)
                self.assertEqual(data.dtype, np.dtype('V3'))
                self.assertEqual(data.shape, (2,))
                self.assertEqual(data.tobytes(), payload)

    def test_block_roundtrip(self):
        data = np.frombuffer(b'abc\x00\x01\xffabcxyzUVW012', dtype='V3').reshape(2, 3)
        for encoding in ('raw', 'gzip', 'bzip2'):
            for index_order in ('C', 'F'):
                with self.subTest(encoding=encoding, index_order=index_order):
                    fh = io.BytesIO()
                    header = {'encoding': encoding, 'endian': 'big', 'blocksize': 8}
                    nrrd.write(fh, data, header, index_order=index_order)
                    self.assertIn(b'block size: 3\n', fh.getvalue())
                    fh.seek(0)
                    header = nrrd.read_header(fh)
                    self.assertEqual(header['type'], 'block')
                    self.assertEqual(header['block size'], 3)
                    self.assertNotIn('endian', header)
                    self.assertNotIn('blocksize', header)
                    np.testing.assert_array_equal(nrrd.read_data(header, fh, index_order=index_order), data)


if __name__ == '__main__':
    unittest.main()
