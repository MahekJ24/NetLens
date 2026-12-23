import unittest
from unittest.mock import patch
from django.test import Client
from inspector import probe


class Tests(unittest.TestCase):
    def test_home(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")
        self.assertContainsForm(client.get("/"))
        self.assertEqual(client.post("/", {"url": "example.com"}).status_code, 403)

    def assertContainsForm(self, response):
        self.assertIn(b"csrfmiddlewaretoken", response.content)

    def test_invalid(self):
        for value in [
            "ftp://example.com",
            "http://x@example.org",
            "https://example.com:8080",
            "",
        ]:
            with self.assertRaises(ValueError):
                probe.parse(value)

    def test_mixed_dns(self):
        with patch(
            "socket.getaddrinfo",
            return_value=[(0, 0, 0, 0, (ip, 80)) for ip in ["8.8.8.8", "127.0.0.1"]],
        ):
            with self.assertRaises(ValueError):
                probe.resolve("example.com", 80)

    @patch("inspector.probe.ssl.create_default_context")
    @patch("inspector.probe.socket.create_connection")
    @patch("inspector.probe.http.client.HTTPConnection")
    @patch("inspector.probe.resolve")
    def test_redirect(self, resolve, connection, connect, context):
        resolve.side_effect = [(["8.8.8.8"], "8.8.8.8"), ValueError()]
        tls = context.return_value.wrap_socket.return_value
        tls.version.return_value = "TLSv1.3"
        tls.cipher.return_value = ("TLS_AES_128_GCM_SHA256",)
        tls.getpeercert.side_effect = [
            {
                "subject": (),
                "notBefore": "Jan  1 00:00:00 2025 GMT",
                "issuer": ((("organizationName", "Example CA"),),),
                "notAfter": "Jan  1 00:00:00 2030 GMT",
            },
            b"test",
        ]
        conn = connection.return_value
        response = conn.getresponse.return_value.__enter__.return_value
        response.status = 302
        response.getheader.return_value = "http://127.0.0.1/"
        page = Client(HTTP_HOST="localhost").post(
            "/", {"url": "example.org/path?key=abc"}
        )
        self.assertIn(b"Example CA", page.content)
        self.assertIn(b"Private destinations", page.content)
        self.assertEqual(conn.request.call_args.args, ("GET", "/path"))
        connect.assert_called_once_with(("8.8.8.8", 443), timeout=4)
