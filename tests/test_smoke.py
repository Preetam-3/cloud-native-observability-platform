import json
import unittest
from unittest.mock import patch
from urllib.error import URLError

from scripts.smoke_test import check_stack, collector_up


def payload(*values):
    return {"status": "success", "data": {"result": [{"value": [0, str(v)]} for v in values]}}


class CollectorStatusTests(unittest.TestCase):
    def test_all_targets_up(self):
        self.assertTrue(collector_up(payload(1, 1)))

    def test_target_down(self):
        self.assertFalse(collector_up(payload(1, 0)))

    def test_missing_target(self):
        self.assertFalse(collector_up(payload()))

    def test_query_error(self):
        self.assertFalse(collector_up({"status": "error"}))


class StackTests(unittest.TestCase):
    @patch("scripts.smoke_test.fetch")
    def test_healthy_stack(self, fetch):
        def response(url, timeout):
            if "/api/v1/query" in url:
                return json.dumps(payload(1))
            if "/api/health" in url:
                return json.dumps({"status": "healthy", "database": "ok"})
            return "ready"
        fetch.side_effect = response
        results = check_stack()
        self.assertEqual(len(results), 8)
        self.assertTrue(all(not error for _, error in results))

    @patch("scripts.smoke_test.fetch", side_effect=URLError("connection refused"))
    def test_unreachable_services(self, fetch):
        results = check_stack()
        self.assertEqual(len(results), 8)
        self.assertTrue(all("connection refused" in error for _, error in results))

    @patch("scripts.smoke_test.fetch", return_value="invalid-json")
    def test_invalid_api_response(self, fetch):
        results = dict(check_stack())
        self.assertTrue(results["demo app"])
        self.assertTrue(results["collector scrape"])
        self.assertTrue(results["grafana"])


if __name__ == "__main__":
    unittest.main()
