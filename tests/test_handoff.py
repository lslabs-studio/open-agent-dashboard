import unittest
from datetime import UTC
from unittest.mock import patch

from board import connectors
from board.core import Problem
from tests import assert_report_get
from tests.test_core import blueprint
from tests.test_server import ServerTest as _Server


class HandoffTest(unittest.TestCase):
    setUp = _Server.setUp
    req = _Server.req

    def test_agent_file(self):
        plan = blueprint()
        spec = plan["sources"][0]
        spec.update(provider="github_report", target="team/reports/relay/social.json", daily_at="08:10")
        res = self.r.create(plan)
        self.assertEqual(self.r.tick(), 0)
        link = res["connections"][0]["url"]
        self.assertIn("team/reports/relay/social.json", self.req(link)[0])
        token = "read_only_synthetic"
        panel, _ = self.req(link, "approve=yes&token=" + token)
        self.assertNotIn(token, panel)
        with patch.object(
            connectors,
            "fetch",
            return_value=[{"day": "2026-01-02", "values": {"likes": 0, "views": None}}],
        ) as fake:
            self.r.tick()
            self.assertEqual(fake.call_args.args[2], {"token": token})
        data = self.r.read(res["id"])
        self.assertEqual(data["metrics"][0]["points"][0]["value"], 0)
        self.assertEqual(data["sources"][0]["status"], "stale")
        self.assertNotIn(token, str(data))
        self.assertNotIn("team/reports", str(self.r.recipe(res["id"])))
        for target in ["x/y/relay/../secrets.json", "https://x/y/a", "team/reports/raw/report.json"]:
            spec["target"] = target
            with self.assertRaises(Problem):
                self.r.create(plan)

    def test_no_ui_two_scheduled_deliveries(self):
        import io
        import json
        import threading
        import time
        from datetime import datetime, timedelta

        from board.httpd import work

        now = [datetime(2026, 12, 23, 0, 0, tzinfo=UTC)]
        self.r.clock = lambda: now[0]
        plan = blueprint()
        plan["sources"][0].update(
            provider="github_report", target="team/reports/relay/social.json", daily_at="08:10"
        )
        info = self.r.create(plan)
        sid = info["connections"][0]["source_id"]
        self.r.bind_report(sid, "fake")
        rows = []

        def answer(request, timeout):
            assert_report_get(self, request, timeout, "fake")
            self.assertEqual(request.full_url, "https://api.github.com/repos/team/reports/contents/relay/social.json")
            return io.BytesIO(json.dumps({"rows": list(rows)}).encode())

        stop = threading.Event()
        with patch.object(connectors._HTTP, "open", side_effect=answer) as remote:
            worker = threading.Thread(target=work, args=(self.r, stop), daemon=True)
            try:
                for i in range(2):
                    rows.append(
                        {"day": now[0].date().isoformat(), "values": {"likes": i * 3, "views": None}}
                    )
                    if not i:
                        worker.start()
                    else:
                        self.r.wake.set()
                    for _ in range(100):
                        record = self.r.read(info["id"])
                        if len(record["metrics"][0]["points"]) == i + 1:
                            break
                        time.sleep(0.02)
                    self.assertEqual(record["metrics"][0]["points"][-1]["value"], i * 3)
                    now[0] += timedelta(days=1)
                self.assertEqual(remote.call_count, 2)
            finally:
                stop.set()
                self.r.wake.set()
                worker.join(1)


del _Server
