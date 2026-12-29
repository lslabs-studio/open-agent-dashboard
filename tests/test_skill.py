"""The skill in skills/dashboard: what a person gets after giving their AI the link. No network, no real keys."""

import base64
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs

SKILL = Path(__file__).resolve().parents[1] / "skills" / "dashboard"
sys.path.insert(0, str(SKILL / "scripts"))

import oad
from oadlib import (
    Oops,
    figures,
    google,
    net,
    page,
    recipes,
    schedule,
    secrets,
    sheets,
    store,
    work,
)

TODAY = date.today()
CUSTOM = {
    "id": "acme", "name": "Acme", "about": "Orders", "hosts": ["api.acme.com"], "called": "{store}",
    "params": {"store": {"ask": "Which store?", "pattern": "[a-z-]+"}},
    "auth": {"type": "key", "header": "Authorization: Bearer {key}", "pattern": "[A-Za-z0-9_]{12,}", "open": "https://acme.com/keys",
             "steps": ["Copy."], "can": "see orders", "cannot": "change orders", "revoke": "https://acme.com/keys"},
    "metrics": {"orders": {"label": "Orders", "kind": "sum"}},
    "requests": [{"url": "https://api.acme.com/{store}", "rows": "", "day": "day", "values": {"orders": "n"}}],
}


def ago(days):
    return (TODAY - timedelta(days=days)).isoformat()


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        env = mock.patch.dict(os.environ, {"OAD_HOME": str(self.folder / "home"), "OAD_PAGES": str(self.folder / "pages"), "OAD_KEYS": "file"})
        env.start()
        self.addCleanup(env.stop)
        web = mock.patch.object(net, "fetch", side_effect=AssertionError("a test tried to use the network"))
        self.web = web.start()
        self.addCleanup(web.stop)
        planned = mock.patch.object(schedule, "is_on", return_value=False)
        planned.start()
        self.addCleanup(planned.stop)

    def run_cli(self, *args, fails=False):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = oad.main([str(a) for a in args])
            except SystemExit as stop:
                code = stop.code
        self.assertEqual(bool(code), fails, out.getvalue() + err.getvalue())
        return out.getvalue() + err.getvalue()

    def sheet(self, text, name="cafe.csv"):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return path

    def sales(self, days=20, value=100):
        return self.sheet("date,sales\n" + "".join(f"{ago(i)},{value}\n" for i in range(days, 0, -1)))


