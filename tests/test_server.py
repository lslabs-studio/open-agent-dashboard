import json
import re
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from board import connectors
from board.core import Relay
from board.httpd import create_server, work
from tests.test_core import blueprint


class ServerTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.r = Relay(Path(d.name))
        self.s = create_server(self.r, 0)
        self.port = self.s.server_port
        self.r.origin = f"http://127.0.0.1:{self.port}"
        threading.Thread(
            target=self.s.serve_forever, kwargs={"poll_interval": 0.03}, daemon=True
        ).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def req(self, path, data=None, admin=False, headers=None, expect=200):
        h = (headers or {}).copy()
        if admin:
            h["Authorization"] = "Bearer " + self.r.admin
        if data is not None:
            form = isinstance(data, str)
            h["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
            if not form:
                data = json.dumps(data)
        c = HTTPConnection("127.0.0.1", self.port, timeout=4)
        c.request(
            "GET" if data is None else "POST",
            urlsplit(path).path + ("?" if "?" in path else "") + urlsplit(path).query,
            data,
            h,
        )
        res = c.getresponse()
        raw = res.read().decode()
        c.close()
        self.assertEqual(res.status, expect, raw[:450])
        return (
            json.loads(raw) if "application/json" in res.getheader("Content-Type", "") else raw
        ), dict(res.getheaders())

    def test_readonly_viewer(self):
        self.req("/api/boards", expect=401)
        self.req("/api/boards", admin=True, headers={"Host": "external.test"}, expect=403)
        self.req("/api/demo", {}, True, headers={"Origin": "https://external.test"}, expect=403)
        d, _ = self.req("/api/demo", {}, True)
        _, h = self.req(d["url"], expect=303)
        cookie = {"Cookie": h["Set-Cookie"].split(";")[0]}
        self.req(d["url"], expect=403)
        self.req("/api/boards", headers=cookie)
        self.req("/api/demo", {}, headers=cookie, expect=401)
        self.assertNotIn(self.r.admin, self.req("/api/boards/" + d["id"], headers=cookie)[0].values())

    def viewer_cookie(self, ticket_url):
        _, headers = self.req(ticket_url, expect=303)
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        return headers["Set-Cookie"].split(";")[0]

    def visible_boards(self, headers):
        data, _ = self.req("/api/boards", headers=headers)
        return {item["id"] for item in data["boards"]}

    def test_link_only_grants_its_board(self):
        first = self.r.create(blueprint())
        other = self.r.create(blueprint("gsc"))
        cookie = self.viewer_cookie(first["url"])
        viewer = {"Cookie": cookie}
        self.assertEqual(self.visible_boards(viewer), {first["id"]})
        self.req("/b/" + first["id"], headers=viewer)
        item, _ = self.req("/api/boards/" + first["id"], headers=viewer)
        self.assertNotIn("url", item)
        self.assertNotIn(self.r.viewer, cookie)
        for path in ("/api/boards/" + other["id"], "/b/" + other["id"],
                     "/api/boards/" + first["id"] + "/recipe", "/api/catalog"):
            self.req(path, headers=viewer, expect=403)
        self.req("/api/boards/" + first["id"] + "/refresh", {}, headers=viewer, expect=401)
        self.req("/api/boards", headers={"Cookie": cookie.replace(first["id"], other["id"])}, expect=401)
        self.req("/api/boards", headers={"Cookie": cookie + "bad"}, expect=401)

    def test_distinct_viewer_tabs_and_original_open_all(self):
        first = self.r.create(blueprint())
        second = self.r.create(blueprint("github"))
        third = self.r.create(blueprint("gsc"))
        a, b = (self.viewer_cookie(board["url"]) for board in (first, second))
        self.assertNotEqual(a.split("=")[0], b.split("=")[0])
        scoped = {"Cookie": a + "; " + b}
        self.assertEqual(self.visible_boards(scoped), {first["id"], second["id"]})
        for board in (first, second):
            self.req("/api/boards/" + board["id"], headers=scoped)
        self.req("/api/boards/" + third["id"], headers=scoped, expect=403)
        owner_link, _ = self.req("/api/open", {}, admin=True)
        owner = self.viewer_cookie(owner_link["url"])
        self.assertEqual(owner, "oad_view=" + self.r.viewer)
        for cookies in (owner, owner + "; " + b, a + "; " + owner):
            headers = {"Cookie": cookies}
            self.assertEqual(self.visible_boards(headers), {item["id"] for item in (first, second, third)})
            self.req("/api/boards/" + third["id"] + "/recipe", headers=headers)
            self.req("/", headers=headers)
            self.req("/api/welcome", {}, headers=headers, expect=401)

    def test_inbox(self):
        d, _ = self.req("/api/boards", blueprint(), True)
        link = d["connections"][0]["url"]
        panel, _ = self.req(link)
        self.assertIn("社群", panel)
        body, _ = self.req(link, "approve=yes")
        key = re.search("RLY_[a-zA-Z0-9_-]+", body)[0]
        self.req(link, "approve=yes", expect=403)
        auth = {"Authorization": "Bearer " + key}
        self.req("/api/boards", headers=auth, expect=401)
        sid = d["connections"][0]["source_id"]
        self.req(
            "/api/sources/" + sid + "/reports",
            {"day": "2025-12-01", "values": {"views": 0, "likes": 1}},
            headers=auth,
        )
        self.assertNotIn(key, json.dumps(self.req("/api/boards/" + d["id"], admin=True)[0]))

    def test_google_state_and_target(self):
        d, _ = self.req("/api/boards", blueprint("gsc"), True)
        link = d["connections"][0]["url"]
        with patch.dict("os.environ", {"GOOGLE_CLIENT_ID": "demo", "GOOGLE_CLIENT_SECRET": "demo"}):
            _, h = self.req(link, "approve=yes", expect=303)
        state = parse_qs(urlsplit(h["Location"]).query)["state"][0]
        callback = "/oauth/callback?code=test&state=" + state
        cookie = {"Cookie": h["Set-Cookie"].split(";")[0]}
        self.req(callback, expect=403)
        with (
            patch.object(connectors, "exchange", return_value={"refresh_token": "private"}),
            patch.object(
                connectors, "list_targets", return_value=[{"id": "sc-domain:lslabs.tw", "label": "LS"}]
            ),
        ):
            panel, _ = self.req(callback, headers=cookie)
            self.assertNotIn("private", panel)
            path = re.search('action="(/choose/[^"]+)"', panel)[1]
            self.req(path, "target=sc-domain%3Alslabs.tw", headers=cookie)
            self.req(callback, headers=cookie, expect=403)
        self.assertEqual(self.r.read(d["id"])["sources"][0]["status"], "pending")

    def test_worker_without_frontend(self):
        done = threading.Event()
        fake = [{"day": "2026-09-23", "values": {"stars": 747}}]
        with patch.object(connectors, "fetch", return_value=fake):
            w = threading.Thread(target=work, args=(self.r, done), daemon=True)
            w.start()
            try:
                d, _ = self.req("/api/boards", blueprint("github"), True)
                for _ in range(100):
                    if self.r.read(d["id"])["sources"][0]["status"] == "ok":
                        break
                    time.sleep(0.02)
                self.assertEqual(self.r.read(d["id"])["metrics"][0]["points"][0]["value"], 747)
            finally:
                done.set()
                self.r.wake.set()
                w.join(1)
