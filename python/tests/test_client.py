"""Unit tests for the Torque Python SDK."""

import io
import unittest
from urllib.error import HTTPError
from unittest.mock import patch, MagicMock
from torque_client.models import ServerStats
from torque_client.client import TorqueAdminClient


class TestTorqueModels(unittest.TestCase):
    def test_server_stats_parsing(self):
        sample_json = {
            "requests": {
                "total": 12500,
                "2xx": 12000,
                "3xx": 300,
                "4xx": 150,
                "5xx": 50
            },
            "connections": 42,
            "bytes": {
                "sent": 2048000,
                "received": 1024000
            },
            "latency": {
                "mean": 2.45,
                "p50": 1.82,
                "p90": 4.15,
                "p99": 8.70
            }
        }

        stats = ServerStats.from_dict(sample_json)

        self.assertEqual(stats.requests.total, 12500)
        self.assertEqual(stats.requests.status_2xx, 12000)
        self.assertEqual(stats.requests.status_5xx, 50)
        self.assertEqual(stats.connections, 42)
        self.assertEqual(stats.bytes.sent_bytes, 2048000)
        self.assertAlmostEqual(stats.bytes.sent_kb, 2000.0)
        self.assertAlmostEqual(stats.latency.p50_ms, 1.82)
        self.assertAlmostEqual(stats.latency.p99_ms, 8.70)


    def test_stats_counters_reject_non_integer_or_negative_values(self):
        fields = (("connections", None), ("requests", "total"),
                  ("requests", "2xx"), ("requests", "3xx"), ("requests", "4xx"),
                  ("requests", "5xx"), ("bytes", "sent"), ("bytes", "received"))
        for section, key in fields:
            for value in (-1, 1.5, True, "3", None):
                with self.subTest(section=section, key=key, value=value):
                    payload = {section: value if key is None else {key: value}}
                    with self.assertRaises(ValueError):
                        ServerStats.from_dict(payload)
        self.assertEqual(ServerStats.from_dict({"bytes": {"sent": 2**64-1}}).bytes.sent_bytes, 2**64-1)
        self.assertEqual(ServerStats.from_dict({}).connections, 0)

    def test_latency_rejects_negative_values(self):
        for field in ("mean", "p50", "p90", "p99"):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    ServerStats.from_dict({"latency": {field: -0.5}})

    def test_latency_rejects_nonfinite_values(self):
        for field in ("mean", "p50", "p90", "p99"):
            for value in (float("nan"), float("inf"), float("-inf"), "1e999"):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        ServerStats.from_dict({"latency": {field: value}})
        self.assertEqual(ServerStats.from_dict({"latency": {"mean": 0}}).latency.mean_ms, 0)


class TestTorqueAdminClient(unittest.TestCase):
    def setUp(self):
        self.client = TorqueAdminClient("http://127.0.0.1:9090")

    @patch("urllib.request.urlopen")
    def test_is_alive_success(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        self.assertTrue(self.client.is_alive())

    @patch("urllib.request.urlopen")
    def test_health_probes_close_http_error_body(self, mock_urlopen):
        for endpoint, probe in (("healthz", self.client.is_alive), ("ready", self.client.is_ready)):
            with self.subTest(endpoint=endpoint):
                body = io.BytesIO(b"temporarily unavailable")
                mock_urlopen.side_effect = HTTPError(
                    f"http://127.0.0.1:9090/{endpoint}", 503, "Unavailable", {}, body,
                )
                self.assertFalse(probe())
                self.assertTrue(body.closed)

    @patch("urllib.request.urlopen")
    def test_get_stats_success(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.read.return_value = b'{"requests":{"total":100,"2xx":100,"3xx":0,"4xx":0,"5xx":0},"connections":5,"bytes":{"sent":1024,"received":512},"latency":{"mean":1.2,"p50":1.0,"p90":1.8,"p99":2.5}}'
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        stats = self.client.get_stats()
        self.assertEqual(stats.requests.total, 100)
        self.assertEqual(stats.connections, 5)

    @patch("urllib.request.urlopen")
    def test_failed_reload_closes_http_error_body(self, mock_urlopen):
        body = io.BytesIO(b'{"error":"configuration rejected"}')
        mock_urlopen.side_effect = HTTPError(
            "http://127.0.0.1:9090/config/reload", 400, "Bad Request", {}, body,
        )

        self.assertFalse(self.client.trigger_hot_reload())
        self.assertTrue(body.closed)


if __name__ == "__main__":
    unittest.main()
