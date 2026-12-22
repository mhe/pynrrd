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

    def test_key_value_escapes(self):
        data = np.arange(4, dtype=np.uint8)
        # Value and its representation in the file, the same as Teem writes
        values = {
            'one\ntwo': r'one\ntwo',
            'one\n\ntwo': r'one\n\ntwo',
            'one\nspacings: 5\n': r'one\nspacings: 5\n',
            'C:\\new\\data': r'C:\\new\\data',
            '\\\n\\n\\': r'\\\n\\n\\',
        }
        for value, escaped in values.items():
            for key, escaped_key in [('key', 'key'), ('a\\b\nc', r'a\\b\nc')]:
                with self.subTest(value=value, key=key):
                    fh = io.BytesIO()
                    nrrd.write(fh, data, {key: value, 'encoding': 'raw'})
                    self.assertIn(f'\n{escaped_key}:={escaped}\n\n'.encode('ascii'), fh.getvalue())
                    fh.seek(0)

                    header = nrrd.read_header(fh)
                    self.assertEqual(header[key], value)
                    self.assertNotIn('spacings', header)
                    np.testing.assert_equal(nrrd.read_data(header, fh), data)

    def test_key_value_escapes_with_custom_field_map(self):
        custom_field_map = {'names': 'quoted string list'}
        names = ['say "hi"', 'one\ntwo', 'C:/new']
        fh = io.BytesIO()
        nrrd.write(fh, np.zeros(4), {'names': names}, custom_field_map=custom_field_map)
        fh.seek(0)

        self.assertEqual(nrrd.read_header(fh, custom_field_map)['names'], names)

    def test_other_backslashes(self):
        # Only \\ and \n are escape sequences, and only in key/value pairs
        header = nrrd.read_header(['NRRD0005', r'content: C:\new\\data', r'key:=C:\temp\"x"', ''])
        self.assertEqual(header, {'content': r'C:\new\\data', 'key': r'C:\temp\"x"'})

    def test_newline_in_field(self):
        data = np.arange(4, dtype=np.uint8)
        fh = io.BytesIO()
        nrrd.write(fh, data, {'content': 'one\n\ntwo', 'encoding': 'raw'})
        fh.seek(0)

        header = nrrd.read_header(fh)
        self.assertEqual(header['content'], 'one  two')
        np.testing.assert_equal(nrrd.read_data(header, fh), data)


if __name__ == '__main__':
    unittest.main()
