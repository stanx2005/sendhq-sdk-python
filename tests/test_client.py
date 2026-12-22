import io
import json
import os
import unittest
from email.message import Message
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from sendhq import SendHQ, SendHQError
from sendhq._transport import NoRedirect


class Reply(io.BytesIO):
    status = 202
    headers = {"Content-Type": "application/json"}


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.opener = Mock()
        self.opener.open.side_effect = lambda *args, **kwargs: Reply(b'{"id":"accepted"}')
        self.patch = patch("sendhq._transport.build_opener", return_value=self.opener)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.client = SendHQ("demo-key", base_url="https://app.sendhq.app")

    def test_send_and_read_use_openapi_wire_shape(self):
        message = {"from": "sender@example.com", "to": "reader@example.net", "subject": "Example", "text": "Hello"}
        response = self.client.send_email(message, idempotency_key="receipt-1")
        request = self.opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://app.sendhq.app/api/emails")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer demo-key")
        self.assertEqual(request.get_header("Idempotency-key"), "receipt-1")
        self.assertEqual(json.loads(request.data), message)
        self.assertEqual((response.status, response.data), (202, {"id": "accepted"}))
        self.client.get_email("email with space")
        self.assertTrue(self.opener.open.call_args.args[0].full_url.endswith("/email%20with%20space"))
        self.client.list_emails(query={"limit": 7, "to": "reader+test@example.net"})
        self.assertTrue(self.opener.open.call_args.args[0].full_url.endswith("?limit=7&to=reader%2Btest%40example.net"))

    def test_anonymous_health_and_configured_origin(self):
        with patch.dict(os.environ, {"SENDHQ_API_KEY": "environment-key", "SENDHQ_BASE_URL": "http://localhost:5100"}):
            client = SendHQ()
        client.get_health()
        request = self.opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:5100/api/health")
        self.assertIsNone(request.get_header("Authorization"))
        client.list_emails()
        self.assertEqual(self.opener.open.call_args.args[0].get_header("Authorization"), "Bearer environment-key")

    def test_http_error_retains_code_and_response_headers(self):
        headers = Message()
        headers["Retry-After"] = "10"
        self.opener.open.side_effect = HTTPError("https://app.sendhq.app/api/emails", 429, "Too Many Requests", headers,
                                               io.BytesIO(b'{"error":{"type":"rate_limited"}}'))
        with self.assertRaises(SendHQError) as raised:
            self.client.list_emails()
        self.assertEqual((raised.exception.status, raised.exception.code), (429, "rate_limited"))
        self.assertEqual(raised.exception.response.headers["retry-after"], "10")

    def test_rejects_wrong_origin_and_unsafe_parameters(self):
        for origin in ("http://example.com", "https://user@example.com", "https://example.com/path"):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                SendHQ("demo-key", base_url=origin)
        with self.assertRaises(ValueError):
            SendHQ("").list_emails()
        with self.assertRaises(ValueError):
            self.client.get_email("..")
        with self.assertRaises(ValueError):
            self.client.list_emails(query={"unsupported": "value"})
        self.opener.open.assert_not_called()
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.com"))


if __name__ == "__main__":
    unittest.main()
