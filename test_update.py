import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class UpdateScriptTests(unittest.TestCase):
    def run_update(self, board_config):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(Path(__file__).with_name("update.py"), root)
            board = root / "circuitpython/ports/test/boards/example/mpconfigboard.mk"
            board.parent.mkdir(parents=True)
            board.write_text(board_config, encoding="utf-8")
            git = root / "git"
            git.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            git.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = str(root)
            env.pop("GITHUB_ENV", None)
            result = subprocess.run(
                [sys.executable, str(root / "update.py")],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
            )
            output = root / "boards.json"
            boards = json.loads(output.read_text(encoding="utf-8"))["boards"] if output.exists() else None
            return result, boards

    def test_exact_keys_and_whitespace(self):
        result, boards = self.run_update(
            ' USB_VID=0xabc # comment\n'
            '\tUSB_PID = 0X12\n'
            'USB_MANUFACTURER= "Example Devices"\n'
            'USB_PRODUCT = "Test Board" # comment\n'
            'CIRCUITPY_USB_VIDEO = 1\n'
            'OTHER_USB_PID = invalid\n'
            'USB_MANUFACTURER_EXTRA = "Wrong"\n'
            'USB_PRODUCT_EXTRA = "Wrong"\n'
            '# USB_VID = 0x9999\n'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            {"vid": "0ABC", "pid": "0012", "make": "Example Devices", "model": "Test Board"},
            boards,
        )

    def test_invalid_assignments_report_file_and_line(self):
        for key, value in (
            ("USB_VID", "303A"),
            ("USB_PID", "0x12G4"),
            ("USB_VID", "0x12345"),
            ("USB_MANUFACTURER", "Unquoted"),
            ("USB_PRODUCT", '"Unclosed'),
        ):
            with self.subTest(key=key, value=value):
                result, boards = self.run_update(f"{key} = {value}\n")
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(boards)
                self.assertIn(f"mpconfigboard.mk:1: invalid {key} value: {value}", result.stderr)


if __name__ == "__main__":
    unittest.main()
