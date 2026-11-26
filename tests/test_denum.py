import unittest

from pipeline.core import denum

CASES = {"1.234,56": 1234.56, "1234,5": 1234.5, "-3,2": -3.2, "12": 12.0, " 7 ": 7.0, "1.234": 1234.0,
         "0,05": 0.05, "1.234.567,8": 1234567.8}


class DenumTest(unittest.TestCase):
    def test_numbers(self):
        for text, want in CASES.items():
            with self.subTest(text=text):
                self.assertAlmostEqual(denum.parse_de_number(text), want)

    def test_secret_and_missing(self):
        for text in (None, "", "–", "-", "—", "KLAMMERN", ".", "x", "X", "/", "...", "…", "(12)", "(1,5)"):
            with self.subTest(text=text):
                self.assertIsNone(denum.parse_de_number(text))

    def test_unknown_raises(self):
        for text in ("n. v.", "12a", "1,2,3"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                denum.parse_de_number(text)

    def test_int(self):
        self.assertEqual(denum.parse_de_int("1.234"), 1234)
        self.assertIsNone(denum.parse_de_int("–"))
        with self.assertRaises(ValueError):
            denum.parse_de_int("1,5")


if __name__ == "__main__":
    unittest.main()
