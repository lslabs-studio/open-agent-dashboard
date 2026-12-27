"""Owner-only personal Agent choices. No real mail, platform call or URI handler."""

import unittest
from html.parser import HTMLParser

from board import onboarding
from tests.test_onboarding import ACTION, Forms, example, options

BASE = "grokbot://app/v1/prompt?text="
MUSE = "https://www.meta.com/help/superintelligence/1149305437517250/"
DOTS = "https://help.openai.com/en/articles/20001732-set-up-and-use-your-dots-email"
OWNER = {"address": "owner@example.org", "mode": "oauth", "token": "must-not-appear"}


class VisibleText(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.text = ""
        self.feed(html)

    def handle_data(self, data):
        self.text += data


def page(available, board=None, **personal):
    opts = options(personal={"available": available, **personal})
    return onboarding.setup(ACTION, board or example(), opts)


class AgentFormsTest(unittest.TestCase):
    def check_consent(self, fields, key):
        self.assertEqual(fields[key]["type"], "checkbox")
        self.assertEqual(fields[key]["value"], "yes")
        self.assertIn("required", fields[key])
        self.assertNotIn("checked", fields[key])

    def test_other_routes_are_collapsed_only_before_initial_personal_setup(self):
        drawer = "<details><summary>其他連線方式</summary>"
        self.assertIn(drawer, page({"Muse": ["Instagram"]}))
        self.assertNotIn(drawer, page({"Dots": ["GA4"]}, example("ga4", "ga4")))
        self.assertNotIn(drawer, page({}, example(status="pending")))
        offer = options(reusable=1, personal={"available": {"Muse": ["Instagram"]}})
        self.assertNotIn(drawer, onboarding.setup(ACTION, example(), offer))

    def test_prefer_oauth_before_permission_to_contact_agent(self):
        html = page(
            {"Muse": ["Instagram", "Threads"], "unused": ["<img>"]}, gmail_ready=True
        )
        forms = Forms(html)
        (oauth,) = forms.matching(action="gmail")
        self.assertEqual(set(oauth), {"action"})
        self.assertIn(MUSE, forms.links)
        self.assertNotIn(DOTS, forms.links)
        self.assertNotIn("連結 Dots", html)
        self.assertLess(html.index("連結 Muse"), html.index("連結我的 Agent"))
        self.assertLess(html.index('value="gmail"'), html.index('value="gmail_app"'))
        self.assertFalse(forms.matching(action="mail_agent"))
        self.assertFalse(forms.matching(action="forget_gmail"))

    def test_app_password_is_optional_and_requires_broad_permission_disclosure(self):
        html = page({"Dots": ["GA4"]}, gmail_ready=False)
        forms = Forms(html)
        self.assertFalse(forms.matching(action="gmail"))
        (fallback,) = forms.matching(action="gmail_app")
        self.assertEqual(
            set(fallback), {"action", "address", "app_password", "confirm"}
        )
        self.assertEqual(fallback["address"]["type"], "email")
        self.assertEqual(fallback["app_password"]["type"], "password")
        self.assertNotIn("value", fallback["app_password"])
        self.assertIn("pattern", fallback["app_password"])
        self.assertIn("16", html)
        self.assertIn("權限", html)
        self.check_consent(fallback, "confirm")

    def test_authorize_each_brand_only_after_gmail_is_connected(self):
        board = example()
        board["automation"]["roles"][0].update(agent="Dots")
        html = page(
            {"Muse": ["Instagram"], "Dots": ["GA4", "<img>"]}, board, mailbox=OWNER
        )
        forms = Forms(html)
        self.assertIn(OWNER["address"], html)
        self.assertNotIn(OWNER["token"], html)
        self.assertLess(html.index("連結 Dots"), html.index("連結 Muse"))
        self.assertFalse(
            forms.matching(action="gmail") or forms.matching(action="gmail_app")
        )
        for brand, help_url in (("Muse", MUSE), ("Dots", DOTS)):
            self.assertIn(help_url, forms.links)
            (contact,) = forms.matching(action="mail_agent", brand=brand)
            self.assertEqual(
                set(contact), {"action", "brand", "recipient", "allow_cost"}
            )
            self.assertEqual(contact["recipient"]["type"], "email")
            self.assertIn("required", contact["recipient"])
            self.check_consent(contact, "allow_cost")
        (disconnect,) = forms.matching(action="forget_gmail")
        self.assertEqual(set(disconnect), {"action", "confirm"})
        self.check_consent(disconnect, "confirm")
        self.assertIn("所有", html)

    def test_only_first_grok_target_and_independent_storage_choices(self):
        html = page({"Grok Bot": ["X · @brand", "other-target"]})
        self.assertIn("X · @brand", html)
        self.assertNotIn("other-target", html)
        self.assertNotIn("grokbot:", html)
        forms = Forms(html)
        self.assertFalse(
            forms.matching(action="gmail") or forms.matching(action="gmail_app")
        )
        self.assertFalse(any(link.startswith("https:") for link in forms.links))
        folder, repo = forms.matching(action="grok")
        self.assertEqual(set(folder), {"action", "folder", "allow_cost"})
        self.assertEqual(set(repo), {"action", "repo", "read_token", "allow_cost"})
        self.assertEqual(repo["read_token"]["type"], "password")
        self.assertNotIn("value", repo["read_token"])
        for form in (folder, repo):
            self.check_consent(form, "allow_cost")

    def test_grok_controls_are_explicit_safe_app_links(self):
        links = [
            (command, BASE + "secret%20" + command)
            for command in ("setup", "pause", "resume", "stop")
        ]
        item = {"id": "a", "label": "X <img>", "link": links[0][1], "buttons": links}
        html = page({}, grok=[item])
        forms = Forms(html)
        self.assertFalse(forms.matching(action="grok"))
        self.assertNotIn("secret", VisibleText(html).text)
        self.assertEqual(
            [x for x in forms.links if x.startswith("grokbot:")],
            [url for _, url in links],
        )
        self.assertNotIn("http-equiv", html)
        self.assertNotIn(
            "grokbot:", page({}, grok=[{**item, "link": "", "buttons": []}])
        )
        self.assertIn(
            links[0][1], Forms(page({}, grok=[{**item, "buttons": []}])).links
        )

    def test_grok_old_and_current_controls_do_not_block_another_connection(self):
        prior = {
            "id": "x1",
            "label": "X",
            "link": None,
            "buttons": [("停止", BASE + "stop")],
        }
        current = {
            "id": "ig",
            "label": "Instagram",
            "link": BASE + "setup",
            "buttons": [],
        }
        html = page({"Grok Bot": ["Threads"]}, grok=[prior, current])
        forms = Forms(html)
        self.assertEqual(len(forms.matching(action="grok")), 2)
        self.assertIn(BASE + "stop", forms.links)
        self.assertIn(BASE + "setup", forms.links)
        self.assertIn("Threads", VisibleText(html).text)

    def test_reject_extra_parameters_and_unknown_schemes(self):
        for value in (
            "javascript:bad",
            "https://example.org/",
            BASE,
            BASE + "ok&next=other",
            BASE + "s#frag",
            BASE + 'x" onclick="bad',
            BASE + "%zz",
            "grokbot://app.other/v1/prompt?text=x",
        ):
            with self.subTest(value=value):
                item = {
                    "id": "a",
                    "label": "X",
                    "link": value,
                    "buttons": [("stop", value)],
                }
                self.assertEqual(Forms(page({}, grok=[item])).links, ["/enter/example"])

    def test_demo_and_missing_brands_never_prompt(self):
        for payload in (
            page({"X": ["X"]}, gmail_ready=True),
            page({"Dots": ["GA4"]}, dict(example(), demo=True), mailbox=OWNER),
        ):
            self.assertFalse(Forms(payload).matching(action="gmail_app"))
            self.assertFalse(Forms(payload).matching(action="mail_agent"))
            self.assertNotIn(OWNER["address"], payload)
