import http.client
import re
import threading
import unittest
from urllib.parse import urlencode
from handoff import Server, database, suggestion

class Workspace(unittest.TestCase):
    def setUp(self):
        ready = threading.Event()
        def run():
            with database(":memory:") as db, Server(db, 0) as server:
                self.server = server
                ready.set()
                server.serve_forever()
        self.thread = threading.Thread(target=run)
        self.thread.start()
        assert ready.wait(5)
        status, body = self.req()
        self.assertEqual(status, 200)
        self.token = re.search(r'name="token" value="([^"]+)"', body)[1]

    def tearDown(self):
        self.server.shutdown()
        self.thread.join(5)

    def req(self, path="/", fields=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        if fields is None:
            conn.request("GET", path)
        else:
            conn.request("POST", path, urlencode(fields), {"Content-Type": "application/x-www-form-urlencoded"})
        res = conn.getresponse()
        result = res.status, res.read().decode()
        conn.close()
        return result

    def submit(self, request="Printer offline"):
        self.assertEqual(self.req("/cases", {"request": request, "token": self.token})[0], 303)
        return re.search(r'name="case_id" value="([^"]+)"', self.req()[1])[1]

    def decide(self, key, verb, lane=""):
        return self.req("/decision", {"case_id": key, "token": self.token, "verb": verb, "lane": lane})

    def test_approval_dispatch_idempotency_and_close(self):
        key = self.submit()
        self.assertIn("Assigned · 0", self.req()[1])
        self.assertEqual(self.decide(key, "complete")[0], 409)
        self.assertEqual(self.decide(key, "approve", "billing")[0], 303)
        self.assertEqual(self.decide(key, "approve", "service")[0], 409)
        label = "Review the billing record"
        self.assertEqual(self.req()[1].count(label), 1)
        self.assertEqual(self.decide(key, "complete")[0], 303)
        self.assertIn("Done · 1", self.req()[1])

    def test_reject_creates_no_task_and_escapes_text(self):
        key = self.submit('<script>text</script>')
        self.assertIn("&lt;script&gt;", self.req()[1])
        self.assertEqual(self.decide(key, "reject")[0], 303)
        self.assertIn("Rejected without dispatch.", self.req()[1])
        self.assertIn("Assigned · 0", self.req()[1])
        self.assertEqual(self.decide(key, "approve", "billing")[0], 409)

    def test_validation(self):
        self.assertEqual(self.req("/cases", {"request": "Printer offline", "token": "bad"})[0], 403)
        self.assertEqual(self.req("/cases", {"request": "  ", "token": self.token})[0], 400)
        key = self.submit()
        self.assertEqual(self.decide(key, "approve", "unknown")[0], 400)
        self.assertIn("Awaiting review · 1", self.req()[1])
        self.assertEqual(suggestion("billing invoice printer error"), "billing")