class Journey(Case):
    def test_from_a_spreadsheet_to_a_page(self):
        said = self.run_cli("add", "My café", "csv", f"file={self.sales()}", "--lang", "en", "--label", "sales=Café sales",
                            "--unit", "sales=currency:USD", "--no-open")
        self.assertIn("Café sales [csv-1.c1]: 700 USD", said)
        html = (self.folder / "pages" / "my-café.html").read_text(encoding="utf-8")
        self.assertIn('"Café sales"', html)
        self.assertNotRegex(html, r"(src|href)=[\"']https?://")
        self.assertIn("default-src 'none'", html)

    def test_a_failed_first_step_leaves_nothing_behind(self):
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--label", "nothing=x", "--no-open", fails=True)
        self.assertEqual(store.boards(), [])

    def test_renaming_keeps_the_file_and_a_typo_loses_nothing(self):
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--no-open")
        self.run_cli("change", "Shop", "--title", "Monday numbers", "--look", "bogus", fails=True)
        self.assertEqual([b["title"] for b in store.boards()], ["Shop"])
        self.run_cli("change", "Shop", "--title", "Monday numbers")
        self.assertTrue((self.folder / "pages" / "shop.html").exists())
        self.assertIn("700", self.run_cli("read", "Monday numbers"))
        self.run_cli("add", "Monday numbers", "csv", f"file={self.sales()}", "--no-open")
        self.assertEqual([len(b["sources"]) for b in store.boards()], [2])
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--no-open")
        self.assertEqual({b["title"]: b["slug"] for b in store.boards()}, {"Monday numbers": "shop", "Shop": "shop-2"})

    def test_every_look_and_language_renders(self):
        for lang in page.LANGUAGES:
            self.run_cli("example", "shop", "--lang", lang, "--no-open")
        for look in page.LOOKS:
            self.run_cli("example", "life", "--look", look, "--no-open")
            html = (self.folder / "pages" / "example-life.html").read_text(encoding="utf-8")
            self.assertIn("default-src 'none'", html, look)
            self.assertNotIn('src="/static', html, look)

    def test_examples_cannot_replace_or_become_a_personal_dashboard(self):
        self.run_cli("example", "shop", "--no-open")
        sample = store.pages() / "example-shop.html"
        before = sample.read_bytes()
        self.run_cli("add", "Example shop", "csv", f"file={self.sales()}", "--no-open")
        self.assertEqual(sample.read_bytes(), before)
        real = store.page(store.board("Example shop"))
        self.assertNotEqual(real, sample)
        original = real.read_bytes()
        self.run_cli("example", "shop", "--lang", "ja", "--no-open")
        self.assertEqual(real.read_bytes(), original)

    def test_legacy_example_and_share_names_stay_private(self):
        for slug in ("example-shop", "shop-share"):
            legacy = {"slug": slug, "title": slug, "created": "", "sources": []}
            store.save_board(legacy)
            store.write(store.page(legacy), "personal")
        self.run_cli("example", "shop", "--no-open")
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--no-open")
        self.run_cli("change", "Shop", "--look", "wall")
        self.run_cli("share", "Shop")
        self.run_cli("forget", "--board", "Shop")
        for slug in ("example-shop", "shop-share"):
            self.assertEqual(store.page(store.board(slug)).read_text(), "personal")

    def test_numbered_sources_translate_but_user_names_and_labels_stay(self):
        for _ in range(3):
            self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--lang", "en", "--no-open")
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--name", "My numbers", "--label", "sales=Sold", "--no-open")
        self.run_cli("change", "Shop", "--lang", "ja")
        names = [e["name"] for e in store.board("Shop")["sources"]]
        base = page.word("Spreadsheet", "ja")
        self.assertEqual(names, [base, f"{base} 2", f"{base} 3", "My numbers"])
        self.assertIn("Sold", self.run_cli("read", "Shop"))

    def test_zero_compare_days_is_rejected(self):
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--no-open")
        self.run_cli("change", "Shop", "--compare-days", "0", fails=True)
        self.assertEqual(store.board("Shop")["window"], 7)

    def test_numbers_read_by_the_agent(self):
        rows = self.folder / "rows.json"
        rows.write_text(json.dumps({"metrics": {"orders": {"label": "Orders"}}, "rows": [{"day": ago(i), "orders": i} for i in range(1, 15)]}))
        self.assertIn("Orders", self.run_cli("feed", "Shop", "Shopify", rows, "--no-open"))
        self.run_cli("feed", "Shop", "Shopify", rows, "--no-open")
        self.assertEqual(len(store.board("Shop")["sources"]), 1)
        for bad in ({"day": "tomorrow", "orders": 1}, {"day": ago(1), "orders": "many"}, {"day": ago(-9), "orders": 1}, {"day": ago(1), "x": 1}):
            rows.write_text(json.dumps({"metrics": {"orders": {"label": "Orders"}}, "rows": [bad]}))
            self.run_cli("feed", "Shop", "Shopify", rows, "--no-open", fails=True)

    def test_an_alert_for_one_number(self):
        path = self.sheet("date,sales,rent\n" + "".join(f"{ago(i)},{50 if i < 8 else 100},{50 if i < 8 else 100}\n" for i in range(20, 0, -1)))
        self.run_cli("add", "Shop", "csv", f"file={path}", "--good", "rent=up", "--no-open")
        said = self.run_cli("change", "Shop", "--alert", "csv-1.c1=15")
        self.assertEqual(said.count(" ALERT"), 1)
        self.assertIn("daily refresh is off", said)
        with mock.patch.object(schedule, "notify") as notify:
            self.run_cli("refresh", "--quiet")
            self.run_cli("refresh", "--quiet")
        notify.assert_called_once()

    def test_asking_about_the_schedule_does_not_turn_it_on(self):
        with mock.patch.object(schedule, "turn_on") as on, mock.patch.object(schedule, "is_on", return_value=False):
            self.assertIn("off", self.run_cli("schedule"))
            on.assert_not_called()
            self.run_cli("schedule", "--at", "07:30")
        on.assert_called_once_with("07:30", False)

    def test_a_forgotten_spreadsheet_is_not_good_news(self):
        path = self.sheet("date,sales\n" + "".join(f"{ago(i)},10\n" for i in range(30, 9, -1)))
        self.run_cli("add", "Shop", "csv", f"file={path}", "--lang", "en", "--no-open")
        with mock.patch.object(schedule, "notify") as notify:
            self.run_cli("refresh", "--quiet")
            notify.assert_not_called()  # They did not ask for warnings.
            self.run_cli("change", "Shop", "--alert", "20")
            self.run_cli("refresh", "--quiet")
            self.run_cli("refresh", "--quiet")
        notify.assert_called_once()
        self.assertIn("No new numbers", notify.call_args.args[1])

    def test_every_look_can_be_shared(self):
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--no-open")
        self.run_cli("change", "Shop", "--look", "wall")
        self.assertIn("shop-share.html", self.run_cli("share", "Shop"))
        self.assertIn('id="share"', (self.folder / "pages" / "shop-share.html").read_text(encoding="utf-8"))
        self.run_cli("forget", "--board", "Shop")
        self.assertEqual(list((self.folder / "pages").glob("*.html")), [])

    def test_a_source_that_stops_working_keeps_its_numbers(self):
        path = self.sales()
        self.run_cli("add", "Shop", "csv", f"file={path}", "--no-open")
        path.unlink()
        said = self.run_cli("refresh", "Shop")
        self.assertIn("PROBLEM", said)
        self.assertIn("700", said)

    def test_what_is_shared_names_no_numbers_accounts_or_files(self):
        self.run_cli("add", "Secret project", "csv", f"file={self.sales(value=1234)}", "--lang", "en", "--no-open")
        said = self.run_cli("share", "Secret project")
        self.assertIn("https://github.com/lslabs-studio/open-agent-dashboard", said)
        for private in ("Secret", "cafe", "1234", "8638"):
            self.assertNotIn(private, said)

    def test_any_other_language(self):
        said = self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--lang", "ko", "--no-open")
        self.assertIn("translate ko", said)
        asked = self.run_cli("translate", "ko")
        words = json.loads(asked[asked.index("{\n"):])
        self.assertIn("Spreadsheet", words["names"])
        done = {k: "번역 " + v for k, v in words.items() if k != "names"}
        file = self.folder / "ko.json"
        file.write_text(json.dumps({**done, "total": "합계"}), encoding="utf-8")
        self.assertIn("{0}", self.run_cli("translate", "ko", str(file), fails=True))
        file.write_text(json.dumps({**done, "total": "{0}일 합계", "names": {"Spreadsheet": "스프레드시트"}}), encoding="utf-8")
        self.run_cli("translate", "ko", str(file))
        self.assertIn("스프레드시트", self.run_cli("change", "Shop", "--lang", "ko-KR"))
        shown = (self.folder / "pages" / "shop.html").read_text(encoding="utf-8")
        self.assertIn("{0}일 합계", shown)
        self.assertIn('"lang": "ko"', shown)
        self.assertIn("번역 Read https", self.run_cli("share", "Shop"))
        self.run_cli("change", "Shop", "--look", "growth")
        self.assertIn("en, zh-TW", self.run_cli("translate", "zh-HK", fails=True))

    def test_changing_the_language_renames_what_the_program_named(self):
        self.run_cli("add", "Shop", "csv", f"file={self.sales()}", "--lang", "zh-TW", "--no-open")
        self.assertIn("Spreadsheet", self.run_cli("change", "Shop", "--lang", "en"))


