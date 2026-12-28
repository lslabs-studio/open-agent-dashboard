"""Parts of the setup pages that adjust a finished dashboard or explain a source."""

from html import escape

from .onboarding import _consent, _drawer, _form, _input

DELAY = {
    "gsc": "Google 搜尋的數字約三天後才會定案，所以最近三天會是空的。",
    "ga4": "網站數字更新到昨天。Google 之後仍可能小幅修正。",
}


def example(role):
    """A header and one row that this source accepts as they are."""
    samples = {"ctr": "3.2", "position": "8.4"}
    row = [samples.get(key, str(120 - 25 * i)) for i, key in enumerate(role["metrics"])]
    return "date," + ",".join(role["metrics"]) + "<br>2026-01-31," + ",".join(row)


def schedule(action, automation):
    day = automation.get("weekday")
    current = "daily" if day is None else str(day)
    names = [("daily", "每天"), *((str(i), "每週" + name) for i, name in enumerate("一二三四五六日"))]
    choices = "".join(
        f'<option value="{value}"{" selected" if value == current else ""}>{name}</option>' for value, name in names
    )
    fields = (
        f'<label>更新頻率<select name="weekday">{choices}</select></label>'
        f'<label>時間<input type="time" name="daily_at" value="{automation["daily_at"]}" required></label>'
    )
    return _drawer("更改更新時間", _form(action, "儲存更新時間", fields, action="schedule"))


def rename(action, title):
    form = _form(action, "儲存名稱", _input("title", "看板名稱"), action="rename")
    return (
        f'<article><div class="row"><div><h3>名稱</h3><p data-user>{escape(title)}</p></div></div>'
        + _drawer("更改名稱", form)
        + "</article>"
    )


def delete(action):
    warning = (
        "<p>會刪除這張看板、所有歷史數字和儲存在這台電腦的連線，無法復原。"
        "如果 Muse、Dots 或 Grok Bot 有自己的排程，請另外到原平台停止。</p>"
    )
    agreed = _consent("confirm", "我了解刪除後無法復原。")
    form = _form(action, "永久刪除這張看板", warning + agreed, "danger", action="delete")
    return "<article>" + _drawer("刪除看板", form) + "</article>"
