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


class ConfcliEnvLoadingTests(unittest.TestCase):
    def test_manual_env_loader_expands_variable_aliases(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            env_file = temp_path / ".env"
            env_file.write_text(
                "CONFLUENCE_BASE_URL=https://confluence.example.com/wiki\n"
                "CONFLUENCE_URL=${CONFLUENCE_BASE_URL}\n"
                "CONFLUENCE_PAT=token-123\n"
                "CONFLUENCE_PERSONAL_TOKEN=${CONFLUENCE_PAT}\n",
                encoding="utf-8",
            )

            with patch.object(confcli_main, "_find_env_file", return_value=env_file):
                with patch.dict(os.environ, {}, clear=True):
                    confcli_main._load_env()

                    self.assertEqual(
                        os.environ.get("CONFLUENCE_URL"),
                        "https://confluence.example.com/wiki",
                    )
                    self.assertEqual(
                        os.environ.get("CONFLUENCE_PERSONAL_TOKEN"),
                        "token-123",
                    )


if __name__ == "__main__":
    unittest.main()
