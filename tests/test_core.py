import unittest

from mini_http_range import (
    RangeError,
    parse_range,
    parse_content_range,
    normalize_range,
)


class ParseRangeTests(unittest.TestCase):
    def test_simple_closed_range(self):
        self.assertEqual(parse_range("bytes=0-499", 1000), [(0, 499)])

    def test_open_ended_range_with_length(self):
        self.assertEqual(parse_range("bytes=500-", 1000), [(500, 999)])

    def test_open_ended_range_without_length(self):
        # Without a known length we cannot give an absolute end; -1 is the
        # documented sentinel for "to the end".
        self.assertEqual(parse_range("bytes=500-"), [(500, -1)])

    def test_suffix_range(self):
        self.assertEqual(parse_range("bytes=-500", 1000), [(500, 999)])

    def test_suffix_longer_than_representation(self):
        self.assertEqual(parse_range("bytes=-5000", 1000), [(0, 999)])

    def test_multiple_ranges(self):
        self.assertEqual(
            parse_range("bytes=0-0,-1", 1000),
            [(0, 0), (999, 999)],
        )

    def test_whitespace_is_tolerated(self):
        self.assertEqual(
            parse_range("bytes = 0 - 10 , 20 - 30", 100),
            [(0, 10), (20, 30)],
        )

    def test_last_byte_clamped_to_length(self):
        self.assertEqual(parse_range("bytes=0-5000", 1000), [(0, 999)])

    def test_malformed_returns_none(self):
        self.assertIsNone(parse_range("items=0-10", 1000))
        self.assertIsNone(parse_range("bytes=abc", 1000))
        self.assertIsNone(parse_range("bytes=", 1000))
        self.assertIsNone(parse_range("bytes=10-5", 1000))
        self.assertIsNone(parse_range("bytes=-0", 1000))

    def test_normalize_raises_on_malformed(self):
        with self.assertRaises(RangeError):
            normalize_range("bytes=abc", 1000)

    def test_normalize_requires_length_for_suffix(self):
        with self.assertRaises(RangeError):
            normalize_range("bytes=-100")

    def test_empty_range_set_raises(self):
        with self.assertRaises(RangeError):
            normalize_range("bytes=", 1000)

    def test_non_string_raises(self):
        with self.assertRaises(RangeError):
            normalize_range(None, 1000)  # type: ignore[arg-type]


class ParseContentRangeTests(unittest.TestCase):
    def test_closed_range(self):
        self.assertEqual(parse_content_range("bytes 0-499/1000"), (0, 499, 1000))

    def test_unknown_complete_length(self):
        self.assertEqual(parse_content_range("bytes 0-499/*"), (0, 499, None))

    def test_unsatisfied_range(self):
        self.assertEqual(parse_content_range("bytes */1000"), (None, None, 1000))

    def test_whitespace_and_case(self):
        self.assertEqual(parse_content_range("BYTES 10-20/100"), (10, 20, 100))

    def test_invalid_raises(self):
        with self.assertRaises(RangeError):
            parse_content_range("bytes 10-5/100")
        with self.assertRaises(RangeError):
            parse_content_range("items 0-10/100")
        with self.assertRaises(RangeError):
            parse_content_range("bytes 0-10")

    def test_non_string_raises(self):
        with self.assertRaises(RangeError):
            parse_content_range(123)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
