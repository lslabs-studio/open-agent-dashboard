"""Check what visitors can submit before testing the real consent endpoints."""

import unittest
from html.parser import HTMLParser

from board import onboarding, wizard


class Forms(HTMLParser):
    def __init__(self, page, *, gallery=False):
        super().__init__()
        self.assets = [
            ("link", {"rel": "stylesheet", "href": "/static/studio.css"}),
            ("script", {"src": "/static/locale.js", "defer": None}),
            ("script", {"src": "/static/widgets.js", "defer": None}),
            ("script", {"src": "/static/studio.js", "defer": None}),
        ] if gallery else []
        self.forms = []
        self.fields = None
        self.links = []
        self.radios = []
        self.feed(page)
        self.close()
        assert self.fields is None
        assert not self.assets

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag in ("script", "link") and self.assets:
            assert (tag, data) == self.assets.pop(0)
            return
        assert tag not in ("script", "iframe", "img", "link")
        assert not any(key.startswith("on") for key in data)
        if data.get("class") == "brand":
            assert (tag, data["href"]) == ("a", "/home")
        elif tag == "a":
            self.links.append(data["href"])
        if tag == "form":
            assert self.fields is None
            choosing = data["method"].lower() == "get" and data["action"] == SETUP
            assert choosing or (
                data["method"].lower() == "post"
                and (data["action"] == ACTION or data["action"].startswith(SETUP + "?step="))
            )
            self.fields = {}
            self.forms.append(self.fields)
        if tag in ("input", "button", "select", "textarea") and "name" in data:
            if data.get("type") == "radio":
                self.radios.append(data)
                return
            assert data["name"] not in self.fields
            self.fields[data["name"]] = data

    def handle_endtag(self, tag):
        if tag == "form":
            self.fields = None

    def matching(self, **values):
        return [
            form
            for form in self.forms
            if all(
                form.get(key, {}).get("value") == value for key, value in values.items()
            )
        ]


ACTION = "/start?key=1&single=2"
SETUP = "/setup/test-ticket"
PROVIDERS = ("local", "csv", "hermes", "github_report", "perplexity")


def example(kind="instagram", provider="inbox", status="auth_required"):
    role = {
        "source_id": "a",
        "kind": kind,
        "label": "A",
        "status": "待授權",
        "cycles": 0,
        "target": "@owned",
        "preferred": "",
        "agent": "Agent A",
        "reason": "可讀取指定來源",
        "metrics": ["views"],
    }
    automation = {
        "state": "待授權",
        "roles": [role],
        "ready": 0,
        "total": 1,
        "notify": True,
        "paused": False,
        "daily_at": "08:00",
        "warnings": [],
        "delivery": "尚未啟用通知",
    }
    source = {
        "id": "a",
        "provider": provider,
        "label": "A",
        "target": "",
        "status": status,
    }
    return {
        "title": "我的看板",
        "goal": "A 的瀏覽量",
        "timezone": "Asia/Taipei",
        "sources": [source],
        "automation": automation,
    }


def options(**overrides):
    return {
        "url": "/enter/example",
        "google_ready": False,
        "native": {},
        "channels": ["local", "telegram"],
        "providers": PROVIDERS,
        "channel": "off",
        **overrides,
    }


def setup(board, opts, step=None, via=None):
    return wizard.render(SETUP, board, opts, step, via)


def team():
    """Two unlinked sources and a requested notification."""
    board = example()
    first = board["automation"]["roles"][0]
    board["automation"]["roles"].append(dict(first, source_id="b", label="B"))
    board["sources"].append(dict(board["sources"][0], id="b", label="B"))
    return board


