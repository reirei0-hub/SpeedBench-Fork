"""HTTP error body logging (redacted, length-capped)."""

import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from speedbench.api import HTTP_ERROR_BODY_LIMIT, EndpointError, redact_http_body


class FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self, size: int = -1) -> bytes:
        return self._body[:size]


class RejectEffort(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def do_POST(self):
        body = b'{"error": "chat template: Unexpected reasoning effort medium."}'
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class HttpErrorBody(unittest.TestCase):
    def test_redact_truncates_to_limit(self):
        out = redact_http_body("z" * 1000)
        self.assertEqual(len(out), HTTP_ERROR_BODY_LIMIT)

    def test_redact_removes_secrets_and_newlines(self):
        out = redact_http_body('{"error":\n  "Bearer abcdef1234567890 sk-live-abcdefgh1234"}')
        self.assertNotIn("\n", out)
        self.assertNotIn("abcdef1234567890", out)
        self.assertNotIn("sk-live-abcdefgh1234", out)

    def test_error_body_reads_response(self):
        from speedbench.api import error_body

        self.assertEqual(error_body(FakeResponse(b'{"error":"bad"}')), '{"error":"bad"}')
        self.assertEqual(error_body(FakeResponse(b"")), "")

    def test_endpoint_error_carries_server_body(self):
        from speedbench.api import Endpoint

        server = ThreadingHTTPServer(("127.0.0.1", 0), RejectEffort)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/v1"
            with Endpoint(url, 5) as endpoint:
                with self.assertRaises(EndpointError) as ctx:
                    with endpoint.open("POST", "/chat/completions", b"{}"):
                        pass
        finally:
            server.shutdown()
            server.server_close()
        self.assertIn("HTTP 400", str(ctx.exception))
        self.assertIn("Unexpected reasoning effort", str(ctx.exception))
        self.assertLessEqual(len(str(ctx.exception)), HTTP_ERROR_BODY_LIMIT + 12)


if __name__ == "__main__":
    unittest.main()
