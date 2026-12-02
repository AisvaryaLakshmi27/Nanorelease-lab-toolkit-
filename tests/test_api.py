import json
import threading
import unittest
import urllib.error
import urllib.request

from nanorelease.api import create_server


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = create_server(port=0, quiet=True)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def call(self, path, body=None):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     method="POST" if body is not None else "GET", headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                raw = r.read()
                return r.status, r.headers["Content-Type"], raw
        except urllib.error.HTTPError as e:
            return e.code, e.headers["Content-Type"], e.read()

    def test_dashboard_is_served(self):
        st, ct, raw = self.call("/")
        self.assertEqual(st, 200); self.assertIn("text/html", ct); self.assertIn(b"nanorelease lab", raw)

    def test_analyze_then_verify_roundtrip(self):
        _, _, raw = self.call("/v1/demo/release_ph55")
        inputs = {"csv": json.loads(raw)["csv"]}
        st, _, raw = self.call("/v1/analyze", {"kind": "release_fit", "inputs": inputs})
        out = json.loads(raw)
        self.assertEqual((st, out["result"]["best"]), (200, "weibull"))
        _, _, raw = self.call("/v1/verify", {"receipt": out["receipt"], "kind": "release_fit", "inputs": inputs})
        self.assertTrue(json.loads(raw)["valid"])

    def test_errors_are_clean(self):
        st, _, raw = self.call("/v1/analyze", {"kind": "release_fit", "inputs": {"csv": "1,2\n"}})
        self.assertEqual(st, 400); self.assertIn("need at least", json.loads(raw)["error"])
        self.assertEqual(self.call("/v1/analyze", {"kind": "zzz"})[0], 400)
        self.assertEqual(self.call("/v1/demo/none")[0], 404)
        self.assertEqual(self.call("/nowhere")[0], 404)

    def test_all_demo_datasets_served(self):
        for n in ("release_ph74", "release_ph55", "dose_free_target", "dose_nano_target", "dose_free_normal", "dose_nano_normal"):
            self.assertEqual(self.call(f"/v1/demo/{n}")[0], 200)


if __name__ == "__main__":
    unittest.main()