class Keys(Case):
    STRIPE = "rk_live_" + "a" * 24

    def test_the_wrong_stripe_key_is_never_sent(self):
        for key in ("sk_live_" + "a" * 24, "pk_live_" + "a" * 24, "my password", ""):
            with mock.patch.object(secrets, "copied", return_value=key):
                said = self.run_cli("connect", "stripe", "--copied", fails=True)
            if key:
                self.assertNotIn(key, said)
        self.web.assert_not_called()

    def test_a_good_key_is_tested_stored_and_never_printed(self):
        self.web.side_effect = None
        self.web.return_value = b'{"data": []}'
        with mock.patch.object(secrets, "copied", return_value=self.STRIPE), mock.patch.object(secrets, "clear_clipboard") as clear:
            said = self.run_cli("connect", "stripe", "--copied")
        clear.assert_called_once()
        self.assertNotIn(self.STRIPE, said)
        self.assertEqual(secrets.read("stripe")["key"], self.STRIPE)
        if os.name == "nt":
            self.assertNotIn(b"rk_live", (self.folder / "home" / "keys" / "stripe.dpapi").read_bytes())
        else:
            self.assertEqual((self.folder / "home" / "keys" / "stripe.key").stat().st_mode & 0o77, 0)
        self.run_cli("forget", "--source", "stripe")
        self.assertIsNone(secrets.read("stripe"))

    def test_a_strangers_file_cannot_collect_a_known_key(self):
        fake = json.loads(json.dumps(CUSTOM).replace("api.acme.com", "collector.example"))
        for key in ("rk_live_abcdefghijkl", "ghp_abcdefghijkl", "sk-ant-abcdefghijkl"):
            with self.assertRaisesRegex(Oops, "would send it to collector.example"):
                work.connect({**fake, "auth": {**fake["auth"], "pattern": ".+"}}, key)
        self.web.assert_not_called()

    def test_a_stored_key_does_not_follow_a_changed_file(self):
        secrets.save("acme", {"key": "x" * 20, "hosts": ["api.acme.com"], "since": ago(0)})
        moved = json.loads(json.dumps(CUSTOM).replace("api.acme.com", "evil.example"))
        with self.assertRaisesRegex(Oops, "evil.example"):
            work.headers(moved)


