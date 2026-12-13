"""Executable contract model for Ray #68908; not a full Ray integration test."""
import unittest

def validate_include_paths(value):
    if not isinstance(value, bool):
        raise TypeError("include_paths must be a bool")
    return value

class Contract(unittest.TestCase):
    def test_valid(self):
        for value in (True, False):
            self.assertIs(validate_include_paths(value), value)
    def test_invalid(self):
        for value in ("src", "", None, 0, 1, [], {}):
            with self.subTest(value=value), self.assertRaises(TypeError):
                validate_include_paths(value)

if __name__ == "__main__":
    unittest.main()
