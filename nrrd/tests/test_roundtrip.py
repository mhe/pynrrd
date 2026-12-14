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


if __name__ == '__main__':
    unittest.main()
