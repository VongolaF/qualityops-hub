import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[4]
CONFCLI_SRC = REPO_ROOT / ".github" / "tools" / "confcli" / "src"
if str(CONFCLI_SRC) not in sys.path:
    sys.path.insert(0, str(CONFCLI_SRC))

import confcli.main as confcli_main


class ConfcliBasicTests(unittest.TestCase):
    def test_find_env_file_walks_up_to_repo_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            nested = root / "a" / "b" / "c"
            nested.mkdir(parents=True)
            env_file = root / ".env"
            env_file.write_text("CONFLUENCE_URL=https://example.com\n", encoding="utf-8")

            with patch.object(confcli_main.Path, "resolve", return_value=nested / "main.py"):
                found = confcli_main._find_env_file()

            self.assertEqual(found, env_file)

    def test_main_without_command_prints_help_and_exits_nonzero(self):
        stdout = io.StringIO()
        with patch.object(sys, "argv", ["confcli"]):
            with patch("sys.stdout", stdout):
                with self.assertRaises(SystemExit) as ctx:
                    confcli_main.main()

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("usage:", stdout.getvalue().lower())

    def test_get_config_exits_when_url_missing(self):
        stderr = io.StringIO()
        with patch.dict(os.environ, {"CONFLUENCE_PERSONAL_TOKEN": "token-123"}, clear=True):
            with patch("sys.stderr", stderr):
                with self.assertRaises(SystemExit) as ctx:
                    confcli_main._get_config()

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("CONFLUENCE_URL not set", stderr.getvalue())

    def test_get_config_exits_when_token_missing(self):
        stderr = io.StringIO()
        with patch.dict(os.environ, {"CONFLUENCE_URL": "https://confluence.example.com"}, clear=True):
            with patch("sys.stderr", stderr):
                with self.assertRaises(SystemExit) as ctx:
                    confcli_main._get_config()

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("CONFLUENCE_PERSONAL_TOKEN not set", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()