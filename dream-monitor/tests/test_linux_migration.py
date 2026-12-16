"""Linux migration regression tests.

dmclient.des_encrypt() shells out to des_helper.js. The upstream repo shipped
the reference without that file, which broke `cli.py login` on every platform.
The helper added for the Linux deployment must match the pure-Python DES
implementation byte for byte (single block, zero padding, uppercase hex).
"""
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import dm_des  # noqa: E402
import dmclient  # noqa: E402


def expected(text: str, trunc: bool = False) -> str:
    raw = text.encode("utf-8")
    if trunc:
        raw = raw[:8]
    return dm_des.des_block(raw.ljust(8, b"\x00")).hex().upper()


class DesHelperTests(unittest.TestCase):
    def test_node_is_available_for_cli_login(self):
        self.assertIsNotNone(shutil.which("node"), "node is required for des_helper.js")

    def test_long_password_without_trunc_flag_is_rejected(self):
        with self.assertRaises(RuntimeError):
            dmclient.des_encrypt("Example#2026")

    def test_short_password_is_zero_padded_to_one_block(self):
        for password in ("a", "password", "12345678"):
            with self.subTest(password=password):
                self.assertEqual(dmclient.des_encrypt(password), expected(password))

    def test_long_password_is_truncated_like_login_phone(self):
        for password in ("Example#2026", "1234567890"):
            with self.subTest(password=password):
                self.assertEqual(
                    dmclient.des_encrypt(password, trunc=True), expected(password, True)
                )

    def test_utf8_password_uses_byte_length(self):
        for password in ("密码", "密码12345678"):
            trunc = len(password.encode("utf-8")) > 8
            with self.subTest(password=password):
                self.assertEqual(
                    dmclient.des_encrypt(password, trunc=trunc), expected(password, trunc)
                )

    def test_helper_output_is_single_upper_hex_block(self):
        value = dmclient.des_encrypt("password")
        self.assertEqual(len(value), 16)
        self.assertEqual(value, value.upper())
        self.assertRegex(value, r"^[0-9A-F]{16}$")


if __name__ == "__main__":
    unittest.main()