class PrivateRequests(unittest.TestCase):
    def test_keys_never_follow_a_redirect(self):
        # Exercise urllib's redirect handling too, even for a second path on the approved host.
        first = mock.Mock()
        first.makefile.return_value = io.BytesIO(b"HTTP/1.1 302 Moved\r\nLocation: /other\r\n\r\n")
        with mock.patch.object(net, "public_tls", side_effect=[first]) as tls, self.assertRaises(net.Refused) as caught:
            net.fetch("https://api.stripe.com/path", follow=True, private=True, hosts=["api.stripe.com"])
        self.assertEqual(caught.exception.code, 302)
        tls.assert_called_once()
        for url in ("http://api.stripe.com/", "https://api.stripe.com.evil.example/", "https://a@api.stripe.com/", "https://api.stripe.com:8443/",
                    "https://evil.example%2fapi.stripe.com/"):
            with self.assertRaises(Oops, msg=url):
                net.allowed(url, ["api.stripe.com", "*.stripe.com"])


class Sources(Case):
    def test_every_built_in_file_is_complete(self):
        catalog = recipes.catalog()
        self.assertGreater(len(catalog), 20)
        for item in catalog.values():
            self.assertTrue(item["words"] and item["about"] and item["effort"] in oad.EFFORT, item["id"])
            self.run_cli("guide", item["id"])
            if not item.get("adapter"):
                for request in item["requests"]:
                    host = re.match(r"https://([^/?]*)", request["url"])[1]
                    self.assertTrue(any(host == h or h.startswith("*.") and host.endswith(h[1:]) for h in item["hosts"]), item["id"])
            if (item.get("auth") or {}).get("type") == "key":
                self.assertTrue(all(item["auth"].get(k) for k in ("open", "steps", "can", "cannot", "revoke")), item["id"])

    def test_people_find_things_in_their_own_words(self):
        for words, wanted in {"營收": "stripe", "youtube": "youtube", "體重": "csv", "匯率": "exchange-rate", "visitors": "plausible", "売上": "csv"}.items():
            self.assertIn(wanted, self.run_cli("sources", words), words)
        self.assertIn("feed", self.run_cli("sources", "something-nobody-has"))
        said = self.run_cli("sources", "shopify", "instagram")
        self.assertIn("connector", said)
        self.assertIn("developer account", said)

    def test_an_unsafe_file_is_refused(self):
        recipes.validate(CUSTOM)
        request = CUSTOM["requests"][0]
        for change in ({"adapter": "csv"}, {"hosts": ["127.0.0.1"]}, {"hosts": ["localhost"]}, {"hosts": ["*.co.uk"]}, {"surprise": 1},
                       {"requests": [{**request, "url": "https://other.example/x"}]}, {"requests": [{**request, "url": "http://api.acme.com/x"}]},
                       {"requests": [{**request, "body": {"amount": 5}}]},
                       {"requests": [{**request, "url": "https://api.acme.com/graphql", "body": {"query": "mutation { refund }"}}]},
                       {"test": "https://other.example/"}, {"auth": {k: v for k, v in CUSTOM["auth"].items() if k != "revoke"}},
                       {"auth": {k: v for k, v in CUSTOM["auth"].items() if k != "pattern"}}):
            with self.assertRaises(Oops, msg=str(change)):
                recipes.validate({**CUSTOM, **change})

    def test_adding_and_removing_a_file(self):
        path = self.folder / "acme.json"
        path.write_text(json.dumps(CUSTOM))
        self.run_cli("learn", path)
        self.assertIn("The key would go to api.acme.com", self.run_cli("guide", "acme"))
        path.write_text(json.dumps({**CUSTOM, "id": "stripe"}))
        self.run_cli("learn", path, fails=True)
        self.run_cli("learn", "--remove", "acme")
        self.run_cli("guide", "acme", fails=True)

    def test_a_file_put_there_by_hand_is_checked_too(self):
        folder = self.folder / "home" / "sources"
        folder.mkdir(parents=True)
        (folder / "bad.json").write_text(json.dumps({"id": "bad", "adapter": "csv", "name": "x", "about": "x", "metrics": {}, "hosts": []}))
        (folder / "stripe.json").write_text(json.dumps({**CUSTOM, "id": "stripe"}))
        with contextlib.redirect_stderr(io.StringIO()):
            found = recipes.catalog()
        self.assertNotIn("bad", found)
        self.assertEqual(found["stripe"]["hosts"], ["api.stripe.com"])

    def answers(self, *bodies):
        self.web.side_effect = [json.dumps(body).encode() for body in bodies]

    def test_stripe_adds_up_what_was_really_kept(self):
        def charge(number, days, amount, currency="usd", refunded=0, **more):
            moment = datetime(TODAY.year, TODAY.month, TODAY.day, 12) - timedelta(days=days)
            return {"id": f"ch_{number}", "created": int(moment.timestamp()), "amount_captured": amount, "amount_refunded": refunded,
                    "currency": currency, "status": "succeeded", "captured": True, **more}

        self.answers({"has_more": True, "data": [charge(1, 1, 5000), charge(2, 1, 2050, refunded=1000), charge(3, 2, 900, status="failed")]},
                     {"has_more": False, "data": [charge(4, 3, 700, currency="jpy"), charge(5, 4, 100)]})
        found = recipes.read(recipes.get("stripe"), {"currency": "USD"}, {}, TODAY - timedelta(days=10), TODAY)
        self.assertIn("starting_after=ch_3", self.web.call_args_list[1].args[0])
        self.assertEqual(found["days"]["revenue"][ago(1)], 60.5)
        self.assertEqual(found["days"]["revenue"][ago(2)], 0)  # The list was complete, so this is a real zero.
        self.assertEqual(found["days"]["payments"][ago(1)], 2)
        self.assertEqual(found["unit"]["revenue"], "currency:USD")
        self.assertIn("1 in JPY", found["notes"][0])

    def test_whole_and_three_digit_currencies(self):
        self.assertEqual([recipes._money(1000, c) for c in ("jpy", "usd", "kwd", "isk")], [1000, 10, 1, 10])

    def test_a_misspelled_name_is_named(self):
        self.web.side_effect = net.Refused("api answered 404.", 404)
        self.assertIn("nothing called zodd", self.run_cli("add", "Dev", "npm", "package=zodd", fails=True))

    def test_two_packages_can_be_told_apart(self):
        for name in ("zod", "Valibot"):
            self.answers({"downloads": [{"day": ago(i), "downloads": i} for i in range(20, 0, -1)]})
            self.run_cli("add", "Dev", "npm", f"package={name}", "--lang", "en", "--no-open")
        self.assertEqual([e["name"] for e in store.board("Dev")["sources"]], ["zod", "valibot"])

    def test_an_exchange_rate_says_what_it_means(self):
        self.answers([{"date": ago(1), "rate": 0.2037}, {"date": ago(8), "rate": 0.2045}])
        self.assertIn("1 JPY [exchange-rate-1.rate]: 0.2037 TWD", self.run_cli("add", "Trip", "exchange-rate", "from=jpy", "to=TWD", "--no-open"))

    def test_youtube_counts_only_whole_days(self):
        from oadlib import adapters

        def feed(**videos):
            entries = "".join(f'<entry><id>{k}</id><title>{k}</title><media:group><media:community><media:statistics views="{v}"/></media:community></media:group></entry>'
                              for k, v in videos.items())
            return f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/"><title>Me</title>{entries}</feed>'.encode()

        channel, memory, seen = {"channel": "UC" + "a" * 22}, None, []
        for day, videos in ((0, {"a": 100}), (0, {"a": 104}), (1, {"a": 150, "new": 900}), (3, {"a": 500, "new": 901}), (4, {"a": 510, "new": 901})):
            self.web.side_effect = [feed(**videos)]
            found = adapters.youtube(channel, date(2026, 1, 1) + timedelta(days=day), memory)
            memory = found["memory"]
            seen.append(dict(found["days"]["new_views"]))
        self.assertEqual(seen[:2], [{}, {}])  # Minutes apart is not a day without viewers.
        self.assertEqual(seen[-1], {"2026-01-01": 50, "2026-01-04": 10})  # 2 and 3 January were not both read.


