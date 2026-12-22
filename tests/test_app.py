import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


class ExtractJsonTests(unittest.TestCase):
    def test_extracts_json_from_verbose_output(self):
        output = '* TLS handshake\n{"ipsec":{"address":"192.168.1.10"}}\ntrailing output'
        self.assertEqual(app.extract_json(output), {"ipsec": {"address": "192.168.1.10"}})

    def test_returns_none_without_json(self):
        self.assertIsNone(app.extract_json("no json here"))


class RemoteCurlTests(unittest.TestCase):
    @patch("app.subprocess.run")
    def test_parses_json_and_uses_captured_output(self, run_mock):
        run_mock.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout='{"address":"192.168.1.10"}', stderr=""
        )
        result = app.run_remote_curl("192.168.1.198", "1.0")
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"], {"address": "192.168.1.10"})
        kwargs = run_mock.call_args.kwargs
        self.assertEqual(kwargs["stdout"], subprocess.PIPE)
        self.assertEqual(kwargs["stderr"], subprocess.PIPE)
        self.assertTrue(kwargs["universal_newlines"])
        self.assertFalse(kwargs["check"])

    @patch("app.subprocess.run")
    def test_warns_when_json_is_found_with_error_code(self, run_mock):
        run_mock.return_value = subprocess.CompletedProcess(
            args=[], returncode=6, stdout='{"address":"192.168.1.10"}', stderr=""
        )
        result = app.run_remote_curl("192.168.1.198", "1.0")
        self.assertTrue(result["ok"])
        self.assertIn("warning", result)

    @patch("app.subprocess.run")
    def test_reports_missing_json(self, run_mock):
        run_mock.return_value = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="error", stderr="failed"
        )
        result = app.run_remote_curl("192.168.1.198", "1.0")
        self.assertFalse(result["ok"])
        self.assertEqual(result["exitCode"], 1)
        self.assertIn("aucun JSON", result["error"])

    @patch("app.subprocess.run")
    def test_handles_timeout(self, run_mock):
        run_mock.side_effect = subprocess.TimeoutExpired(cmd="ssh", timeout=app.SSH_TIMEOUT)
        result = app.run_remote_curl("192.168.1.198", "1.0")
        self.assertFalse(result["ok"])
        self.assertTrue(result["timedOut"])


class SshCommandTests(unittest.TestCase):
    def test_builds_ssh_command_with_requested_ip_and_version(self):
        command = app.build_ssh_command("192.168.2.10", "2.0")
        self.assertEqual(command[0], "ssh")
        self.assertIn(app.SSH_TARGET, command)
        self.assertIn("ServerAliveInterval=60", command)
        self.assertIn("https://192.168.2.10/iAPI/db/cfg?depth=99", command[-1])
        self.assertIn("X-ERDF-API-VERSION:2.0", command[-1])
        self.assertNotIn("body.ipv4.address", command[-1])
        self.assertTrue(command[-1].startswith("curl "))

    def test_rejects_ip_outside_fixed_prefix(self):
        with self.assertRaises(ValueError):
            app.build_ssh_command("10.0.0.1", "1.0")

    def test_rejects_invalid_octet(self):
        with self.assertRaises(ValueError):
            app.build_ssh_command("192.168.1.256", "1.0")

    def test_rejects_unsupported_api_version(self):
        with self.assertRaises(ValueError):
            app.build_ssh_command("192.168.1.1", "3.0")


if __name__ == "__main__":
    unittest.main()
