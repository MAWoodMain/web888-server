"""Offline regression tests for tools/private_config.py."""

import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "tools" / "private_config.py"
ADMIN = {
    "admin_password": "test-admin-secret",
    "user_password": "test-listener-secret",
    "mqtt_password": "test-mqtt-secret",
    "mqtt_user": "test-broker-user",
    "api_key": "test-api-secret",
    "ip_address": {"use_static": True, "ip": "192.0.2.20"},
    "port": 18073,
    "admin_auto_login": True,
    "user_auto_login": True,
    "kiwisdr_com_register": True,
    "sdr_hu_register": True,
    "auto_add_nat": True,
    "duc_enable": True,
    "console_local": False,
}
RECEIVER = {
    "chan_no_pwd": 2,
    "sdr_hu_dom_sel": 3,
    "rx_name": "Récepteur",
    "init": {"cw_offset": 500},
}


class PrivateConfigTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.admin = self.directory / "admin.json"
        self.receiver = self.directory / "websdr.json"
        self.admin.write_text(json.dumps(ADMIN))
        self.receiver.write_text(json.dumps(RECEIVER))

    def invoke(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(TOOL), str(self.directory), *args],
            capture_output=True, text=True, timeout=10,
        )
        output = result.stdout + result.stderr
        for key in ("admin_password", "user_password", "api_key", "mqtt_password", "mqtt_user"):
            self.assertNotIn(ADMIN[key], output)
        self.assertEqual(result.returncode == 0, success, output)
        return output

    def snapshot(self):
        return {path.name: path.read_bytes() for path in self.directory.iterdir()}

    def test_disable_mqtt_preserves_credentials(self):
        self.invoke("--apply")
        config = json.loads(self.admin.read_bytes())
        self.admin.write_text(json.dumps(dict(config, mqtt_server="broker.example")))
        output = self.invoke("--apply")
        self.assertIn("mqtt_server", output)
        self.assertNotIn("broker.example", output)
        self.assertEqual(json.loads(self.admin.read_bytes()), config)

    def test_preview_is_read_only(self):
        before = self.snapshot()
        output = self.invoke()
        self.assertIn("admin_auto_login", output)
        self.assertIn("chan_no_pwd", output)
        self.assertEqual(before, self.snapshot())

    def test_apply_preserves_settings_and_credentials_and_is_idempotent(self):
        original = self.snapshot()
        self.invoke("--apply")
        expected = dict(
            ADMIN, admin_auto_login=False, user_auto_login=False,
            kiwisdr_com_register=False, sdr_hu_register=False,
            auto_add_nat=False, duc_enable=False, console_local=True,
        )
        self.assertEqual(json.loads(self.admin.read_bytes()), expected)
        self.assertEqual(json.loads(self.receiver.read_bytes()),
                         dict(RECEIVER, chan_no_pwd=0, sdr_hu_dom_sel=0))
        backup, = self.directory.glob("backup-*")
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o700)
        for name, data in original.items():
            self.assertEqual((backup / name).read_bytes(), data)
            for folder in (backup, self.directory):
                self.assertEqual(stat.S_IMODE((folder / name).stat().st_mode), 0o600)
        self.invoke("--apply")
        self.assertEqual(list(self.directory.glob("backup-*")), [backup])

    def test_add_missing_settings_with_correct_json_types(self):
        self.admin.write_text(json.dumps({
            "admin_password": ADMIN["admin_password"],
            "user_password": ADMIN["user_password"],
        }))
        self.receiver.write_text("{}")
        self.invoke("--apply")
        admin = json.loads(self.admin.read_bytes())
        self.assertIs(admin["admin_auto_login"], False)
        self.assertIs(admin["user_auto_login"], False)
        self.assertIs(admin["console_local"], True)
        receiver = json.loads(self.receiver.read_bytes())
        for key in ("chan_no_pwd", "sdr_hu_dom_sel"):
            self.assertIs(type(receiver[key]), int)
            self.assertEqual(receiver[key], 0)

    def test_invalid_credentials_do_not_change_files(self):
        for value in ("", "  ", "changeme", "(encrypted)", None, 42, ADMIN["user_password"]):
            with self.subTest(value=value):
                self.admin.write_text(json.dumps(dict(ADMIN, admin_password=value)))
                before = self.snapshot()
                self.invoke("--apply", success=False)
                self.assertEqual(self.snapshot(), before)

    def test_validate_both_files_before_writing(self):
        for invalid in ("[]", "{", '{"chan_no_pwd":0,"chan_no_pwd":1}'):
            with self.subTest(invalid=invalid):
                self.receiver.write_text(invalid)
                before = self.snapshot()
                self.invoke("--apply", success=False)
                self.assertEqual(self.snapshot(), before)

    def test_reject_symlink(self):
        target = self.receiver.rename(self.directory / "other.json")
        self.receiver.symlink_to(target)
        before = self.snapshot()
        self.invoke("--apply", success=False)
        self.assertTrue(self.receiver.is_symlink())
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
