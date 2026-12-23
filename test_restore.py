"""End-to-end tests using the same disposable PostgreSQL fixture as the episode."""

import base64
import json
import re
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import trial3
from lab import Lab
from scope import prepare, steps
from server import open_site
from two_sessions import experiment


class RestoreTests(unittest.TestCase):
    def setUp(self):
        if not __debug__:
            self.fail("Use Python without -O so that lab assertions stay enabled.")

    def test_local_brand_asset(self):
        html = Path(__file__).with_name("index.html").read_text(encoding="utf-8")
        encoded = re.search("data:image/png;base64,([A-Za-z0-9+/=]+)", html)
        self.assertIsNotNone(encoded)
        raw = base64.b64decode(encoded[1], validate=True)
        self.assertTrue(raw.startswith(b"\x89PNG"))
        self.assertEqual(raw[-8:-4], b"IEND")

    def test_selective_recovery_and_failed_imports(self):
        with Lab() as db:
            db.incident()
            note = "Refund #814 confirmed. Customer's order ✓"
            db.finish_task(note)
            db.recover()
            self.assertEqual(db.before, db.past)
            self.assertNotEqual(db.before[1], db.after[0])
            self.assertIn(note, str(db.after))
            self.assertNotIn(note, str(db.past))
            query = "SELECT count(*) FROM notes WHERE firm=1 AND task=101 AND id=2;"
            self.assertEqual(db.sql(query, past=True), "1")

            stage, checks = prepare(db)
            bad = stage + "\n".join(steps)
            rows = db.sql(bad + "\nROLLBACK;").splitlines()
            self.assertEqual(rows[-2:], ["3", "11|2"])
            with self.assertRaisesRegex(RuntimeError, "wrong tenant"):
                db.sql(bad + "\n" + checks)
            self.assertEqual(db.after, db.snapshot())

            # A missing row is a different failure from a cross-tenant row.
            with self.assertRaisesRegex(RuntimeError, "incomplete fixture"):
                db.sql(stage + "DELETE FROM n WHERE id=2;\n" + checks)
            self.assertEqual(db.after, db.snapshot())

            with redirect_stdout(StringIO()):
                experiment(db)
            result = db.events[-1]["data"]
            self.assertEqual((result["writer"], result["reader"]), ("3", "0"))
            self.assertEqual(result["after_rollback"], "0")
            self.assertEqual(db.after, db.snapshot())

            db.merge()
            self.assertEqual([db.before[0], db.after[0]], db.snapshot())
            self.assertEqual(db.sql(query), "1")
            self.assertEqual(db.past, db.snapshot(past=True))
            self.assertIn("repeated restore refused", db.events[-1]["step"])

    def test_wrong_existing_task_and_clean_control(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as work:
            evidence = Path(work) / "evidence.json"
            with redirect_stdout(StringIO()):
                trial3.run(evidence)
            data = json.loads(evidence.read_text(encoding="utf-8"))
            events = data["events"]
            wrong = events[-3]["data"]
            fixed = events[-1]["data"]
            self.assertIn("ROLLBACK", events[-2]["data"])
            self.assertEqual(wrong[1], fixed[1])
            self.assertNotEqual(wrong[0], fixed[0])

            def assigned_task(snapshot):
                tasks = snapshot[0]["projects"][0]["tasks"]
                return [n["task"] for t in tasks for n in t["notes"] if n["id"] == 2]

            self.assertEqual(assigned_task(wrong), [102])
            self.assertEqual(assigned_task(fixed), [101])

    def test_browser_flow_and_stage_guard(self):
        # Ignore machine-wide proxies for requests to the local demonstration.
        client = build_opener(ProxyHandler({}))
        with Lab() as db, open_site(db) as site:
            site.checking = True
            thread = threading.Thread(target=site.serve_forever, daemon=True)
            thread.start()
            origin = "http://" + site.addr

            def request(path, payload=None):
                body = None if payload is None else json.dumps(payload).encode()
                headers = {"Content-Type": "application/json", "Origin": origin}
                req = Request(origin + path, data=body, headers=headers)
                with client.open(req, timeout=60) as response:
                    return json.loads(response.read())

            try:
                self.assertEqual(request("/state")["stage"], "ready")
                self.assertEqual(request("/incident", {})["stage"], "incident")
                with self.assertRaises(HTTPError) as invalid:
                    request("/finish", {"note": " "})
                self.assertEqual(invalid.exception.code, 409)
                request("/finish", {"note": "Refund #814 confirmed."})
                self.assertEqual(request("/recover", {})["past"], db.before)
                with self.assertRaises(HTTPError) as too_early:
                    request("/merge", {})
                self.assertEqual(too_early.exception.code, 409)
                self.assertEqual(db.snapshot(), db.after)
                with site.lock:
                    site.checking = False
                page = request("/merge", {})
                self.assertEqual(page["live"], [db.before[0], db.after[0]])
                self.assertEqual(page["stage"], "merged")
            finally:
                site.shutdown()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
