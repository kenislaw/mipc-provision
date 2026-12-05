import unittest

from mipc_provision.key_mask import classify_key_readback


class KeyMaskTests(unittest.TestCase):
    def test_six_stars_are_a_mask_for_any_non_empty_key(self):
        for sent in ("ab", "12345678", "a.bcdefg"):
            self.assertEqual(classify_key_readback("******", sent), "masked")

    def test_empty_readback_is_empty(self):
        self.assertEqual(classify_key_readback("", "a.bcdefg"), "empty")

    def test_star_count_is_not_treated_as_length(self):
        self.assertNotEqual(len("******"), len("ab"))
        self.assertEqual(classify_key_readback("******", "ab"), "masked")


if __name__ == "__main__":
    unittest.main()
