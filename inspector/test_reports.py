import base64
import csv
import io
import json
import re
from unittest import TestCase
from unittest.mock import patch
from django.test import Client
from . import enrichment, reports

HOP = dict(
    host="www.example.com",
    path="/docs",
    scheme="https",
    status=200,
    peer="192.0.2.2",
    addresses=["192.0.2.2"],
    total=100,
    phases=[
        ("DNS", 10, 10),
        ("TCP", 25, 25),
        ("TLS setup", 30, 30),
        ("HTTP headers", 35, 35),
    ],
    protocol="TLSv1.3",
    issuer="Example CA",
    fingerprint_sha256="a" * 64,
    headers={"Server": "cloudflare", "CF-Cache-Status": "HIT", "ETag": "=1+1"},
)


class ReportTests(TestCase):
    @patch("inspector.reports.enrich")
    @patch("inspector.views.inspect_url", return_value=([HOP, HOP], ""))
    def test_downloads(self, inspect, enrich):
        page = Client(HTTP_HOST="localhost").post(
            "/", {"url": "https://www.example.com/docs?token=secret"}
        )
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b"<details", page.content)
        self.assertLess(
            page.content.index(b'id="hop-2"'), page.content.index(b'id="exports"')
        )
        self.assertIn(b"SHA-256 fingerprint", page.content)
        inspect.assert_called_once()
        enrich.assert_not_called()
        blobs = [
            base64.b64decode(b) for b in re.findall(rb';base64,([^"]+)', page.content)
        ]
        data = json.loads(blobs[0])
        self.assertEqual(data["measured_ms"], 200)
        self.assertEqual(data["hops"][0]["phases"][2]["start_percent"], 35)
        rows = list(csv.DictReader(io.StringIO(blobs[1].decode("utf-8-sig"))))
        self.assertTrue(all(r["generated_utc"] == data["generated_utc"] for r in rows))
        self.assertIn("'=1+1", [r["value"] for r in rows])
        self.assertTrue(blobs[2].startswith(b"%PDF"))
        self.assertNotIn(b"secret", page.content)

    @patch("inspector.enrichment.records", side_effect=TimeoutError)
    @patch("inspector.enrichment.registration", side_effect=TimeoutError)
    @patch(
        "inspector.enrichment.network", return_value={"first_as_holder": "Amazon.com"}
    )
    def test_partial_results(self, network, registration, records):
        result = reports.snapshot([HOP], "", True)["hops"][0]["sections"]
        self.assertEqual(result["Delivery"]["likely_cdn"], "Cloudflare")
        self.assertIsNone(result["Network"]["possible_host"])
        self.assertIsNone(result["Registration"]["registrar"])
        registration.assert_called_with("example.com")
        self.assertEqual(records.call_count, 9)
        plain = reports.snapshot([dict(HOP, headers={})], "", True)
        self.assertEqual(
            plain["hops"][0]["sections"]["Network"]["possible_host"], "AWS"
        )

    @patch("inspector.enrichment.fetch")
    def test_registry(self, fetch):
        fetch.side_effect = [
            {"services": [[["com"], ["https://registry.example/"]]]},
            {
                "entities": [
                    {
                        "roles": ["registrar"],
                        "vcardArray": [
                            "vcard",
                            [["fn", {}, "text", "Example Registrar"]],
                        ],
                    }
                ],
                "events": [{"eventAction": "registration", "eventDate": "2020-01-01"}],
            },
        ]
        info = enrichment.registration("example.com")
        self.assertEqual(info["registrar"], "Example Registrar")
        self.assertEqual(info["registered"], "2020-01-01")

    @patch("inspector.enrichment.fetch")
    def test_network(self, fetch):
        fetch.side_effect = [
            {"data": {"prefix": "192.0.2.0/24", "asns": [64500]}},
            {"data": {"holder": "Example"}},
        ]
        self.assertEqual(enrichment.network(HOP["peer"])["asn"], "AS64500")
