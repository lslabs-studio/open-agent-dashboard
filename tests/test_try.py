"""The try-it page reads a sheet the way the skill does, and the published copy is up to date."""

import csv
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/dashboard/scripts"))

from oadlib import figures, sheets

ROOT = Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location("try_build", ROOT / "docs" / "try" / "build.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

TODAY = date(2026, 12, 29)
DEC = [date(2026, 12, n) for n in range(15, 29)]


def rows(count, make, start=TODAY):
    return [make(start - timedelta(days=i), i) for i in range(count, 0, -1)]


SHEETS = {
    "plain": [["Date", "Sales", "Refunds"], *rows(30, lambda d, i: [d.isoformat(), str(100 + i * 7 % 13), str(i % 3)])],
    "money and a title above": [["My café", ""], ["日期", "營業額 (NT$)", "體重 (kg)"],
                                *rows(20, lambda d, i: [f"{d.year}/{d.month}/{d.day}", f"NT${1200 + i * 31:,}", str(65 + i / 10)])],
    "closed days": [["Day", "Revenue"], *[r for r in rows(28, lambda d, i: [d.strftime("%d %b %Y"), f"${i * 3.5:.2f}"]) if "7" not in r[0][:2]]],
    "levels": [["Date", "Followers", "Balance"], *rows(25, lambda d, i: [d.isoformat(), str(900 - i * 4), f"({i}.5)"])],
    "level with a gap": [["Date", "Balance"], *[r for r in rows(12, lambda d, i: [d.isoformat(), str(1000 + i)]) if r[1] != "1008"]],
    "day first": [["Date", "Orders"], *rows(25, lambda d, i: [d.strftime("%d/%m/%Y"), str(i)])],
    "several rows a day": [["Date", "Amount", "Price"], *[r for r in rows(20, lambda d, i: [d.isoformat(), str(i), str(i / 4)]) for _ in "ab"]],
    "two days": [["Date", "Sales"], *rows(2, lambda d, i: [d.isoformat(), str(i)])],
    "today only": [["Date", "Sales"], [TODAY.isoformat(), "50"]],
    "old": [["Date", "Sales"], *rows(20, lambda d, i: [d.isoformat(), str(i)], TODAY - timedelta(days=40))],
    "negative money": [["Date", "Net", "Refunds"], *rows(20, lambda d, i: [d.isoformat(), f"${i}.00" if i % 3 else f"-${i}.50", f"($ {i}.25)"])],
    "no year": [["日期", "營業額"], *rows(40, lambda d, i: [f"{d.month}/{d.day}（{'一二三四五六日'[d.weekday()]}）", f"{i * 10}元"])],
    "words": [["Date", "Sales"], *rows(20, lambda d, i: [d.strftime("%a, %b %d"), f"{i} USD"])],
    "weekly": [["Week ending", "Visits", "Conversion"], *[
        [(TODAY - timedelta(days=i * 7 - 5)).isoformat(), str(5000 + i * 37), f"{i / 4}%"]
        for i in range(10, 0, -1)
    ]],
    "monthly": [["Date", "Revenue"], *[[f"2026-{m:02}-01", str(m * 900 % 5000)] for m in range(1, 13)]],
    "crowds": [["Date", "Subscribers", "Stars", "Followers", "Reactions"], *rows(20, lambda d, i: [d.isoformat(), str(5 + i * 7 % 9), str(449 - i), str(900 + i % 2), str(3000 - i)])],
    "names": [["Date", "Order ID", "Billing Zip", "Operating cost", "Order number", "Paid"], *rows(20, lambda d, i: [d.isoformat(), str(7 ** 9 + i), "90210", str(i), str(i), "9.50"])],
    "unreadable": [["Date", "Sales"], *rows(20, lambda d, i: [d.isoformat(), "about 5" if i == 3 else str(i)])],
    "fewer days": [["Date", "Sales"], *[[d.isoformat(), "100"] for i, d in enumerate(DEC) if i not in (8, 10, 12)]],
    "future": [["Date", "Sales"], *rows(20, lambda d, i: [d.isoformat(), str(i)], TODAY + timedelta(days=5))],
}


def european(value, dot=".", comma=","):
    return f"{value:,.2f}".replace(",", "_").replace(".", comma).replace("_", dot)


# Sheets that once gave a wrong number without a warning, with the answer worked out by hand: value, previous, change.
# The same two weeks as people in other places write them.
WORLD = {
    "Taiwan": ("日期", "營業額", lambda d: f"{d.year - 1911}/{d.month}/{d.day}", lambda v: f"NT${v:,.2f}"),
    "Taiwan, from a form": ("時間戳記", "營業額", lambda d: f"{d.year}/{d.month}/{d.day} 下午 3:07:12", lambda v: f"{v:,.2f}"),
    "Japan": ("日付", "売上", lambda d: f"令和8年{d.month}月{d.day}日", lambda v: f"{v:,.2f}円"),
    "China": ("日期", "营业额", lambda d: f"{d.year}年{d.month}月{d.day}日", lambda v: f"¥{v:,.2f}"),
    "Korea": ("날짜", "매출", lambda d: f"{d.year}. {d.month}. {d.day}.", lambda v: f"₩{v:,.2f}"),
    "Korea, short": ("날짜", "매출", lambda d: f"{d.month}월 {d.day}일", lambda v: f"{v:,.2f}원"),
    "Spain": ("Fecha", "Ventas", lambda d: f"{d.day} dic {d.year}", european),
    "Germany": ("Datum", "Umsatz", lambda d: f"Mo, {d.day}. Dez. {d.year}", lambda v: european(v) + " €"),
    "France": ("Date", "Chiffre d'affaires", lambda d: f"{d.day} déc. {d.year}", lambda v: european(v, "\u202f") + " €"),
    "Brazil": ("Data", "Vendas", lambda d: f"{d.day} de dezembro de {d.year}", lambda v: "R$ " + european(v)),
    "Russia": ("Дата", "Выручка", lambda d: f"{d.day} декабря {d.year} г.", lambda v: european(v, "\u00a0") + " ₽"),
    "Poland": ("Data", "Sprzedaż", lambda d: f"{d.day} gru {d.year}", lambda v: european(v, " ") + " zł"),
    "Turkey": ("Tarih", "Satış", lambda d: f"{d.day} Ara {d.year}", lambda v: "₺" + european(v)),
    "Vietnam": ("Ngày", "Doanh thu", lambda d: f"{d.day} thg {d.month}, {d.year}", lambda v: european(v) + " ₫"),
    "Indonesia": ("Tanggal", "Penjualan", lambda d: f"{d.day} Des {d.year}", lambda v: "Rp" + european(v)),
    "Thailand": ("วันที่", "ยอดขาย", lambda d: f"{d.day}/{d.month}/{d.year + 543}", lambda v: f"฿{v:,.2f}"),
    "Egypt": ("التاريخ", "المبيعات", lambda d: "".join(chr(0x660 + int(c)) if c.isdigit() else c for c in f"{d:%d/%m/%Y}"), lambda v: f"{v:,.2f}"),
}
# 1000.5 plus d*37%90 for each day: 22 to 28 December against 15 to 21 December, added up by hand.
WRITTEN = (7268.5, 7345.5, -1.0)
SHEETS.update({f"yen or yuan, {n}": [["日付" if n == "ja" else "日期", h], *[[d.isoformat(), f"¥{1000 + d.day * 37 % 90}"] for d in DEC]] for n, h in (("ja", "売上"), ("zh", "营业额"))})
SHEETS["good or bad"] = [["Date", "Customers", "Custo", "Expenses", "Ventas"], *[[d.isoformat(), *[str(50 + d.day * 37 % 90)] * 4] for d in DEC]]
KNOWN = {
    "date once for two shifts": ([["Date", "Shift", "Sales"], *[r for d in DEC for r in ([d.isoformat(), "Lunch", "$100"], ["", "Dinner", "$300"])]],
                                 (2800, 2800, 0)),
    "total row without a date": ([["Date", "Sales"], *[[d.isoformat(), "10"] for d in DEC], ["", "Total 140"], ["Total", "140"]], (70, 70, 0)),
    "spending now and then": ([["Date", "Spent"], *[[f"2026-12-{n}", f"£{v}"] for n, v in ((15, 9), (16, 10), (17, 10), (18, 10), (19, 10), (20, 10), (21, 10),
                                                                                        (22, 15), (24, 15), (26, 15), (28, 15))]], (60, 69, -13)),
    "list of purchases": ([["Date", "Item", "Price"], *[r for d in DEC for r in ([d.isoformat(), "Tea", "£3"], [d.isoformat(), "Lunch", "£7"])]], (70, 70, 0)),
    "new subscribers": ([["Date", "New subscribers"], *[[d.isoformat(), "3" if d.day == 21 else "2"] for d in DEC]], (14, 15, -6.7)),
    "Indian commas": ([["Date", "Revenue"], *[[d.isoformat(), "₹1,50,000" if d.day > 21 else "₹1,20,000"] for d in DEC]], (1050000, 840000, 25)),
    "two tables": ([["Reach", ""], ["Date", "Primary"], *[[d.isoformat(), "500"] for d in DEC], ["Visits", ""], ["Date", "Primary"],
                    *[[d.isoformat(), "20"] for d in DEC]], (3500, 3500, 0)),
    "header on every page": ([["Date", "Sales"], *[[d.isoformat(), "5"] for d in DEC[:9]], ["Date", "Sales"], *[[d.isoformat(), "5"] for d in DEC[9:]]], (35, 35, 0)),
    "failed payments": ([["Created", "Status", "Amount"], *[r for d in DEC for r in ([d.isoformat(), "Paid", "10"], [d.isoformat(), "Failed", "90"])]], (70, 70, 0)),
    **{f"written in {name}": ([[when, what], *[[day(d), money(1000.5 + d.day * 37 % 90)] for d in DEC]], WRITTEN) for name, (when, what, day, money) in WORLD.items()},
    "dots for thousands": ([["Datum", "Besucher"], *[[f"{d:%d.%m.%Y}", f"1.{100 + d.day * 37 % 90}"] for d in DEC]], (7965, 8042, -1.0)),
    "a day of only failed payments": ([["Created", "Status", "Amount"], *[[d.isoformat(), "Failed" if d.day in (20, 28) else "Paid", "10"] for d in DEC]], (60, 60, 0)),
    "units in the cells": ([["Date", "Weight"], *[[d.isoformat(), "72.4 kg"] for d in DEC]], (72.4, 72.4, 0)),
    "thousands": ([["Date", "Views"], *[[d.isoformat(), "1.2K"] for d in DEC]], (8400, 8400, 0)),
    "weeks across the top": ([["", "12/7", "12/14", "12/21"], ["Visits", "100", "110", "121"], ["Leads", "5", "6", "9"]], (121, 110, 10)),
    "week ranges": ([["Week", "Visits"], ["12/7-12/13", "100"], ["12/14-12/20", "110"], ["12/21-12/27", "121"]], (121, 110, 10)),
    "week numbers": ([["Week", "Visits"], ["2026-W50", "100"], ["2026-W51", "110"], ["2026-W52", "121"]], (121, 110, 10)),
    **{f"dates like {form(DEC[-1])}": ([["Date", "Sales"], *[[form(d), "7"] for d in DEC]], (49, 49, 0)) for form in (
        lambda d: f"{d:%a} {d.month}/{d.day}", lambda d: f"{d.month}/{d.day} ({d:%a})", lambda d: f"{d:%b} {d.day}th",
        lambda d: f"{d:%b} {d.day}, 2026, 2:22 PM", lambda d: f"{d:%A}, {d.day} {d:%B} 2026")},
}
SHEETS.update({name: table for name, (table, _) in KNOWN.items()})


class TryPage(unittest.TestCase):
    def test_try_page_avoids_unverified_host_plan_and_timing_promises(self):
        html = builder.build()
        for promise in ("lslabs-studio.github.io", "paid plan", "free plan", "ten seconds",
                        "十秒", "10秒", "付費方案", "免费方案", "無料プラン"):
            with self.subTest(promise=promise):
                self.assertFalse(promise in html, f"obsolete claim {promise!r}")

    def test_the_published_page_is_current(self):
        self.assertEqual((ROOT / "docs" / "try" / "index.html").read_text(encoding="utf-8"), builder.build(),
                         "run: python docs/try/build.py")

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_the_sentences_to_translate_are_current(self):
        kept = json.loads((ROOT / "skills" / "dashboard" / "assets" / "sentences.json").read_text(encoding="utf-8"))
        self.assertEqual(kept, builder.sentences(), "Run: python docs/try/build.py")

    def test_tabs_win_over_commas(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "sheet.csv"
            file.write_text("Date\tSales\n" + "".join(f"Dec {d.day}, 2026\t$1,234.50\n" for d in DEC), encoding="utf-8")
            self.assertEqual(sheets.read({"file": str(file)}, TODAY)["days"]["c1"]["2026-12-28"], 1234.5)

    def test_a_list_of_videos_is_not_daily_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "sheet.csv"
            file.write_text("Video,Video publish time,Views\n" + "".join(f"v,{d},5\n" for d in DEC), encoding="utf-8")
            with self.assertRaisesRegex(Exception, "by day"):
                sheets.read({"file": str(file)}, TODAY)

    def test_it_cannot_send_anything(self):
        page = builder.build()
        self.assertIn("default-src 'none'", page)
        for way in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "connect-src", " src=\"http"):
            self.assertNotIn(way, page)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_same_answers_as_the_skill(self):
        texts = {}
        for name, table in SHEETS.items():
            out = io.StringIO()
            csv.writer(out).writerows(table)
            texts[name] = out.getvalue()
        script = (f"const WORDS={json.dumps(builder.words())};\n" + (ROOT / "docs" / "try" / "sheet.js").read_text(encoding="utf-8")
                  + f"\nconst S={json.dumps(texts)};console.log(JSON.stringify(Object.fromEntries(Object.entries(S).map("
                  f"([k,t])=>[k,read(table(t),'{TODAY}').map(f=>[f,compare(f.series,f.kind,'{TODAY}',7,f.sparse)])]))))")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "try.cjs"
            path.write_text(script, encoding="utf-8")
            done = subprocess.run(["node", str(path)], capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
            self.assertEqual(done.returncode, 0, done.stderr)
            browser = json.loads(done.stdout)
            shown = {name: {f["label"]: (f["kind"], f["unit"]) for f, _ in browser[name]} for name in texts}
            self.assertEqual(shown["crowds"], {"Subscribers": ("sum", ""), "Stars": ("level", ""), "Followers": ("level", ""), "Reactions": ("level", "")})
            self.assertEqual(shown["names"], {"Operating cost": ("sum", ""), "Paid": ("sum", "")})
            self.assertEqual(shown["negative money"], {"Net": ("sum", "currency:USD"), "Refunds": ("sum", "currency:USD")})
            self.assertEqual(shown["weekly"], {"Visits": ("sum", ""), "Conversion": ("avg", "%")})
            self.assertEqual([browser[n][0][1]["basis"] for n in ("weekly", "monthly", "fewer days")], ["entry", "entry", "perday"])
            self.assertEqual(browser["unreadable"][0][0]["lost"], 1)
            self.assertEqual(browser["level with a gap"][0][1]["before"], "2026-12-20")
            self.assertEqual([f["good"] for f, _ in browser["good or bad"]], ["up", "down", "down", "up"])
            self.assertEqual([shown[f"yen or yuan, {n}"][h][1] for n, h in (("ja", "売上"), ("zh", "营业额"))], ["currency:JPY", "currency:CNY"])
            for name, (_, answer) in KNOWN.items():
                with self.subTest(known=name):
                    result = browser[name][0][1]
                    self.assertEqual((result["value"], result["previous"], result["change"]), answer)
            for name, text in texts.items():
                file = Path(folder) / "sheet.csv"
                file.write_bytes(text.encode("utf-8"))
                skill = sheets.read({"file": str(file)}, TODAY)
                self.assertEqual(len(browser[name]), len(skill["fields"]), name)
                for (field, result), (key, expected) in zip(browser[name], skill["fields"].items(), strict=True):
                    with self.subTest(sheet=name, column=expected["label"]):
                        self.assertEqual({k: field[k] for k in ("label", "kind", "good")}, {k: expected[k] for k in ("label", "kind", "good")})
                        self.assertEqual(field["unit"], expected.get("unit", ""))
                        self.assertEqual(field["series"], skill["days"][key])
                        for part, value in figures.compare(skill["days"][key], field["kind"], TODAY, sparse=expected.get("sparse", False)).items():
                            if isinstance(value, float):
                                self.assertAlmostEqual(result[part], value, delta=0.1001 if part == "change" else 0.001, msg=part)
                            else:
                                self.assertEqual(result[part], value, part)


if __name__ == "__main__":
    unittest.main()