class OnboardingTest(unittest.TestCase):
    def test_welcome_and_setup_identify_the_same_app(self):
        for html in (onboarding.welcome(ACTION, []), setup(example(), options())):
            self.assertIn(" · OpenAgent Dashboard</title>", html)
            self.assertIn("OpenAgent Dashboard <span>LS-Labs</span>", html)
            self.assertNotIn("relay", html.lower())

    def test_welcome_new_and_existing(self):
        item = {
            "title": "A <img>",
            "id": "a",
            "setup_url": "/setup/a",
            "url": "/enter/a",
            "demo": False,
        }
        forms = Forms(
            onboarding.welcome(ACTION, [item, dict(item, demo=True, url="/enter/demo")]), gallery=True
        )
        (goal,) = [form for form in forms.forms if "goal" in form]
        self.assertIn("required", goal["goal"])
        self.assertNotIn("action", goal)
        self.assertEqual(len(forms.matching(action="sample")), 1)
        self.assertCountEqual(forms.links, ["/setup/a", "/enter/a", "/enter/demo"])
        self.assertFalse(Forms(onboarding.welcome(ACTION, []), gallery=True).links)

    def ways(self, board, opts, step=None):
        return [radio["value"] for radio in Forms(setup(board, opts, step)).radios]

    def test_each_page_has_one_question_and_one_main_action(self):
        board = team()
        for step in (None, "a", "b", "notify", "done"):
            html = setup(board, options(), step)
            self.assertNotIn("<script", html)
            dock = html[html.index('class="dock"'):]
            self.assertEqual(dock.count("primary"), 1, step)
            self.assertEqual(html.count('aria-current="step"'), 1)
            self.assertIn("看板已建立", html)
        self.assertIn("第 2 步，共 5 步", setup(board, options()))

    def test_steps_follow_real_progress_and_skipping(self):
        board = team()
        plan = board["automation"]
        self.assertEqual(wizard.upcoming(plan), "a")
        self.assertEqual(wizard.upcoming(plan, "a"), "b")
        plan["roles"][1]["bound"] = True
        self.assertEqual(wizard.upcoming(plan), "a")
        self.assertEqual(wizard.upcoming(plan, "a"), "notify")
        self.assertEqual(wizard.progress(plan), (1, 2))
        plan["channel"] = "local"
        self.assertEqual(wizard.upcoming(plan, "a"), "done")
        plan["roles"][0]["bound"] = True
        self.assertEqual(wizard.upcoming(plan), "done")
        # An unknown or foreign step never selects another board's source.
        self.assertEqual(setup(board, options(), "ffff"), setup(board, options(), "done"))

    def test_finish_explains_none_partial_and_all(self):
        board = team()
        roles = board["automation"]["roles"]
        none = setup(board, options(), "done")
        self.assertIn("還沒有連結任何資料", none)
        self.assertLess(none.rindex("查看看板"), none.rindex("繼續連結資料"))
        roles[0]["bound"] = True
        partial = setup(board, options(), "done")
        self.assertIn("還有 1 個來源沒連結", partial)
        self.assertLess(partial.rindex("繼續連結資料"), partial.rindex("查看看板"))
        roles[1]["bound"] = True
        complete = setup(board, options(), "done")
        self.assertIn("設定完成", complete)
        self.assertNotIn("繼續連結資料", complete)

    def test_choices_state_what_the_owner_needs(self):
        html = setup(example(), options())
        self.assertEqual(html.count('class="need"'), html.count('type="radio"'))
        self.assertIn("不需要登入", html)
        self.assertIn("稍後再做", html)
        (sample,) = Forms(html).matching(action="sample")
        self.assertEqual(set(sample), {"action"})
        self.assertNotIn('href="/home">改看免登入的公開資料', html)
        self.assertIn('href="/home">改看免登入的公開資料', setup(example(), options(owner=True)))

    def test_provider_fields_and_explicit_approval(self):
        expected = {
            "local": {"url", "token", "multi"},
            "csv": {"path"},
            "hermes": {"url", "token", "allow_cost"},
            "perplexity": {"allow_cost"},
            "github_report": {"name", "repo", "read_token"},
        }
        for provider, fields in expected.items():
            forms = Forms(setup(example(), options(), "a", provider))
            (form,) = forms.matching(action="bind", provider=provider, source_id="a")
            self.assertEqual(set(form), fields | {"action", "source_id", "provider"})
            for key in fields & {"token", "read_token"}:
                self.assertEqual(form[key]["type"], "password")
                self.assertNotIn("value", form[key])
            for key in fields & {"multi", "allow_cost"}:
                self.assertNotIn("checked", form[key])
                self.assertEqual(form[key]["value"], "yes")
                self.assertEqual("required" in form[key], key == "allow_cost")
            self.assertFalse(forms.matching(action="unbind"))

    def test_filter_providers_and_channels(self):
        opts = options(providers=["csv", "unknown"], channels=["local"])
        self.assertEqual(self.ways(example(), opts), ["csv"])
        self.assertFalse(Forms(setup(example(), opts, "a", "local")).matching(action="bind"))
        forms = Forms(setup(example(), opts, "notify"))
        self.assertTrue(forms.matching(channel="local"))
        self.assertFalse(forms.matching(channel="telegram"))

    def test_reuse_is_offered_only_for_matching_sources(self):
        opts = options(reusable={"a"})
        self.assertEqual(self.ways(team(), opts, "a")[0], "reuse")
        self.assertNotIn("reuse", self.ways(team(), opts, "b"))
        (reuse,) = Forms(setup(team(), opts, "a", "reuse")).matching(action="reuse")
        self.assertEqual(set(reuse), {"action"})
        self.assertFalse(Forms(setup(team(), opts, "b", "reuse")).matching(action="reuse"))

    def test_respect_named_agent_and_notifications(self):
        board = example()
        board["automation"]["roles"][0]["preferred"] = "OpenClaw<img>"
        board["automation"]["notify"] = False
        config = options(native={"a": "/connect/inbox"})
        self.assertEqual(self.ways(board, config), ["local", "github_report"])
        self.assertFalse(Forms(setup(board, config, "notify")).matching(action="delivery"))
        board["automation"]["notify"] = True
        forms = Forms(setup(board, options(channel="telegram"), "notify"))
        self.assertTrue(forms.matching(channel="off"))
        self.assertFalse(forms.matching(channel="telegram"))

    def test_local_targets_only(self):
        for url in (
            "javascript:bad",
            "//site.test",
            "https://site.test",
            "/\\site.test",
        ):
            with self.assertRaises(ValueError):
                setup(example(), options(url=url))
        page = setup(
            example(), options(native={"a": "http://127.0.0.1:8765/connect/a"}), "a", "inbox"
        )
        self.assertIn("http://127.0.0.1:8765/connect/a", Forms(page).links)

    def test_google_is_never_a_dead_end(self):
        config = options(native={"a": "/connect/google"}, origin="http://127.0.0.1:8765")
        for kind in ("ga4", "gsc"):
            board = example(kind, kind)
            self.assertEqual(self.ways(board, config)[:2], ["google", "csv"])
            html = setup(board, config, "a", "google")
            forms = Forms(html)
            self.assertNotIn("/connect/google", forms.links)
            (client,) = forms.matching(action="google_client")
            self.assertEqual(set(client), {"action", "client_id", "client_secret"})
            self.assertEqual(client["client_secret"]["type"], "password")
            self.assertIn("http://127.0.0.1:8765/oauth/callback", html)
            ready = dict(config, google_ready=True)
            forms = Forms(setup(board, ready, "a", "google"))
            self.assertIn("/connect/google", forms.links)
            self.assertFalse(forms.matching(action="google_client"))

    def test_public_github_needs_no_step(self):
        public = example("github", "github", "pending")
        public["automation"]["notify"] = False
        self.assertEqual([s[0] for s in wizard.sequence(public["automation"])], ["done"])
        forms = Forms(setup(public, options()))
        self.assertFalse(
            forms.matching(action="bind") or forms.matching(action="unbind")
        )

    def test_bound_source_and_delivery(self):
        board = example(status="ok")
        board["automation"].update(paused=True, warnings=["<script>warning</script>"])
        board["automation"]["roles"][0].update(reason="<img>", bound=True)
        forms = Forms(setup(board, options(channel="local"), "done"))
        self.assertTrue(forms.matching(action="resume"))
        self.assertFalse(forms.matching(action="pause"))
        self.assertIn("/enter/example", forms.links)
        linked = Forms(setup(board, options(), "a"))
        self.assertTrue(linked.matching(action="unbind", source_id="a"))
        board["automation"]["channel"] = "local"
        self.assertTrue(
            Forms(setup(board, options(channel="local"), "notify")).matching(
                action="delivery", channel="off"
            )
        )
        board["automation"]["channel"] = "off"
        (telegram,) = Forms(setup(board, options(), "notify")).matching(
            action="delivery", channel="telegram"
        )
        self.assertEqual(telegram["token"]["type"], "password")
        self.assertIn("required", telegram["chat_id"])


if __name__ == "__main__":
    unittest.main()