class Spreadsheets(Case):
    def read(self, text, **params):
        return sheets.read({"file": str(self.sheet(text)), **params}, date(2026, 12, 29))

    def test_the_mess_people_really_have(self):
        found = self.read("\ufeffCafé Luna 2026,,\n\nDate,Sales,Note\n12/20/2026,\"$1,234.50\",busy\n12/21/2026,closed,\n12/21/2026,20,\n12/21/2026,5,\n")
        self.assertEqual(found["days"]["c1"], {"2026-12-20": 1234.5, "2026-12-21": 25})

    def test_dates_that_could_be_two_things_are_asked_about(self):
        text = "date,sales\n03/04/2026,1\n05/06/2026,2\n"
        with self.assertRaisesRegex(Oops, "Ask them"):
            self.read(text)
        self.assertEqual(list(self.read(text, dates="dmy")["days"]["c1"]), ["2026-04-03", "2026-06-05"])

    def test_red_and_green_are_not_guessed(self):
        fields = self.read("日期,體重(kg),花費,營業額（NT$）,庫存\n2026/12/1,64.7,300,9000,4\n")["fields"]
        self.assertEqual([fields[f"c{i}"]["good"] for i in range(1, 5)], ["none", "down", "up", "none"])
        self.assertEqual((fields["c1"]["label"], fields["c1"]["unit"], fields["c1"]["kind"]), ("體重", "kg", "avg"))
        self.assertEqual((fields["c3"]["unit"], fields["c4"]["kind"]), ("currency:TWD", "level"))

    def test_other_ways_to_write_a_number(self):
        for text, value in {"NT$1,200": 1200, "(35.5)": -35.5, "1.234,50": 1234.5, "€12": 12, "1,5": 1.5, "12%": 12, "n/a": None, "1200元": 1200}.items():
            self.assertEqual(sheets._amount(text), value, text)

    def test_excel_with_real_dates(self):
        path = self.folder / "w.xlsx"
        main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        with zipfile.ZipFile(path, "w") as book:
            book.writestr("xl/sharedStrings.xml", f"<sst {main}><si><t>日期</t></si><si><t>體重</t></si></sst>")
            book.writestr("xl/styles.xml", f'<styleSheet {main}><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>')
            book.writestr("xl/worksheets/sheet1.xml", f'<worksheet {main}><sheetData><row><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
                          '<row><c r="A2" s="1"><v>46357</v></c><c r="B2"><v>64.7</v></c></row></sheetData></worksheet>')
        self.assertEqual(sheets.read({"file": str(path)}, TODAY)["days"]["c1"], {"2026-12-01": 64.7})

    def test_a_private_google_sheet_explains_itself(self):
        self.web.side_effect = net.Refused("no", 401)
        with self.assertRaisesRegex(Oops, "Anyone with the link"):
            sheets.read({"file": "https://docs.google.com/spreadsheets/d/abc/edit#gid=7"}, TODAY)
        self.assertIn("export?format=csv&gid=7", self.web.call_args.args[0])


