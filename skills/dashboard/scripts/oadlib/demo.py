"""Finished pages with made-up numbers, always labelled as such."""

import math
from datetime import date, timedelta

from . import figures, page, store

KINDS = ("shop", "creator", "website", "life")
_SETS = {
    "shop": ("My shop", [("Stripe", "Revenue", "sum", "currency:USD", "up", 412, .003, .22, .16), ("Spreadsheet", "Café sales", "sum", "currency:USD", "up", 268, -.001, .3, -.04),
                         ("Google Search Console", "Clicks from Google", "sum", "", "up", 96, .004, .2, .2)],
             ("Best sellers", [("Oat soap", 1240), ("Lavender bar", 985), ("Gift box", 760), ("Shampoo bar", 512)])),
    "creator": ("My channel", [("YouTube", "New views", "sum", "", "up", 5200, .004, .35, .28), ("YouTube totals", "Subscribers", "level", "", "up", 8120, .0021, 0, 0),
                               ("Gumroad", "Revenue", "sum", "currency:USD", "up", 64, -.002, .5, -.08)],
                ("Newest videos by views", [("I tried 5 cheap microphones", 48210), ("My desk, one year later", 31940), ("Editing on a phone", 22705), ("Q&A", 9120)])),
    "website": ("example.com", [("Google Analytics", "Daily active users", "avg", "", "up", 830, .002, .18, .07), ("Google Search Console", "Clicks from Google", "sum", "", "up", 310, -.001, .15, -.14),
                                ("Website check", "Time to answer", "avg", "ms", "down", 420, 0, .12, .02)], None),
    "life": ("My life in numbers", [("Spreadsheet", "Weight", "level", "kg", "down", 74.6, -.0006, .004, 0), ("Spreadsheet", "Spending", "sum", "currency:USD", "down", 46, -.001, .6, -.18),
                                    ("My AI usage", "Messages I sent", "sum", "", "none", 34, .003, .5, .3)], None),
}


def build(kind, lang, look="today"):
    today = date.today()
    title, metrics, ranking = _SETS[kind]
    cards, sources = [], []
    for index, (source, name, form, unit, good, base, slope, swing, push) in enumerate(metrics):
        series = {}
        for i in range(60):
            day = today - timedelta(days=60 - i)
            wave = math.sin(i * 2 * math.pi / 7 + index) * .5 + math.sin(i * 1.7 + index * 3) * .3 + math.cos(i * .61) * .2
            value = base * (1 + slope * i) * (1 + swing * wave) * (1 + push if form != "level" and i >= 53 else 1)
            series[day.isoformat()] = round(value, 1) if base < 100 and form == "level" else round(value)
        card = figures.compare(series, form, today)
        card.update(name=page.word(name, lang), source=page.word(source, lang), about="", kind=form, good=good, unit=unit, points=sorted(series.items()),
                    id=f"example-{index}.m", at=None, error=None, provider="example", shared_name=False, alert=False)
        cards.append(card)
        sources.append({"id": f"example-{index}", "source": "example", "name": page.word(source, lang), "metrics": ["m"]})
    board = {"title": page.word(title, lang), "slug": store.slug("example " + kind), "lang": lang, "look": look, "window": 7, "sources": sources, "question": ""}
    lists = [{"title": page.word(ranking[0], lang), "unit": "currency:USD" if kind == "shop" else "", "items": ranking[1], "source": ""}] if ranking else []
    return page.render(board, cards, lists, example=True)
