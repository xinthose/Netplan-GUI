"""Exercise the API against a temporary Netplan root. Never apply host changes."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/assets/rest"))
import rest

STATIC = dict(gateway="", addresses=["192.0.2.10/24"], nameservers=["192.0.2.2"])
WIFI = dict(**STATIC, ssid="Test", ssidPassword="test-password", deleteWiFi=False)
MAC = "02:00:00:00:00:01"


class ApiTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.file = root / "etc/netplan/test.yaml"
        self.file.parent.mkdir(parents=True)
        self.file.write_text("network:\n  version: 2\n")
        password = root / "password"
        password.write_text("test-admin")
        password.chmod(0o600)
        self.enterContext(patch.multiple(rest, NETPLAN=self.file, SYSTEM_ROOT=root,
                                         PASSWORD=password, LOG_DIR=root))
        self.client = self.enterContext(TestClient(rest.app, base_url="http://localhost"))
        self.client.auth = ("admin", "test-admin")
        self.client.headers["X-Netplan-GUI"] = "1"
        self.runner = self.enterContext(patch.object(rest, "run_netplan"))

    def save(self, route, data):
        result = self.client.post(route, json=data)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        return yaml.safe_load(self.file.read_text())["network"]

    def test_ethernet_status(self):
        devices = rest.SYSTEM_ROOT / "sys/class/net"
        for name in ("eno1", "wlp10s0"):
            port = devices / name
            (port / "device").mkdir(parents=True)
            (port / "type").write_text("1")
            (port / "operstate").write_text("up\n")

        def status(index):
            response = self.client.get(f"/get_eth{index}_status")
            self.assertEqual(response.status_code, 200)
            return response.json()["response"]

        self.assertEqual(status(0), "eno1: up")
        self.assertEqual(status(1), "Ethernet 2: no wired interface detected.")
        (devices / "eth0").mkdir()
        (devices / "eth0/operstate").write_text("down\n")
        self.assertEqual(status(0), "eth0: down")
        self.assertEqual(status(1), "eno1: up")
        (devices / "eno1").rename(devices / "eth1")
        self.assertEqual(status(1), "eth1: up")

    def test_auth(self):
        self.assertEqual(self.client.get("/get_interfaces", auth=None).status_code, 401)
        self.assertEqual(self.client.post("/apply", auth=("admin", "bad")).status_code, 401)
        self.assertEqual(self.client.get("/reboot_station").status_code, 405)
        del self.client.headers["X-Netplan-GUI"]
        self.assertEqual(self.client.post("/apply").status_code, 403)
        self.runner.assert_not_called()

    def test_logs_rotate_and_clear_without_recording_secrets(self):
        path = rest.LOG_DIR / rest.LOG_NAME
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.save("/submitWiFi", WIFI)
        self.client.get("/get_interfaces?token=private-query", auth=None)
        text = self.client.get("/logs").text
        self.assertIn("Netplan GUI API started", text)
        self.assertIn("POST /submitWiFi 200", text)
        self.assertIn("GET /get_interfaces 401", text)
        for secret in ("test-admin", "test-password", "private-query"):
            self.assertNotIn(secret, text)

        handler = rest.logger.handlers[0]
        with patch.object(handler, "maxBytes", 1):
            for i in range(5):
                rest.logger.info("rotation %d", i)
        self.assertEqual(len(rest.logs()), 4)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in rest.logs()))
        self.assertIn("rotation 1", self.client.get("/logs").text)
        self.assertEqual(self.client.post("/clear_all_log_files").status_code, 200)
        self.assertNotIn("rotation", self.client.get("/logs").text)

    def test_auth_fails_closed(self):
        rest.PASSWORD.chmod(0o644)
        self.assertEqual(self.client.get("/get_interfaces").status_code, 503)
        rest.PASSWORD.unlink()
        self.assertEqual(self.client.get("/get_interfaces").status_code, 503)

    def test_protect_other_wifi_and_reject_accidental_open_network(self):
        self.file.write_text("network: {version: 2, wifis: {other: {}}}")
        blank = dict(WIFI, ssidPassword="")
        self.assertEqual(self.client.post("/submitWiFi", json=blank).status_code, 422)
        self.save("/submitWiFi", dict(blank, openNetwork=True))
        network = self.save("/submitWiFi", dict(blank, deleteWiFi=True))
        self.assertEqual(network["wifis"], {"other": {}})

    def test_wifi(self):
        self.save("/submitWiFi", WIFI)
        result = self.client.get("/get_interfaces")
        self.assertEqual(result.json()["wifi_ssid"], "Test")
        self.assertNotIn("test-password", result.text)
        blank = dict(WIFI, ssidPassword="")
        network = self.save("/submitWiFi", blank)
        self.assertEqual(network["wifis"]["wlp1s0"]["access-points"]["Test"]["password"], "test-password")
        network = self.save("/submitWiFi", dict(blank, openNetwork=True))
        self.assertEqual(network["wifis"]["wlp1s0"]["access-points"]["Test"], {})
        for _ in range(2):
            self.assertNotIn("wifis", self.save("/submitWiFi", dict(blank, deleteWiFi=True)))

    def test_bridge_and_dhcp_preserve_other_interfaces(self):
        self.file.write_text("network: {version: 2, ethernets: {extra: {}}, bridges: {br1: {}}}")
        network = self.save("/submitBridge", dict(STATIC, mac1=MAC, mac2="02:00:00:00:00:02"))
        self.assertEqual(network["bridges"]["br0"]["nameservers"]["addresses"], STATIC["nameservers"])
        self.assertIn("extra", network["ethernets"])
        for i in (1, 2):
            network = self.save(f"/submitEth{i}", dict(STATIC, mac=MAC, dhcp=True, addresses=[], deleteEth=False))
            self.assertEqual(network["bridges"], {"br1": {}})
            self.assertTrue(network["ethernets"][f"eth{i-1}"]["dhcp4"])

    def test_failed_validation_preserves_file(self):
        before = self.file.read_bytes()
        self.runner.side_effect = rest.HTTPException(422, "rejected")
        self.assertEqual(self.client.post("/submitWiFi", json=WIFI).status_code, 422)
        self.assertEqual(self.file.read_bytes(), before)

    def test_explicit_apply(self):
        self.save("/submitWiFi", WIFI)
        self.assertEqual(self.runner.call_args.args[0], "generate")
        self.assertEqual(self.client.post("/apply").status_code, 200)
        self.runner.assert_called_with("apply")

    @unittest.skipUnless(shutil.which("netplan"), "Netplan not installed")
    def test_real_generate_in_temporary_root(self):
        with patch.object(rest, "run_netplan", REAL_RUNNER):
            self.save("/submitWiFi", WIFI)
            before = self.file.read_bytes()
            invalid = dict(WIFI, addresses=["not-an-address"])
            self.assertEqual(self.client.post("/submitWiFi", json=invalid).status_code, 422)
            self.assertEqual(self.file.read_bytes(), before)


REAL_RUNNER = rest.run_netplan
