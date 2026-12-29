"""Offline contracts for the dashboard skill. Only synthetic data and temporary profiles."""

import contextlib
import io
import json
import os
import plistlib
import socket
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.error import HTTPError
from urllib.request import OpenerDirector
from xml.etree import ElementTree

SKILL = Path(__file__).resolve().parents[1] / "skills" / "dashboard"
sys.path.insert(0, str(SKILL / "scripts"))

import oad
from oadlib import Oops, google, net, recipes, schedule, secrets, sheets, store, work


class Offline(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.patch(mock.patch.dict(os.environ, {"OAD_HOME": temporary.name, "OAD_PAGES": temporary.name, "OAD_KEYS": ""}))
        self.patch(mock.patch("socket.getaddrinfo", side_effect=AssertionError("unexpected network access")))
        self.patch(mock.patch.object(schedule, "is_on", return_value=False))
        self.command = self.patch(mock.patch.object(secrets, "_run", side_effect=AssertionError("unexpected external tool")))

    def patch(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def cli(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = oad.main(list(args))
        return code, output.getvalue()


class Transport(Offline):
    def test_real_opener_rechecks_downloads_with_only_the_tls_socket_simulated(self):
        first, final = mock.Mock(), mock.Mock()
        first.makefile.return_value = io.BytesIO(b"HTTP/1.1 302 Moved\r\nLocation: /export\r\n\r\n")
        final.makefile.return_value = io.BytesIO(b"HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\n123")
        with mock.patch.object(net, "public_tls", side_effect=[first, final]) as tls:
            self.assertEqual(net.fetch("https://data.example/start", follow=True), b"123")
        self.assertEqual([call.args[0] for call in tls.call_args_list], ["data.example", "data.example"])
        self.assertIn(b"GET /export ", final.sendall.call_args.args[0])

    @staticmethod
    def moved(to):
        return HTTPError("https://data.example/a", 302, "Moved", {"Location": to}, io.BytesIO())

    def test_each_redirect_stays_on_the_approved_https_host(self):
        for target in ("http://data.example/b", "https://elsewhere.example/b", "//elsewhere.example/b"):
            with self.subTest(target=target), mock.patch.object(OpenerDirector, "open", side_effect=[
                    self.moved("/next"), self.moved(target), AssertionError("unapproved request")]) as sent:
                with self.assertRaisesRegex(Oops, "allowed"):
                    net.fetch("https://data.example/a", follow=True)
                self.assertEqual(sent.call_count, 2)
                self.assertEqual(sent.call_args.args[0].full_url, "https://data.example/next")

    def test_redirect_limit_and_no_redirect_for_a_private_or_post_request(self):
        for kwargs, count in (({"private": True}, 1), ({"body": {"query": "test"}}, 1), ({}, 6)):
            with self.subTest(kwargs=kwargs), mock.patch.object(OpenerDirector, "open", side_effect=[
                    self.moved(f"/next/{step}") for step in range(count)]) as sent:
                with self.assertRaises(Oops):
                    net.fetch("https://data.example/a", hosts=["data.example"], follow=True, **kwargs)
                self.assertEqual(sent.call_count, count)

    def test_public_names_and_ports_are_required_before_io(self):
        for url in ("http://data.example", "https://127.0.0.1/a", "https://localhost/", "https://data.example:bad/",
                    "https://@data.example/", "https://data.example:8443/", "https://data.exa\nmple"):
            with self.subTest(url=url), mock.patch.object(OpenerDirector, "open", side_effect=AssertionError("unexpected I/O")), \
                    self.assertRaises(Oops):
                net.fetch(url)

    def test_a_sheet_export_can_use_its_listed_download_host_only(self):
        with mock.patch.object(OpenerDirector, "open", side_effect=[
                self.moved("https://sheets.googleusercontent.com/token"), io.BytesIO(b"value\n3")]) as sent:
            result = sheets._load("https://docs.google.com/spreadsheets/d/example/edit")
            self.assertEqual(result, b"value\n3")
            self.assertEqual(sent.call_count, 2)
        with mock.patch.object(OpenerDirector, "open", side_effect=[self.moved("https://sheets.googleusercontent.com/token")]), \
                self.assertRaisesRegex(Oops, "allowed"):
            sheets._load("https://data.example/sales.csv")

    def test_public_address_is_checked_before_connect_and_hostname_is_verified(self):
        answer = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        with mock.patch("socket.getaddrinfo", return_value=[answer]) as lookup, mock.patch("socket.socket") as make:
            tls = mock.Mock()
            net.public_tls("data.example", 10, tls)
            lookup.assert_called_once()
            plain = make.return_value.__enter__.return_value
            plain.connect.assert_called_once_with(("8.8.8.8", 443))
            tls.wrap_socket.assert_called_once_with(plain, server_hostname="data.example")
            make.reset_mock()
            for address in ("127.0.0.1", "10.0.0.1", "169.254.1.1", "::1", "fd00::1", "224.0.0.1"):
                lookup.return_value = [answer, (*answer[:4], (address, 443))]
                with self.subTest(address=address), self.assertRaises(Oops):
                    net.public_tls("data.example", 10, tls)
                make.assert_not_called()


class Storage(Offline):
    def unix(self, platform="linux", tools=()):
        self.patch(mock.patch.object(secrets, "os", SimpleNamespace(**vars(os))))
        secrets.os.name = "posix"
        self.patch(mock.patch.object(secrets.sys, "platform", platform))
        self.patch(mock.patch.object(secrets.shutil, "which", side_effect=lambda name: name if name in tools else None))

    def test_no_silent_downgrade_when_keyring_is_absent_or_fails(self):
        self.unix()
        with self.assertRaisesRegex(Oops, "secret-tool"):
            secrets.save("stripe", {"key": "sample"})
        self.command.side_effect = None
        self.command.return_value.returncode = 1
        for tool in ("security", "secret-tool"):
            with mock.patch.object(secrets, "_keyring", return_value=tool), self.assertRaisesRegex(Oops, "not saved"):
                secrets.save("stripe", {"key": "sample"})
        self.assertFalse((self.root / "keys").exists())

    def test_unencrypted_storage_is_explicit_and_old_files_can_be_forgotten(self):
        self.unix()
        with mock.patch.dict(os.environ, {"OAD_KEYS": "file"}):
            self.assertIn("unencrypted", secrets.save("stripe", {"key": "sample"}))
            self.assertEqual(secrets.read("stripe"), {"key": "sample"})
        with self.assertRaisesRegex(Oops, "unencrypted"):
            secrets.read("stripe")
        self.assertTrue(secrets.forget("stripe"))
        self.assertIsNone(secrets.read("stripe"))

    def test_mac_interactive_input_is_independent_of_quoted_profile_path(self):
        self.unix("darwin")
        record = {"key": "sample"}
        self.command.side_effect = None
        self.command.return_value.returncode = 0
        with mock.patch.object(store, "home", return_value=self.root / 'sample "folder"\nwith newline'), \
                mock.patch.object(secrets, "read", return_value=record):
            secrets.save("stripe", record)
        args, line = self.command.call_args.args
        self.assertEqual(args, ["security", "-i"])
        self.assertEqual(len(line.splitlines()), 1)
        self.assertNotIn(b"folder", line)
        self.assertNotIn("sample", str(args))

    def test_xsel_and_clear_failure_are_handled(self):
        self.unix(tools=["xsel"])
        self.command.side_effect = None
        self.command.return_value.returncode = 0
        self.assertTrue(secrets.clear_clipboard())
        self.command.assert_called_once_with(["xsel", "-bc"])
        self.command.return_value.returncode = 1
        self.assertFalse(secrets.clear_clipboard())

    def test_copy_does_not_claim_success_when_clearing_failed(self):
        with mock.patch.dict(os.environ, {"OAD_KEYS": "file"}), mock.patch.object(secrets, "copied", return_value="rk_test_" + "x" * 18), \
                mock.patch.object(secrets, "clear_clipboard", return_value=False), \
                mock.patch.object(secrets, "save", return_value="in storage"), mock.patch.object(net, "fetch", return_value=b"{}"):
            code, output = self.cli("connect", "stripe", "--copied")
        self.assertEqual(code, 0)
        self.assertIn("clear", output.lower())
        self.assertNotIn("was cleared", output)
        self.assertNotIn("rk_test_", output)

    def test_connect_reuses_the_property_list_without_a_second_token_exchange(self):
        credentials = {"type": "authorized_user", "client_id": "sample", "client_secret": "sample", "refresh_token": "sample"}
        sites = b'{"siteEntry":[{"siteUrl":"sc-domain:example.com"}]}'
        with mock.patch.dict(os.environ, {"OAD_KEYS": "file", "EXAMPLE_JSON": json.dumps(credentials)}), \
                mock.patch.object(secrets, "save", return_value="in storage"), mock.patch.object(secrets, "read", return_value=None), \
                mock.patch.object(net, "fetch", side_effect=[b'{"access_token":"example"}', sites]) as fetch:
            code, output = self.cli("connect", "search-console", "--env", "EXAMPLE_JSON")
        self.assertEqual(code, 0, output)
        self.assertEqual(fetch.call_count, 2)
        self.assertIn("site=sc-domain:example.com", output)
        self.assertNotIn("refresh_token", output)

    def test_saved_google_grants_are_checked_before_token_exchange(self):
        source = recipes.get("analytics")
        record = {"key": {"type": "authorized_user"}, "hosts": ["www.googleapis.com", "oauth2.googleapis.com"]}
        with mock.patch.object(secrets, "read", return_value=record), mock.patch.object(google, "token") as exchange, \
                self.assertRaisesRegex(Oops, "analyticsdata.googleapis.com"):
            work.headers(source)
        exchange.assert_not_called()

    def test_an_error_page_or_refusal_returned_as_http_success_cannot_verify_a_key(self):
        with mock.patch.dict(os.environ, {"OAD_KEYS": "file", "EXAMPLE_KEY": "rk_test_" + "x" * 18}), \
                mock.patch.object(secrets, "save") as save:
            for response in (b"<html>Sign in</html>", b'{"success":false}', b'{"error":"refused"}'):
                with self.subTest(response=response), mock.patch.object(net, "fetch", return_value=response):
                    code, output = self.cli("connect", "stripe", "--env", "EXAMPLE_KEY")
                    self.assertEqual(code, 1, output)
                    self.assertNotIn("rk_test", output)
        save.assert_not_called()

    def test_missing_optional_signer_is_explained_without_contacting_google(self):
        with mock.patch.dict(sys.modules, {"cryptography.hazmat.primitives": None}), self.assertRaisesRegex(Oops, "cryptography"):
            google.sign("not a key", b"test")

    def test_bad_google_file_does_not_expose_its_contents(self):
        for data in ({"type": "service_account", "client_email": "sample@example.com", "private_key_id": "sample", "private_key": []},
                     {"type": "authorized_user", "client_id": "sample", "client_secret": "abc", "refresh_token": ""}):
            with self.subTest(kind=data["type"]):
                with self.assertRaises(Oops) as error:
                    google.understand(json.dumps(data))
                self.assertNotIn("sample", str(error.exception))

    def test_empty_google_answer_is_an_actionable_error(self):
        sample = {"type": "authorized_user", "client_id": "sample", "client_secret": "abc", "refresh_token": "test"}
        with mock.patch.object(net, "fetch", return_value=b"{}"), self.assertRaisesRegex(Oops, "token"):
            google.token(sample, "test")

    def test_scheduled_refresh_keeps_the_current_python_environment(self):
        python = self.root / "venv" / "python"
        python.parent.mkdir()
        with mock.patch.object(schedule.sys, "executable", str(python)), mock.patch.object(schedule.store, "SKILL", self.root / "app"):
            self.assertEqual(schedule._program()[0], str(python))
            quiet = python.with_name("pythonw.exe")
            quiet.touch()
            self.assertEqual(schedule._program()[0], str(quiet))

    def test_os_job_definitions_use_the_saved_interpreter_without_registering_a_job(self):
        app = self.root / "app"
        script = str(app / "scripts" / "oad.py")
        launch_agent = self.root / "job.plist"
        environment = self.root / "uv environment"
        environment.mkdir()
        python = environment / "python3"
        commands = []

        def scheduler(command, data=None):
            if command[0] == "schtasks":
                commands.append(ElementTree.parse(command[-1]))
            if command == ["crontab", "-"]:
                commands.append(data.decode())
            return SimpleNamespace(returncode=0, stdout=b"")

        with mock.patch.object(schedule, "_run", side_effect=scheduler), mock.patch.object(schedule.store, "SKILL", app), \
                mock.patch.object(schedule, "_mac_file", return_value=launch_agent), mock.patch.object(schedule.sys, "executable", str(python)):
            schedule._linux("08:00", False)
            schedule._mac("08:00", False)
            quiet = environment / "pythonw.exe"
            quiet.touch()
            schedule._windows("08:00", False)

        cron, task = commands
        self.assertIn(str(python), cron)
        self.assertIn(script, cron)
        self.assertIn("refresh --quiet", cron)
        self.assertEqual(plistlib.loads(launch_agent.read_bytes())["ProgramArguments"], [str(python), script, "refresh", "--quiet"])
        self.assertEqual(task.findtext(".//{*}Command"), str(quiet))
        self.assertIn(script, task.findtext(".//{*}Arguments"))
        self.assertFalse((self.root / "task.xml").exists())


class Sources(Offline):
    def test_labels_distinguish_active_users_from_sessions_and_page_views(self):
        analytics = recipes.get("analytics")
        request = analytics["requests"][0]
        for name, label in {"activeUsers": "Daily active users", "sessions": "Sessions", "screenPageViews": "Screen and page views"}.items():
            index = request["body"]["metrics"].index({"name": name})
            key = next(k for k, path in request["values"].items() if path == f"metricValues.{index}.value")
            self.assertEqual(analytics["metrics"][key]["label"], label)
        self.assertEqual(recipes.get("ai-usage")["metrics"]["sessions"]["label"], "Chat sessions")
        self.assertEqual(recipes.get("wikipedia")["metrics"]["views"]["label"], "Page views")

    def test_declarative_adapters_parse_representative_response_shapes(self):
        """These fixtures exercise field names, units, dates and parameters, not provider availability."""
        day = "2026-12-10"
        stamp = int(datetime(2026, 12, 10, 12).timestamp())
        ga_row = {"dimensionValues": [{"value": "20261210"}], "metricValues": [{"value": n} for n in ("1", "2", "3")]}
        cf_row = {"dimensions": {"date": day}, "sum": {"pageViews": 6}, "uniq": {"uniques": 3}}
        weather = {"time": [day], "temperature_2m_max": [25], "temperature_2m_min": [18], "precipitation_sum": [0.1]}
        sale = {"currency": "usd", "status": "succeeded", "created": stamp, "captured": True, "amount_captured": 1234}
        fixtures = {
            "analytics": ([{"rows": [ga_row]}], {"visitors": 1, "visits": 2, "views": 3}),
            "appstore": ([{"results": [{"averageUserRating": 4, "userRatingCount": 6}]}], {"rating": 4, "ratings": 6}),
            "bluesky": ([{"followersCount": 7, "postsCount": 5}], {"followers": 7, "posts": 5}),
            "cloudflare": ([{"result": [{"id": "sample"}]}, {"data": {"viewer": {"zones": [{"httpRequests1dGroups": [cf_row]}]}}}],
                           {"visitors": 3, "views": 6}),
            "crypto": ([{"prices": [[stamp * 1000, 1.23]]}], {"price": 1.23}),
            "docker": ([{"pull_count": 9, "star_count": 5}], {"pulls": 9, "stars": 5}),
            "exchange-rate": ([[{"date": day, "rate": 0.25}]], {"rate": 0.25}),
            "github": ([{"stargazers_count": 8, "forks_count": 6, "open_issues_count": 3}], {"stars": 8, "forks": 6, "issues": 3}),
            "github-traffic": ([{"views": [{"timestamp": day, "count": 3, "uniques": 2}]}, {"clones": [{"timestamp": day, "count": 6}]}],
                               {"views": 3, "visitors": 2, "clones": 6}),
            "gumroad": ([{"sales": [{"created_at": day, "price": 345, "product_name": "A"}]}], {"sales": 1, "revenue": 3.45}),
            "hackernews": ([{"hits": [{"created_at_i": stamp}]}], {"mentions": 1}),
            "huggingface": ([{"downloads": 12, "likes": 4}], {"downloads": 12, "likes": 4}),
            "npm": ([{"downloads": [{"day": day, "downloads": 9}]}], {"downloads": 9}),
            "plausible": ([{"results": [{"dimensions": [day], "metrics": [10, 27]}]}], {"visitors": 10, "views": 27}),
            "pypi": ([{"data": [{"date": day, "downloads": 5}]}], {"downloads": 5}),
            "search-console": ([{"rows": [{"keys": [day], "clicks": 3, "impressions": 40, "position": 1.5}]}],
                               {"clicks": 3, "impressions": 40, "position": 1.5}),
            "steam": ([{"response": {"player_count": 27}}], {"players": 27}),
            "stripe": ([{"data": [sale], "has_more": False}], {"payments": 1, "revenue": 12.34}),
            "weather": ([{"results": [{"latitude": 25, "longitude": 121}]}, {"daily": weather}], {"high": 25, "low": 18, "rain": 0.1}),
            "wikipedia": ([{"items": [{"timestamp": "2026121000", "views": 20}]}], {"views": 20}),
            "youtube-totals": ([{"items": [{"statistics": {"subscriberCount": "12", "viewCount": "123", "videoCount": "3"}}]}],
                               {"subscribers": 12, "views": 123, "videos": 3}),
        }
        catalog = recipes.catalog()
        self.assertEqual(set(fixtures), {k for k, recipe in catalog.items() if not recipe.get("adapter")})
        for name, (answers, expected) in fixtures.items():
            with self.subTest(name=name), mock.patch.object(net, "fetch", side_effect=[json.dumps(a).encode() for a in answers]) as fetch:
                source = catalog[name]
                params = recipes.clean_params(source, {k: v["example"] for k, v in source.get("params", {}).items() if not v.get("optional")})
                result = recipes.read(source, params, {}, date(2026, 12, 1), date.fromisoformat(day))
                self.assertEqual({key: row.get(day) for key, row in result["days"].items()}, expected)
                for call in fetch.call_args_list:
                    net.allowed(call.args[0], source["hosts"])
                    self.assertEqual(call.kwargs["private"], bool(source.get("auth")))
                if name == "cloudflare":
                    body = fetch.call_args.kwargs["body"]
                    self.assertIn("dimensions{date}", body["query"])
                    self.assertEqual(body["variables"]["zone"], "sample")

    def test_website_uses_the_same_public_connection_for_the_certificate(self):
        with mock.patch.object(net, "fetch", return_value=b"<title>Shop</title>"), \
                mock.patch.object(net, "public_tls") as connect:
            connect.return_value.__enter__.return_value.getpeercert.return_value = {"notAfter": "Jan  1 00:00:00 2035 GMT"}
            result = work.fetch(recipes.get("website"), {"url": "shop.example"})
        self.assertEqual(connect.call_args.args[0], "shop.example")
        self.assertIn("cert_days", result["days"])
        self.assertIn("Shop", result["notes"][0])

    def test_a_malformed_local_source_does_not_break_other_sources(self):
        folder = recipes.custom_folder()
        folder.mkdir()
        for name, value in (("broken", "{"), ("bad", '{"id":"bad","name":"test","about":"test","hosts":1,"metrics":1,"requests":"a"}')):
            (folder / (name + ".json")).write_text(value, encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as messages:
            self.assertIn("weather", recipes.catalog())
        self.assertEqual(messages.getvalue().count("Skipped"), 2)

    def test_invalid_source_metadata_is_rejected_before_it_can_break_the_catalog(self):
        recipe = {k: v for k, v in recipes.get("github").items() if k != "custom"}
        for fields in ({"name": ["example"]}, {"words": [1]}, {"params": "repo"}, {"params": {"repo": {"ask": "repo", "pattern": "["}}}):
            with self.subTest(fields=fields), self.assertRaises(Oops):
                recipes.validate({**recipe, **fields})

    def test_card_generation_loads_the_catalog_once_and_marks_equal_display_names(self):
        board = {"lang": "en", "sources": [{"source": "github", "id": f"github-{i}", "name": f"project {i}", "metrics": ["stars", "forks"]}
                                           for i in range(3)]}
        with mock.patch.object(recipes, "catalog", wraps=recipes.catalog) as load:
            cards = work.cards(board, {})
        self.assertTrue(all(card["shared_name"] for card in cards))
        self.assertEqual(load.call_count, 1)

    def test_usage_counts_synthetic_session_totals_without_storing_messages(self):
        stamp = datetime.now().isoformat()
        logs = self.root / "logs"
        for directory in ("sessions", "projects"):
            (logs / directory).mkdir(parents=True)
        prompt = {"timestamp": stamp, "type": "user", "sessionId": "1", "uuid": "u", "message": {"content": "private text"}}
        assistant = {"timestamp": stamp, "message": {"id": "reply", "model": "test", "usage": {"output_tokens": 11}}}
        (logs / "projects" / "example.jsonl").write_text("\n".join(map(json.dumps, (prompt, prompt, assistant, assistant))))
        (logs / "sessions" / "rollout-a.jsonl").write_text(
            json.dumps({"timestamp": stamp, "payload": {"type": "token_count", "info": {"last_token_usage": {"output_tokens": 5}}}}))
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(logs), "CODEX_HOME": str(logs)}):
            result = work.fetch(recipes.get("ai-usage"), {})
        self.assertNotIn("private text", json.dumps(result))
        self.assertEqual({key: row[stamp[:10]] for key, row in result["days"].items()}, {"tokens": 16, "prompts": 1, "sessions": 1})

    def test_builtins_use_the_same_host_checks_as_added_sources(self):
        with mock.patch.object(recipes, "validate", wraps=recipes.validate) as validate:
            catalog = recipes.catalog()
        self.assertEqual(len(catalog), 25)
        self.assertEqual(validate.call_count, len(catalog))
        for source in catalog.values():
            with self.subTest(source=source["id"]):
                for host in source["hosts"]:
                    self.assertNotIn(" ", host)

    def stripe(self, *currencies):
        now = int(datetime.now().timestamp())
        charges = [{"created": now, "amount_captured": 1000, "amount_refunded": 0, "currency": code, "status": "succeeded",
                    "captured": True} for code in currencies]
        self.patch(mock.patch.object(net, "fetch", return_value=json.dumps({"has_more": False, "data": charges}).encode()))
        return recipes.get("stripe")

    def test_each_stripe_currency_can_be_requested_and_ambiguous_totals_are_refused(self):
        stripe = self.stripe("jpy", "usd", "usd")
        today = date.today()
        with self.assertRaisesRegex(Oops, "currency=JPY"):
            recipes.read(stripe, {}, {}, today - timedelta(days=1), today)
        for code, expected in (("jpy", 1000), ("usd", 20)):
            params = recipes.clean_params(stripe, {"currency": code})
            result = recipes.read(stripe, params, {}, today - timedelta(days=1), today)
            self.assertEqual(result["unit"]["revenue"], "currency:" + code.upper())
            self.assertEqual(result["days"]["revenue"][today.isoformat()], expected)
            self.assertTrue(result["notes"])

    def test_refresh_never_relabels_old_currency_when_new_one_becomes_more_frequent(self):
        stripe = self.stripe("usd", "usd", "jpy")
        before = {"unit": {"revenue": "currency:JPY"}, "days": {"revenue": {}}}
        with mock.patch.object(work, "headers", return_value={}):
            current = work.fetch(stripe, {}, before=before)
        self.assertEqual(current["unit"]["revenue"], "currency:JPY")
        self.assertEqual(current["days"]["revenue"][date.today().isoformat()], 1000)

    def test_stripe_dry_run_discloses_unselected_payments(self):
        self.stripe("jpy", "usd")
        with mock.patch.object(work, "headers", return_value={}):
            code, output = self.cli("add", "Store", "stripe", "currency=USD", "--dry-run")
        self.assertEqual(code, 0, output)
        self.assertIn("1 in JPY", output)
        self.assertEqual(store.boards(), [])

    def test_stripe_currency_is_saved_and_cannot_be_changed_with_a_display_label(self):
        self.stripe("usd")
        with mock.patch.object(work, "headers", return_value={}):
            code, output = self.cli("add", "Store", "stripe", "--no-open")
            self.assertEqual(code, 0, output)
            self.assertEqual(store.board("Store")["sources"][0]["params"]["currency"], "USD")
            for command in (("add", "Store", "stripe", "--unit", "revenue=currency:JPY", "--no-open"),
                            ("change", "Store", "--unit", "stripe-1.revenue=currency:JPY")):
                with self.subTest(command=command):
                    code, error = self.cli(*command)
                    self.assertEqual(code, 1, error)
                    self.assertIn("currency=", error)

    def test_mixed_stripe_dashboard_can_store_each_currency_as_its_own_source(self):
        self.stripe("usd", "usd", "jpy")
        with mock.patch.object(work, "headers", return_value={}):
            code, error = self.cli("add", "Store", "stripe", "--no-open")
            self.assertEqual(code, 1)
            self.assertIn("currency=JPY", error)
            self.assertEqual(store.boards(), [])
            for currency in ("usd", "jpy"):
                code, output = self.cli("add", "Store", "stripe", "currency=" + currency, "--no-open")
                self.assertEqual(code, 0, output)
            self.assertEqual(self.cli("refresh", "Store")[0], 0)
        board = store.board("Store")
        self.assertEqual([e["params"]["currency"] for e in board["sources"]], ["USD", "JPY"])
        amounts = [(c["unit"], c["today"]) for c in work.cards(board, store.data(board)) if c["id"].endswith(".revenue")]
        self.assertEqual(amounts, [("currency:USD", 20), ("currency:JPY", 1000)])

    def test_unusable_currency_or_incomplete_cursor_is_not_a_zero(self):
        for response in ({"data": [{"created": 1, "amount_captured": 10, "status": "succeeded", "captured": True}]},
                         {"has_more": True, "data": []}):
            with self.subTest(response=response), mock.patch.object(net, "fetch", return_value=json.dumps(response).encode()), \
                    self.assertRaises(Oops):
                recipes.read(recipes.get("stripe"), {}, {}, date.today(), date.today())
