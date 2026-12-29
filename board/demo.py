"""Sample records only. No provider calls or real account IDs."""

import math
from datetime import timedelta

DEMO = {
    "title": "品牌營運總覽",
    "goal": "追蹤自然搜尋與網站流量，觀察內容調整後的成效。",
    "sources": [
        {"provider": "gsc", "metrics": ["clicks", "impressions"], "daily_at": "08:00"},
        {"provider": "ga4", "metrics": ["users", "views"], "daily_at": "08:00"},
    ],
}


def demo_rows(provider, now):
    fields = next((source["metrics"] for source in DEMO["sources"] if source["provider"] == provider), None)
    rows = []
    for i in range(28):
        day = now.date() - timedelta(days=28 - i)
        d = day.toordinal()
        base = 938 + 14 * i + 139 * math.sin(d * 0.82) + 96 * math.cos(d * 0.47)
        values = {
            "clicks": round(base),
            "impressions": round(base * 26 + 520 * math.sin(d)),
            "users": round(base * 1.54 + 166 * math.sin(d * 0.75)),
            "views": round(base * 3.4 + 355 * math.cos(d * 0.76)),
        }
        if fields is not None:
            values = {key: values[key] for key in fields}
        rows.append({"day": day.isoformat(), "values": values})
    return rows
