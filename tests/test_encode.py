import unittest

from mipc_provision.encode import enc, enc_val, net_set_message


class EncodeTests(unittest.TestCase):
    def test_dot_in_key_stays_percent_2e(self):
        self.assertEqual(enc_val("a.b"), "a%2Eb")
        self.assertNotIn("%252E", enc_val("a.b"))

    def test_space_is_percent_20(self):
        self.assertEqual(enc_val("lab net"), "lab%20net")

    def test_escape_set_encodes_plus(self):
        self.assertEqual(enc_val("a+b"), "a%2Bb")

    def test_net_set_body_matches_vendor_shape(self):
        query = enc(net_set_message("N", "S", "lab net", "a.b"))
        self.assertIn("dinfo_ifs_token=ra0", query)
        self.assertIn("dinfo_ifs_phy_conf_mode=wificlient", query)
        self.assertIn("dinfo_ifs_wifi_client_conf_ssid=lab%20net", query)
        self.assertIn("dinfo_ifs_wifi_client_conf_key=a%2Eb", query)
        self.assertIn("dinfo_dns_conf_mode=dhcp", query)
        self.assertNotIn("auth_mod", query)
        self.assertNotIn("encrypt_mod", query)

    def test_doubled_dot_is_opt_in(self):
        msg = net_set_message("N", "S", "lab", "a.b")
        self.assertIn("key=a%252Eb", enc(msg, key_dot="%252E"))


if __name__ == "__main__":
    unittest.main()
