import io
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[4]
CONFCLI_SRC = REPO_ROOT / ".github" / "tools" / "confcli" / "src"
if str(CONFCLI_SRC) not in sys.path:
    sys.path.insert(0, str(CONFCLI_SRC))

import confcli.main as confcli_main


class DummyHTTPError(Exception):
    def __init__(self, response):
        super().__init__("http error")
        self.response = response


class DummyRequestException(Exception):
    pass


class ConfcliRequestHandlingTests(unittest.TestCase):
    def test_request_exits_with_json_body_for_http_error(self):
        response = SimpleNamespace(status_code=403)
        response.json = lambda: {"message": "forbidden"}
        response.text = json.dumps({"message": "forbidden"})

        requests_stub = SimpleNamespace(
            request=lambda *args, **kwargs: (_ for _ in ()).throw(DummyHTTPError(response)),
            exceptions=SimpleNamespace(
                HTTPError=DummyHTTPError,
                RequestException=DummyRequestException,
            ),
        )

        stderr = io.StringIO()
        with patch.dict(sys.modules, {"requests": requests_stub}):
            with patch("sys.stderr", stderr):
                with self.assertRaises(SystemExit) as ctx:
                    confcli_main._request("GET", "https://example.com", "token")

        self.assertEqual(ctx.exception.code, 1)
        output = stderr.getvalue()
        self.assertIn("HTTP 403", output)
        self.assertIn("forbidden", output)

    def test_request_exits_with_request_exception_message(self):
        requests_stub = SimpleNamespace(
            request=lambda *args, **kwargs: (_ for _ in ()).throw(DummyRequestException("boom")),
            exceptions=SimpleNamespace(
                HTTPError=DummyHTTPError,
                RequestException=DummyRequestException,
            ),
        )

        stderr = io.StringIO()
        with patch.dict(sys.modules, {"requests": requests_stub}):
            with patch("sys.stderr", stderr):
                with self.assertRaises(SystemExit) as ctx:
                    confcli_main._request("GET", "https://example.com", "token")

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("Error: boom", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()