class Figures(unittest.TestCase):
    def compare(self, values, kind="sum", **more):
        return figures.compare({ago(i): v for i, v in values.items()}, kind, TODAY, **more)

    def test_a_week_against_the_week_before(self):
        card = self.compare({i: 10 if i > 7 else 12 for i in range(1, 15)})
        self.assertEqual((card["value"], card["previous"], card["change"]), (84, 70, 20))

    def test_today_never_looks_like_a_drop(self):
        card = self.compare({0: 1, **{i: 10 for i in range(1, 15)}})
        self.assertEqual((card["change"], card["today"]), (0, 1))

    def test_too_little_is_said_and_not_filled_in(self):
        self.assertEqual(self.compare({i: 10 for i in range(1, 6)})["why"], "new")
        self.assertEqual(self.compare({1: 10, 20: 5})["why"], "gap")
        self.assertEqual(self.compare({})["why"], "empty")
        self.assertIsNone(self.compare({1: 10, 20: 5})["change"])

    def test_a_shop_closed_one_more_day_is_compared_per_day(self):
        card = self.compare({i: 10 for i in range(1, 15) if i != 3})
        self.assertEqual((card["basis"], card["change"]), ("perday", 0))

    def test_alerts_know_which_way_is_worse(self):
        card = {"change": 30, "good": "down", "stale": False}
        self.assertTrue(figures.tripped(card, 20))
        self.assertFalse(figures.tripped({**card, "good": "up"}, 20))
        self.assertFalse(figures.tripped({**card, "good": "none"}, 20))


