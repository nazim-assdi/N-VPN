import importlib.util
import os
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("provision.py")
SPEC = importlib.util.spec_from_file_location("nvpn_hetzner_provision", MODULE_PATH)
PROVISION = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(PROVISION)

class ProvisioningTests(unittest.TestCase):
    def test_only_real_provider_locations_are_listed(self):
        self.assertEqual(set(PROVISION.LOCATIONS), {"fsn1", "nbg1", "hel1", "ash", "hil", "sin"})
        self.assertEqual(PROVISION.LOCATIONS["sin"]["city"], "Singapore")
        self.assertEqual(PROVISION.LOCATIONS["ash"]["countryCode"], "US")
        self.assertEqual(PROVISION.LOCATIONS["ash"]["recommendedServerType"], "cpx21")
        self.assertEqual(PROVISION.LOCATIONS["hil"]["recommendedServerType"], "cpx21")
        self.assertEqual(PROVISION.LOCATIONS["nbg1"]["recommendedServerType"], "cpx22")
        self.assertEqual(PROVISION.LOCATIONS["hel1"]["recommendedServerType"], "cpx22")
        self.assertEqual(PROVISION.LOCATIONS["sin"]["recommendedServerType"], "cpx22")

    def test_ssh_cidrs_must_be_explicit_and_valid(self):
        with self.assertRaises(PROVISION.ProvisionError):
            PROVISION.parse_cidrs("[]")
        with self.assertRaises(PROVISION.ProvisionError):
            PROVISION.parse_cidrs('["not-a-cidr"]')
        self.assertEqual(PROVISION.parse_cidrs('["203.0.113.9/32"]'), ["203.0.113.9/32"])

    def test_ssh_public_key_is_validated(self):
        with self.assertRaises(PROVISION.ProvisionError):
            PROVISION.validate_ssh_key("")
        with self.assertRaises(PROVISION.ProvisionError):
            PROVISION.validate_ssh_key("ssh-ed25519 bad")
        blob = bytes.fromhex("0000000b") + b"ssh-ed25519" + bytes.fromhex("00000020") + bytes([7]) * 32
        valid = "ssh-ed25519 " + __import__("base64").b64encode(blob).decode("ascii")
        self.assertEqual(PROVISION.validate_ssh_key(valid), valid)

    def test_cloud_init_contains_bootstrap_and_enrollment_helper(self):
        user_data = PROVISION.render_user_data(PROVISION.LOCATIONS["sin"])
        self.assertIn("#cloud-config", user_data)
        self.assertIn("/usr/local/sbin/nvpn-bootstrap", user_data)
        self.assertIn("/usr/local/sbin/nvpn-enroll-client", user_data)
        self.assertIn("/usr/local/sbin/nvpn-verify-gateway", user_data)
        self.assertIn("runcmd:", user_data)
        self.assertNotIn("@@LOCATION_ID@@", user_data)

    def test_gateway_firewall_limits_client_input_and_requires_stateful_return(self):
        bootstrap = (MODULE_PATH.parent / "bootstrap.sh").read_text(encoding="utf-8")
        self.assertIn('chain input {', bootstrap)
        self.assertIn('ip daddr 10.64.0.1 udp dport 53 counter accept', bootstrap)
        self.assertIn('ip daddr 10.64.0.1 tcp dport 53 counter accept', bootstrap)
        self.assertIn('iifname "wg-client" counter drop', bootstrap)
        self.assertIn('ct state established,related counter accept', bootstrap)
        self.assertIn('ip daddr 10.64.0.0/16 counter drop', bootstrap)
        self.assertIn('ip6 daddr fd64:64::/64 counter drop', bootstrap)

    def test_provisioning_requires_exact_confirmation(self):
        parser = PROVISION.make_parser()
        args = parser.parse_args(["--location", "sin"])
        old = os.environ.get("HCLOUD_TOKEN")
        os.environ["HCLOUD_TOKEN"] = "test-token-that-is-not-used"
        try:
            with self.assertRaises(PROVISION.ProvisionError):
                PROVISION.provision(args)
        finally:
            if old is None:
                os.environ.pop("HCLOUD_TOKEN", None)
            else:
                os.environ["HCLOUD_TOKEN"] = old

if __name__ == "__main__":
    unittest.main()
