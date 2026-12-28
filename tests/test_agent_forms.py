"""Owner-only personal Agent choices. No real mail, platform call or URI handler."""

import unittest
from html.parser import HTMLParser

from tests.test_onboarding import Forms, example, options, setup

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


def page(available, board=None, step="a", via="agent", **personal):
    """Open the personal agent route. The first offered brand serves source "a"."""
    brands = {"a": next(iter(available))} if available else {}
    opts = options(personal={"available": available, "brands": brands, **personal})
    return setup(board or example(), opts, step, via)


class AgentFormsTest(unittest.TestCase):
    def check_consent(self, fields, key):
        self.assertEqual(fields[key]["type"], "checkbox")
        self.assertEqual(fields[key]["value"], "yes")
        self.assertIn("required", fields[key])
        self.assertNotIn("checked", fields[key])

    def test_other_agents_stay_collapsed_behind_the_usual_choices(self):
        html = page({"Muse": ["Instagram"]}, via=None)
        values = [radio["value"] for radio in Forms(html).radios]
        self.assertEqual(values[:2], ["agent", "csv"])
        drawer = html.index("<summary>其他 Agent 或程式</summary>")
        self.assertLess(html.index('value="csv"'), drawer)
        self.assertLess(drawer, html.index('value="local"'))
        checked = [radio["value"] for radio in Forms(html).radios if "checked" in radio]
        self.assertEqual(checked, ["agent"])

    def test_prefer_oauth_before_permission_to_contact_agent(self):
        html = page(
            {"Muse": ["Instagram", "Threads"], "unused": ["<img>"]}, gmail_ready=True
        )
        forms = Forms(html)
        (oauth,) = forms.matching(action="gmail")
        self.assertEqual(set(oauth), {"action"})
        self.assertIn(MUSE, forms.links)
        self.assertNotIn(DOTS, forms.links)
        self.assertIn("整個信箱", html)
        self.assertLess(html.index('value="gmail"'), html.index('value="gmail_app"'))
        self.assertFalse(forms.matching(action="google_client"))
        self.assertFalse(forms.matching(action="mail_agent"))
        self.assertFalse(forms.matching(action="forget_gmail"))

    def test_gmail_comes_before_the_agent_address(self):
        html = page({"Muse": ["Instagram"]})
        self.assertIn("先連結你的 Gmail（1／2）", html)
        self.assertNotIn('name="recipient"', html)
        self.assertEqual(html.count('form="main"'), 1)
        self.assertTrue(Forms(html).matching(action="google_client"))
        linked = page({"Muse": ["Instagram"]}, mailbox=OWNER)
        self.assertIn("授權寄信給 Muse（2／2）", linked)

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
        for brand, help_url, other in (("Muse", MUSE, DOTS), ("Dots", DOTS, MUSE)):
            html = page({brand: ["Instagram", "<img>"]}, mailbox=OWNER)
            forms = Forms(html)
            self.assertIn(OWNER["address"], html)
            self.assertNotIn(OWNER["token"], html)
            self.assertFalse(
                forms.matching(action="gmail") or forms.matching(action="gmail_app")
            )
            self.assertIn(help_url, forms.links)
            self.assertNotIn(other, forms.links)
            (contact,) = forms.matching(action="mail_agent", brand=brand)
            self.assertEqual(
                set(contact), {"action", "brand", "recipient", "allow_cost"}
            )
            self.assertEqual(contact["recipient"]["type"], "email")
            self.assertIn("required", contact["recipient"])
            self.check_consent(contact, "allow_cost")

    def test_disconnecting_gmail_names_the_effect_and_needs_consent(self):
        for html in (
            page({"Muse": ["Instagram"]}, step="done", mailbox=OWNER),
            page({"Muse": ["Instagram"]}, mailbox=dict(OWNER, mode="broken")),
        ):
            (disconnect,) = Forms(html).matching(action="forget_gmail")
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
        html = page({}, step="done", grok=[item])
        forms = Forms(html)
        self.assertFalse(forms.matching(action="grok"))
        self.assertIn("不會停止原平台的排程", html)
        self.assertNotIn("secret", VisibleText(html).text)
        self.assertEqual(
            [x for x in forms.links if x.startswith("grokbot:")],
            [url for _, url in links],
        )
        self.assertNotIn("http-equiv", html)
        self.assertNotIn(
            "grokbot:", page({}, step="done", grok=[{**item, "link": "", "buttons": []}])
        )
        self.assertIn(
            links[0][1], Forms(page({}, step="done", grok=[{**item, "buttons": []}])).links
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
        offer = {"Grok Bot": ["Threads"]}
        html = page(offer, grok=[prior, current])
        self.assertEqual(len(Forms(html).matching(action="grok")), 2)
        self.assertIn("Threads", VisibleText(html).text)
        html = page(offer, step="done", grok=[prior, current])
        forms = Forms(html)
        self.assertIn(BASE + "stop", forms.links)
        self.assertIn(BASE + "setup", forms.links)
        # Removing the local link must still show how to stop the original routine.
        removed = page(offer, via=None, grok=[dict(prior, id="a")])
        self.assertIn(BASE + "stop", Forms(removed).links)

    def test_grok_connection_continues_in_the_original_app(self):
        board = example(status="pending")
        board["automation"]["roles"][0]["bound"] = True
        item = {"id": "a", "label": "X", "link": BASE + "go", "buttons": []}
        html = page({}, board, via=None, grok=[item])
        dock = html[html.index('class="dock"'):]
        self.assertIn(BASE + "go", dock)
        self.assertIn("繼續下一步", html)
        # Linking the folder is not success. Only the first delivered file is.
        done = page({}, board, step="done", grok=[item])
        self.assertIn("還差在 Grok Bot 送出", done)
        self.assertNotIn("設定完成", done)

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
                links = Forms(page({}, step="done", grok=[item])).links
                self.assertTrue(all(link.startswith("/") for link in links), links)

    def test_demo_and_missing_brands_never_prompt(self):
        for payload in (
            page({"X": ["X"]}, gmail_ready=True),
            page({}, gmail_ready=True),
        ):
            self.assertFalse(Forms(payload).matching(action="gmail_app"))
            self.assertFalse(Forms(payload).matching(action="mail_agent"))
            self.assertNotIn("請 X 每天回報", payload)