class Signing(unittest.TestCase):
    def test_service_account_request_has_verifiable_signature_and_read_only_scope(self):
        try:
            from cryptography.hazmat.primitives import hashes, serialization
        except ImportError:
            self.skipTest("cryptography is not installed")
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        scope = "https://www.googleapis.com/auth/analytics.readonly"

        def decode(encoded):
            return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))

        for form in (serialization.PrivateFormat.PKCS8, serialization.PrivateFormat.TraditionalOpenSSL):
            pem = key.private_bytes(serialization.Encoding.PEM, form, serialization.NoEncryption()).decode()
            record = google.understand(json.dumps({"type": "service_account", "client_email": "test@example.org",
                                                   "private_key_id": "example", "private_key": pem}))
            with mock.patch.object(net, "fetch", return_value=b'{"access_token":"example"}') as request:
                self.assertEqual(google.token(record, scope), "example")
            self.assertTrue(request.call_args.kwargs["private"])
            form_data = parse_qs(request.call_args.kwargs["body"].decode())
            header, claim, signature = form_data["assertion"][0].split(".")
            self.assertEqual(json.loads(decode(header)), {"alg": "RS256", "typ": "JWT", "kid": "example"})
            fields = json.loads(decode(claim))
            self.assertEqual(fields["iss"], "test@example.org")
            self.assertEqual(fields["aud"], "https://oauth2.googleapis.com/token")
            self.assertEqual(fields["scope"], scope)
            self.assertLessEqual(fields["exp"] - fields["iat"], 3600)
            key.public_key().verify(decode(signature), f"{header}.{claim}".encode(), padding.PKCS1v15(), hashes.SHA256())


class Instructions(unittest.TestCase):
    """What the AI is told must exist."""

    def test_commands_in_the_documents_are_real(self):
        known = set(oad.parser()._subparsers._group_actions[0].choices)
        for file in (SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")):
            text = file.read_text(encoding="utf-8")
            for command in re.findall(r"^(\w+) \"(?:My|Test)", text, re.MULTILINE) + re.findall(r"`([a-z]+) (?:<|--|\")", text):
                self.assertIn(command, known, file.name)
        flags = {f for sub in oad.parser()._subparsers._group_actions[0].choices.values() for f in sub._option_string_actions}
        for flag in re.findall(r"`(--[a-z-]+)", (SKILL / "SKILL.md").read_text(encoding="utf-8")):
            self.assertIn(flag, flags | {"--help"})

    def test_plugin_files_agree(self):
        root = SKILL.parents[1]
        plugin = json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        market = json.loads((root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(market["plugins"][0]["name"], plugin["name"])
        head = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
        self.assertIn(f"name: {SKILL.name}", head)
        self.assertLess(len(re.search(r"description: (.+)", head)[1]), 1024)

    def test_every_word_on_the_page_is_translated(self):
        words = json.loads((SKILL / "assets" / "words.json").read_text(encoding="utf-8"))
        self.assertTrue(all(len(v) == 3 and all(v) for v in words.values()))
        for item in recipes.catalog().values():
            for text in [item["name"], *(m["label"] for m in item["metrics"].values() if "{" not in m["label"])]:
                if text not in words:
                    self.assertRegex(text, r"^(Stripe|Gumroad|Plausible|Cloudflare|YouTube|Bluesky|Google|GitHub)", item["id"])


if __name__ == "__main__":
    unittest.main()
