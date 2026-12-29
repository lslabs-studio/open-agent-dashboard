"""Exercise the actual loopback routes. OAuth and credential discovery stay offline."""

import os
import re
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit

from board import automation
from tests.test_local_agent import fixture_agent
from tests.test_server import ServerTest as _Server
from tests.test_workflow import days

GOAL = "每天八點看 IG 的瀏覽量"


class ConsentTest(unittest.TestCase):
    setUp = _Server.setUp
    req = _Server.req

    def admin(self, path, data=None):
        return self.req("/api/" + path, data or {}, admin=True)[0]

    def submit(self, url, values, expect=303, headers=None):
        return self.req(url, urlencode(values), expect=expect, headers=headers)

    def plan(self, goal=GOAL):
        data = self.admin("automate", {"goal": goal})
        return (
            data["id"],
            data["automation"]["roles"][0]["source_id"],
            data["setup_url"],
        )

    def test_public_board_auto_opens_and_can_extend_from_owner_link(self):
        link = self.admin("welcome")["url"]
        _, headers = self.submit(
            link, {"goal": "每天九點看 GitHub octocat/Hello-World 的 Stars"}
        )
        self.assertIn("/enter/", headers["Location"])
        bid = self.r.boards()["boards"][0]["id"]
        owner = self.admin("boards/" + bid + "/setup")["url"]
        self.assertIn('name="add_goal"', self.req(owner)[0])
        _, header = self.submit(
            owner, {"action": "extend", "add_goal": "再幫我看 IG 的瀏覽量"}
        )
        self.assertIn("/setup/", header["Location"])
        self.assertEqual(len(self.r.read(bid)["sources"]), 2)

    def test_welcome_is_private_and_one_post_only(self):
        for path in (
            "welcome",
            "propose",
            "sample",
            "automate",
            "boards/abc/setup",
            "boards/abc/pause",
            "boards/abc/resume",
            "boards/abc/revise",
        ):
            self.req("/api/" + path, {}, expect=401)
        url = self.admin("welcome")["url"]
        self.assertIn('name="goal"', self.req(url)[0])
        form = {"goal": GOAL.replace("看", "看\r\n")}
        self.submit(url, form, 403, {"Origin": "https://example.invalid"})
        self.submit(url, form, 403, {"Sec-Fetch-Site": "cross-site"})
        self.assertFalse(self.r.boards()["boards"])
        _, headers = self.submit(url, form)
        self.assertIn("/setup/", headers["Location"])
        self.assertIn("instagram", self.req(headers["Location"])[0].lower())
        self.submit(url, form, 403)
        self.req(url, expect=403)
        self.assertEqual(len(self.r.boards()["boards"]), 1)

    def test_invalid_goal_gets_a_fresh_retry_link(self):
        url = self.admin("welcome")["url"]
        panel, _ = self.submit(url, {"goal": "???"}, 400)
        self.assertIn(">???</textarea>", panel)
        self.assertIn('role="alert"', panel)
        retry = url.split("/welcome/")[0] + re.search(r'action="(/welcome/[^"]+)"', panel)[1]
        self.assertNotEqual(url, retry)
        self.req(url, expect=403)
        self.req(retry)

    def test_schedule_rename_and_delete(self):
        first = self.admin("welcome")["url"]
        owner = self.cookies(self.req(first)[1])
        _, headers = self.submit(first, {"goal": GOAL}, 303, owner)
        setup = headers["Location"]
        bid = self.r.boards()["boards"][0]["id"]

        def send(headers=owner, expect=303, **form):
            link = self.r.origin + "/setup/" + automation.setup_url(self.r, bid).split("/setup/")[1]
            return self.submit(link, form, expect, headers)

        self.assertIn("/setup/", setup)
        send(action="schedule", daily_at="09:30", weekday="2")
        plan = self.r.read(bid)["automation"]
        self.assertEqual((plan["daily_at"], plan["weekday"]), ("09:30", 2))
        send(action="schedule", daily_at="07:00", weekday="daily")
        self.assertIsNone(self.r.read(bid)["automation"]["weekday"])
        send(action="schedule", daily_at="07:00", weekday="9", expect=400)
        send(action="rename", title="我的週報")
        self.assertEqual(self.r.read(bid)["title"], "我的週報")
        # A setup link alone cannot delete, and deletion needs an explicit tick.
        send(headers=None, action="delete", confirm="yes", expect=403)
        send(action="delete", expect=400)
        self.assertEqual(len(self.r.boards()["boards"]), 1)
        send(action="delete", confirm="yes")
        self.assertEqual(self.r.boards()["boards"], [])
        with self.r.db() as db:
            for table in ("sources", "roles", "plans", "daily"):
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)

    def cookies(self, headers):
        return {"Cookie": headers["Set-Cookie"].split(";")[0]}

    def test_owner_returns_home_repeatedly_with_fresh_one_time_links(self):
        first = self.admin("welcome")["url"]
        owner = self.cookies(self.req(first)[1])
        self.assertNotIn(self.r.admin, owner["Cookie"])
        self.submit(first, {"action": "sample"}, headers=owner)
        seen = {first}
        for _ in range(3):
            _, headers = self.req("/home", headers=owner, expect=303)
            link = headers["Location"]
            self.assertNotIn(link, seen)
            seen.add(link)
            self.assertIn('name="goal"', self.req(link, headers=owner)[0])
            self.submit(link, {"action": "sample"}, headers=owner)
            # Back to a spent link gets a new one. Posting to it again is still refused.
            self.assertIn("/welcome/", self.req(link, headers=owner, expect=303)[1]["Location"])
            panel, _ = self.submit(link, {"goal": GOAL}, 403, owner)
            self.assertIn('href="/home"', panel)
        self.assertEqual(len(self.r.boards()["boards"]), 1)

    def test_board_viewer_and_setup_links_cannot_open_home(self):
        bid, _, setup = self.plan()
        single = self.cookies(self.req(self.r.viewer_url(bid), expect=303)[1])
        every = self.cookies(self.req(self.admin("open")["url"], expect=303)[1])
        manager = self.cookies(self.req(setup)[1])
        spent = self.admin("welcome")["url"]
        self.submit(spent, {"action": "sample"})
        value = single["Cookie"].split("=")[1]
        attempts = ({}, single, every, manager, {"Cookie": "oad_home=" + value},
                    {"Cookie": "oad_home=" + self.r.viewer}, {"Cookie": "oad_home="})
        for headers in attempts:
            panel, received = self.req("/home", headers=headers, expect=401)
            self.assertIn("OpenAgentDashboard.cmd", panel)
            self.assertNotIn("/welcome/", panel)
            self.assertNotIn("<form", panel)
            self.assertNotIn("Set-Cookie", received)
            self.req(spent, headers=headers, expect=403)

    def test_home_cookie_grants_nothing_else(self):
        bid, _, _ = self.plan()
        owner = self.cookies(self.req(self.admin("welcome")["url"])[1])
        self.req("/b/" + bid, headers=owner, expect=401)
        self.req("/api/boards", headers=owner, expect=401)
        self.req("/api/welcome", {}, headers=owner, expect=401)
        self.submit("/home", {"action": "sample"}, 404, owner)

    def test_expired_link_says_how_to_reopen(self):
        for path in ("/welcome/used", "/setup/used", "/enter/used"):
            panel, _ = self.req(path, expect=403)
            for hint in ("雙擊一次 OpenAgentDashboard.cmd", "open_agent_dashboard.py welcome", "Agent"):
                self.assertIn(hint, panel)

    def test_only_the_owner_or_this_setup_visit_can_resume(self):
        bid, sid, setup = self.plan()
        other, _, _ = self.plan("每天看 X 的瀏覽量")
        path = "/manage/" + bid
        single = self.cookies(self.req(self.r.viewer_url(bid), expect=303)[1])
        every = self.cookies(self.req(self.admin("open")["url"], expect=303)[1])
        api = "/api/boards/" + bid
        for headers in ({}, single, every):
            panel, received = self.req(path, headers=headers, expect=401)
            self.assertNotIn("/setup/", panel + str(received))
        for headers in (single, every):
            self.assertNotIn("setup", self.req(api, headers=headers)[0])
        owner = self.cookies(self.req(self.admin("welcome")["url"])[1])
        visit = self.cookies(self.req(setup)[1])
        for headers in (owner, visit):
            both = {"Cookie": single["Cookie"] + "; " + headers["Cookie"]}
            self.assertEqual(self.req(api, headers=both)[0]["setup"], path)
            links = {
                self.req(path + "?step=" + sid, headers=headers, expect=303)[1]["Location"]
                for _ in range(2)
            }
            self.assertEqual(len(links), 2)
            for link in links:
                self.assertTrue(link.endswith("?step=" + sid))
                self.req(link)
        self.req("/manage/" + other, headers=visit, expect=401)
        demo = self.admin("sample")["id"]
        self.req("/manage/" + demo, headers=owner, expect=400)

    def test_steps_advance_and_survive_leaving(self):
        goal = "每天八點看 IG、Threads、X 的瀏覽量，週比下降 20% 就通知我"
        bid, _, setup = self.plan(goal)
        sids = [r["source_id"] for r in self.r.read(bid)["automation"]["roles"]]
        link = setup
        for index, sid in enumerate(sids):
            page, _ = self.req(link)
            self.assertIn(f"第 {index + 2} 步，共 6 步", page)
            report = self.r.home / f"{index}.csv"
            report.write_text("日期,瀏覽\n2026-12-01,3\n", encoding="utf-8")
            form = {"action": "bind", "provider": "csv", "source_id": sid, "path": f'"{report}"'}
            _, headers = self.submit(link, form)
            link = headers["Location"]
            # Leaving now and asking for setup again opens the same unfinished step.
            again = self.admin(f"boards/{bid}/setup")["url"]
            step = link.split("?step=")[1]
            self.assertIn(f'step={step}" aria-current="step"', self.req(again)[0])
        self.assertTrue(link.endswith("?step=notify"))
        _, headers = self.submit(link, {"action": "delivery", "channel": "local"})
        self.assertTrue(headers["Location"].endswith("?step=done"))
        self.assertIn("設定完成", self.req(headers["Location"])[0])

    def test_a_source_that_stops_updating_leads_to_its_repair_step(self):
        now = datetime(2026, 12, 27, 1, tzinfo=UTC)
        self.r.clock = lambda: now
        bid, sid, setup = self.plan("每天八點看 IG 的瀏覽量")
        report = self.r.home / "daily.csv"
        rows = "".join(f"{row['day']},{row['values']['views']}\n" for row in days(now))
        report.write_text("日期,瀏覽\n" + rows, encoding="utf-8")
        form = {"action": "bind", "provider": "csv", "source_id": sid, "path": str(report)}
        self.submit(setup, form)
        self.r.tick()
        self.assertEqual(self.r.read(bid)["automation"]["ready"], 1)
        report.unlink()
        now += timedelta(days=1)
        self.r.tick()
        board = self.r.read(bid)
        self.assertEqual(board["sources"][0]["status"], "error")
        self.assertTrue(board["metrics"][0]["points"])
        done, _ = self.req(self.admin(f"boards/{bid}/setup")["url"])
        self.assertIn("有 1 個來源沒有更新成功", done)
        self.assertNotIn("設定完成", done)
        repair = re.search(r'href="([^"]+)"[^>]*>檢查連線', done)[1].replace("&amp;", "&")
        self.assertIn("Instagram 沒有更新成功", self.req(repair)[0])

    def test_back_to_a_spent_setup_link_reopens_only_this_board(self):
        bid, sid, setup = self.plan()
        other, foreign, _ = self.plan("每天看 X 的瀏覽量")
        visit = self.cookies(self.req(setup)[1])
        self.submit(setup, {"action": "pause"}, headers=visit)
        _, headers = self.req(setup + "?step=" + sid, headers=visit, expect=303)
        self.assertIn(self.r.read(bid)["title"], self.req(headers["Location"])[0])
        self.req(setup + "?step=" + foreign, headers=visit, expect=403)
        self.req(setup, expect=403)
        panel, _ = self.submit(setup, {"action": "resume"}, 403, visit)
        self.assertIn("/setup/", panel)
        self.assertTrue(self.r.read(bid)["automation"]["paused"])
        self.assertFalse(self.r.read(other)["automation"]["paused"])

    def test_google_client_is_validated_saved_and_never_replaced(self):
        _, _, setup = self.plan("每天查看 Google 搜尋點擊")
        good = {
            "action": "google_client",
            "client_id": "123-abc.apps.googleusercontent.com",
            "client_secret": "GOCSPX-test_secret",
        }
        (self.r.home / "settings.env").write_text("GITHUB_TOKEN=keep\n", encoding="utf-8")
        with patch.dict("os.environ", {"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}):
            link = setup
            for bad in ({"client_id": "abc"}, {"client_secret": "a\nGITHUB_TOKEN=x"}):
                panel, _ = self.submit(link, good | bad, 400)
                self.assertNotIn(good["client_secret"], panel)
                link = re.search(r'href="([^"]*/setup/[^"]+)"', panel)[1]
            _, headers = self.submit(link, good)
            saved = (self.r.home / "settings.env").read_text(encoding="utf-8")
            self.assertEqual(saved, "GITHUB_TOKEN=keep\n")
            self.assertEqual(os.environ["GOOGLE_CLIENT_SECRET"], good["client_secret"])
            self.assertNotIn(good["client_secret"], self.req(headers["Location"])[0])
            self.submit(headers["Location"], good, 409)

    def test_propose_controls_and_sample(self):
        proposal = self.admin("propose", {"goal": GOAL})
        self.assertEqual(proposal["needs"][0]["kind"], "instagram")
        self.assertFalse(self.r.boards()["boards"])
        bid, _, setup = self.plan()
        _, headers = self.submit(setup, {"action": "pause"})
        self.assertTrue(self.r.read(bid)["automation"]["paused"])
        self.submit(setup, {"action": "resume"}, 403)
        self.submit(headers["Location"], {"action": "resume"})
        self.assertFalse(self.r.read(bid)["automation"]["paused"])
        self.admin(f"boards/{bid}/pause")
        self.admin(f"boards/{bid}/resume")
        self.assertIn("url", self.admin(f"boards/{bid}/setup"))
        self.assertIn("url", self.admin("sample"))
        self.submit(self.admin("welcome")["url"], {"action": "sample"})

    def test_unbind_and_bind_require_the_correct_board(self):
        _, _, setup = self.plan()
        other, sid, _ = self.plan("每天看 X 的瀏覽量")
        key = self.r.bind_inbox(sid)
        form = {"source_id": sid, "action": "unbind"}
        self.submit(setup, form, 403)
        self.assertTrue(self.r.agent_ok(sid, key))
        self.submit(self.admin(f"boards/{other}/setup")["url"], form)
        self.assertFalse(self.r.agent_ok(sid, key))

    def test_only_explicit_provider_credentials_reach_the_binder(self):
        bid, sid, setup = self.plan()
        form = {
            "action": "bind",
            "source_id": sid,
            "provider": "local",
            "url": "http://127.0.0.1:8123",
            "token": "test-key",
            "multi": "yes",
        }
        with patch("board.automation.bind") as bind:
            _, headers = self.submit(setup, form)
            bind.assert_called_once_with(
                self.r,
                sid,
                {"url": form["url"], "token": "test-key", "provider": "local"},
                multi=True,
            )
            self.assertNotIn(form["token"], str(headers))
            again = headers["Location"]
            panel, _ = self.submit(again, dict(form, target="other-account"), 400)
            self.assertNotIn("test-key", panel)
            self.assertIn("/setup/", panel)
            self.assertEqual(bind.call_count, 1)
            self.submit(
                self.admin(f"boards/{bid}/setup")["url"],
                {"action": "bind", "source_id": sid, "provider": "perplexity"},
                400,
            )
            self.assertEqual(bind.call_count, 1)

    def test_delivery_and_setup_ticket_expiry(self):
        bid, _, setup = self.plan(GOAL + "，週比下降 20% 就通知我")
        with patch("board.core.time.monotonic", return_value=10**12):
            self.submit(setup, {"action": "delivery", "channel": "local"}, 403)
        url = self.admin(f"boards/{bid}/setup")["url"]
        self.submit(url, {"action": "delivery", "channel": "local"})
        self.assertEqual(self.r.read(bid)["automation"]["channel"], "local")

    def test_board_pair_and_reuse_cannot_select_other_boards(self):
        self.r.clock = lambda: datetime(2026, 12, 27, 1, tzinfo=UTC)
        bid, _, setup = self.plan()
        with fixture_agent("instagram", days(self.r.clock())) as agent:
            pair = {k: agent.creds[k] for k in ("url", "token")}
            _, headers = self.submit(setup, dict(pair, action="pair"))
            self.assertNotIn(pair["token"], str(headers))
            self.r.tick()
            self.assertEqual(self.r.read(bid)["automation"]["ready"], 1)
            other, _, again = self.plan("每週一 10:00 看 IG 的瀏覽量")
            page = self.req(again)[0]
            self.assertNotIn(pair["token"], page)
            self.assertTrue('value="reuse"' in page)
            _, headers = self.submit(again, {"action": "reuse"})
            self.r.tick()
            self.assertEqual(len(agent.jobs), 1)
            self.assertEqual(self.r.read(other)["automation"]["ready"], 1)
            self.submit(headers["Location"], {"action": "reuse", "board": bid}, 400)

    def test_metered_agents_and_notification_scopes(self):
        bid, sid, setup = self.plan()
        form = {
            "action": "bind",
            "source_id": sid,
            "provider": "hermes",
            "url": "http://127.0.0.1:8123",
            "token": "private",
        }
        with patch("board.automation.bind") as bind:
            self.submit(setup, form, 400)
            bind.assert_not_called()
            again = self.admin(f"boards/{bid}/setup")["url"]
            _, headers = self.submit(again, dict(form, allow_cost="yes"))
            self.assertIs(bind.call_args.args[2]["allow_cost"], True)
            self.assertFalse(bind.call_args.kwargs["multi"])
        telegram = {
            "action": "delivery",
            "channel": "telegram",
            "token": "secret",
            "chat_id": "123",
        }
        with patch("board.delivery.bind") as deliver:
            self.submit(headers["Location"], telegram, 400)
            deliver.assert_not_called()
            self.admin(f"boards/{bid}/revise", {"notify": True})
            self.submit(self.admin(f"boards/{bid}/setup")["url"], telegram)
            deliver.assert_called_once_with(
                self.r, bid, "telegram", {"token": "secret", "chat_id": "123"}
            )

    def test_native_link_from_setup_keeps_owner_navigation(self):
        _, sid, setup = self.plan()
        html, headers = self.req(setup + "?step=" + sid + "&via=inbox")
        native = re.search(r'href="([^"]*/connect/[^"]+)"', html)[1]
        cookie = {"Cookie": headers["Set-Cookie"].split(";")[0]}
        panel, _ = self.submit(native, {"approve": "yes"}, 200, cookie)
        self.assertIn("/setup/", panel)
        standalone = self.r.connect(sid)["url"]
        public, _ = self.submit(standalone, {"approve": "yes"}, 200)
        self.assertNotIn("/setup/", public)

    def test_interrupted_oauth_cannot_restore_revoked_access(self):
        _, sid, setup = self.plan()
        form = {
            "action": "bind",
            "source_id": sid,
            "provider": "perplexity",
            "allow_cost": "yes",
        }
        with patch(
            "board.remote.start_auth", return_value=("https://www.perplexity.ai/", {})
        ) as start:
            _, headers = self.submit(setup, form)
        _, url, state = start.call_args.args
        cookie = {"Cookie": headers["Set-Cookie"].split(";")[0]}
        self.r.unbind(sid)
        with patch("board.remote.finish_auth") as finish:
            self.req(
                url + "?" + urlencode({"state": state, "code": "old"}),
                headers=cookie,
                expect=409,
            )
            finish.assert_not_called()

    def test_google_returns_to_setup_after_owner_selects_a_valid_property(self):
        _, sid, setup = self.plan("每天查看 Google 搜尋點擊")
        with (
            patch("board.connectors.google_ready", return_value=True),
            patch.dict(
                "os.environ",
                {"GOOGLE_CLIENT_ID": "offline", "GOOGLE_CLIENT_SECRET": "test"},
            ),
        ):
            html, headers = self.req(setup + "?step=" + sid + "&via=google")
            original = headers["Set-Cookie"].split(";")[0]
            native = re.search(r'href="([^"]*/connect/[^"]+)"', html)[1]
            _, auth = self.submit(
                native, {"approve": "yes"}, headers={"Cookie": original}
            )
        state = parse_qs(urlsplit(auth["Location"]).query)["state"][0]
        callback = "/oauth/callback?" + urlencode({"state": state, "code": "approved"})
        cookie = {"Cookie": original + "; " + auth["Set-Cookie"].split(";")[0]}
        target = {"id": "sc-domain:example.org", "label": "Example"}
        with (
            patch(
                "board.connectors.exchange", return_value={"refresh_token": "synthetic"}
            ),
            patch("board.connectors.list_targets", return_value=[target]),
        ):
            html, _ = self.req(callback, headers=cookie)
        choose = re.search(r'action="(/choose/[^"]+)"', html)[1]
        self.submit(choose, {"target": "sc-domain:another.org"}, 403, cookie)
        _, redirect = self.submit(choose, {"target": target["id"]}, headers=cookie)
        self.assertIn("/setup/", redirect["Location"])
        self.assertEqual(self.r.source(sid)["target"], target["id"])
        self.submit(choose, {"target": target["id"]}, 403, cookie)

    def test_duplicate_consent_fields_fail_closed(self):
        _, _, setup = self.plan()
        self.req(setup, "action=pause&action=resume", expect=400)
        self.submit(setup, {"action": "pause"}, 403)

    def test_remote_consent_uses_browser_state_and_one_callback(self):
        _, sid, setup = self.plan()
        form = {
            "action": "bind",
            "source_id": sid,
            "provider": "perplexity",
            "allow_cost": "yes",
        }
        session = {"code_verifier": "private"}
        oauth = ("https://www.perplexity.ai/authorize", session)
        with patch("board.remote.start_auth", return_value=oauth) as start:
            _, headers = self.submit(setup, form)
        provider, url, state = start.call_args.args
        self.assertEqual(provider, "perplexity")
        self.assertEqual(headers["Location"], oauth[0])
        self.assertNotIn("private", str(headers))
        cookie = {"Cookie": headers["Set-Cookie"].split(";")[0]}
        callback = url + "?" + urlencode({"state": state, "code": "approved"})
        creds = {"provider": provider, "access_token": "private"}
        with (
            patch("board.remote.finish_auth", return_value=creds) as finish,
            patch("board.automation.bind") as bind,
        ):
            self.req(callback, expect=403)
            finish.assert_not_called()
            _, redirect = self.req(callback, headers=cookie, expect=303)
            self.assertIn("/setup/", redirect["Location"])
            self.req(callback, headers=cookie, expect=403)
            finish.assert_called_once_with(session, "approved")
            bind.assert_called_once_with(self.r, sid, dict(creds, allow_cost=True))


del _Server
