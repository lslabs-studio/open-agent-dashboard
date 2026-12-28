"""Check what visitors can submit before testing the real consent endpoints."""

import unittest
from html.parser import HTMLParser

from board import onboarding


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
            assert self.fields is None and data["method"].lower() == "post"
            assert data["action"] == "/start?key=1&single=2"
            self.fields = {}
            self.forms.append(self.fields)
        if tag in ("input", "button", "select", "textarea") and "name" in data:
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


class OnboardingTest(unittest.TestCase):
    def test_welcome_and_setup_identify_the_same_app(self):
        for html in (onboarding.welcome(ACTION, []), onboarding.setup(ACTION, example(), options())):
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

    def test_provider_fields_and_explicit_approval(self):
        forms = Forms(onboarding.setup(ACTION, example(), options()))
        expected = {
            "local": {"url", "token", "multi"},
            "csv": {"path"},
            "hermes": {"url", "token", "allow_cost"},
            "perplexity": {"allow_cost"},
            "github_report": {"name", "repo", "read_token"},
        }
        for provider, fields in expected.items():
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
        forms = Forms(onboarding.setup(ACTION, example(), opts))
        self.assertEqual(len(forms.matching(action="bind")), 1)
        self.assertTrue(forms.matching(action="bind", provider="csv"))
        self.assertFalse(forms.matching(channel="telegram"))
        self.assertFalse(forms.matching(action="pair"))

    def test_one_agent_can_pair_without_manual_assignment(self):
        board = example()
        forms = Forms(onboarding.setup(ACTION, board, options(reusable=2)))
        (pair,) = forms.matching(action="pair")
        self.assertEqual(set(pair), {"action", "url", "token"})
        self.assertEqual(pair["url"]["type"], "url")
        self.assertEqual(pair["token"]["type"], "password")
        for key in ("url", "token"):
            self.assertIn("required", pair[key])
        (reuse,) = forms.matching(action="reuse")
        self.assertEqual(set(reuse), {"action"})
        self.assertFalse(
            Forms(onboarding.setup(ACTION, board, options())).matching(action="reuse")
        )
        board["automation"]["roles"][0]["bound"] = True
        self.assertFalse(
            Forms(onboarding.setup(ACTION, board, options())).matching(action="pair")
        )

    def test_respect_named_agent_and_notifications(self):
        board = example()
        board["automation"]["roles"][0]["preferred"] = "OpenClaw<img>"
        board["automation"]["notify"] = False
        config = options(native={"a": "/connect/inbox"})
        forms = Forms(onboarding.setup(ACTION, board, config))
        self.assertNotIn("/connect/inbox", forms.links)
        self.assertFalse(forms.matching(action="delivery"))
        self.assertFalse(
            forms.matching(provider="csv") or forms.matching(provider="hermes")
        )
        self.assertTrue(forms.matching(provider="github_report"))
        config["channel"] = "telegram"
        forms = Forms(onboarding.setup(ACTION, board, config))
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
                onboarding.setup(ACTION, example(), options(url=url))
        page = onboarding.setup(
            ACTION, example(), options(native={"a": "http://127.0.0.1:8765/connect/a"})
        )
        self.assertIn("http://127.0.0.1:8765/connect/a", Forms(page).links)

    def test_google_native_and_no_auth_for_public_github(self):
        config = options(native={"a": "/connect/google"})
        board = example("ga4", "ga4")
        self.assertNotIn(
            "/connect/google", Forms(onboarding.setup(ACTION, board, config)).links
        )
        config["google_ready"] = True
        self.assertIn(
            "/connect/google", Forms(onboarding.setup(ACTION, board, config)).links
        )
        public = example("github", "github", "pending")
        forms = Forms(onboarding.setup(ACTION, public, options()))
        self.assertFalse(
            forms.matching(action="bind") or forms.matching(action="unbind")
        )

    def test_bound_source_and_delivery(self):
        board = example(status="ok")
        board["automation"].update(paused=True, warnings=["<script>warning</script>"])
        board["automation"]["roles"][0]["reason"] = "<img>"
        forms = Forms(onboarding.setup(ACTION, board, options(channel="local")))
        self.assertTrue(forms.matching(action="resume"))
        self.assertFalse(forms.matching(action="pause"))
        self.assertTrue(forms.matching(action="unbind", source_id="a"))
        self.assertTrue(forms.matching(action="delivery", channel="off"))
        (telegram,) = forms.matching(action="delivery", channel="telegram")
        self.assertEqual(telegram["token"]["type"], "password")
        self.assertIn("required", telegram["chat_id"])
        self.assertIn("/enter/example", forms.links)
