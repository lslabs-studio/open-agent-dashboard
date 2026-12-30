"""OpenAgent Dashboard local commands. Agents connect via mcp_bridge.py."""

import argparse
import json
import re
import sys
import webbrowser
from pathlib import Path

from board.i18n import system, translate
from board.layouts import VIEWS
from board.lifecycle import ROOT, api, ensure_running, healthy, serve


def tr(text):
    return translate(text, system())


def print_json(data):
    sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def _identifier(value):
    if not re.fullmatch("[0-9a-f]{24}", value):
        raise argparse.ArgumentTypeError(tr("需要看板或來源 ID"))
    return value


def _drop(value):
    if value == "none":
        return None
    pct = float(value)
    if not 0 < pct <= 100:
        raise argparse.ArgumentTypeError(tr("跌幅百分比需大於 0 且不超過 100"))
    return pct


def _layout_options(args, parser):
    ids = getattr(args, "templates", None)
    view = getattr(args, "view", None)
    if ids is None and view is None:
        return
    if ids is not None:
        del args.templates
    if view is not None:
        del args.view
    if ids is not None and ids.strip() == "auto":
        if view:
            parser.error(tr("指定整頁版面時，請省略 --templates auto。"))
        args.layout = "auto"
        return
    args.layout = {"view": view} if view else {}
    if ids is not None:
        args.layout["templates"] = [key.strip() for key in ids.split(",")]


def _arguments():
    parser = argparse.ArgumentParser(description="OpenAgent Dashboard · LS-Labs")
    parser.add_argument("--no-browser", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("propose", "預覽分工"), ("automate", "建立自動看板")):
        request = commands.add_parser(name, help=tr(help_text))
        request.add_argument("goal", help=tr("一句話描述需求，例如「每天八點看搜尋點擊和 IG」"))
        request.add_argument("--timezone", help=tr("例如 Asia/Taipei"))
        request.add_argument("--templates", help=tr("依順序輸入模板代號，以逗號分隔，或用 auto"))
        request.add_argument("--view", choices=VIEWS, help=tr("整頁版面"))
    for name, label in (("open", "開啟看板"), ("demo", "查看一般示範"),
                        ("sample", "查看跨 Agent 示範"), ("welcome", "開啟連線與授權頁")):
        commands.add_parser(name, help=tr(label))
    for name in ("start", "serve", "status", "stop", "config", "list"):
        commands.add_parser(name)
    commands.add_parser("create").add_argument("id", help=tr("看板 JSON 檔案"))
    for name in ("read", "recipe", "refresh", "setup", "pause", "resume", "connect", "unbind"):
        commands.add_parser(name).add_argument("id", type=_identifier)
    submit = commands.add_parser("submit")
    submit.add_argument("id", type=_identifier)
    submit.add_argument("file", help=tr("回報 JSON 檔案"))
    revise = commands.add_parser("revise", help=tr("修改時間、比較期間或通知"), argument_default=argparse.SUPPRESS)
    revise.add_argument("id", type=_identifier)
    revise.add_argument("--add-goal", help=tr("在同一張看板追加其他平台，例如「再幫我追蹤 X 的瀏覽數」"))
    revise.add_argument("--daily-at", metavar="HH:MM")
    revise.add_argument("--weekday", choices=["daily", *"0123456"], help=tr("週一是 0，daily 改回每天"))
    revise.add_argument("--drop-pct", type=_drop, help=tr("20 表示跌幅 20%%，none 取消門檻"))
    revise.add_argument("--window-days", type=int)
    revise.add_argument("--templates", help=tr("模板代號以逗號分隔，auto 恢復自動選擇"))
    revise.add_argument("--view", choices=VIEWS, help=tr("整頁版面"))
    revise.add_argument("--notify", action=argparse.BooleanOptionalAction)
    for command in commands.choices.values():
        command.add_argument("--no-browser", action="store_true", default=argparse.SUPPRESS)
    args = parser.parse_args()
    _layout_options(args, parser)
    if args.command in ("propose", "automate") and not args.goal.strip():
        parser.error(tr("請說明想追蹤的項目"))
    if args.command == "revise":
        changes = {k: v for k, v in vars(args).items() if k not in ("id", "command", "no_browser")}
        if not changes:
            parser.error(tr("請指定要調整的設定"))
        if "weekday" in changes:
            changes["weekday"] = None if args.weekday == "daily" else int(args.weekday)
        args.changes = changes
    return args


def _request(a):
    """Issue one data command and return its JSON response."""
    cmd = a.command
    if cmd == "list":
        return api("/api/boards")
    if cmd in ("propose", "automate"):
        body = {"goal": a.goal}
        if hasattr(a, "layout"):
            body["layout"] = a.layout
        if a.timezone is not None:
            body["timezone"] = a.timezone
        return api("/api/" + cmd, body)
    if cmd == "create":
        return api("/api/boards", json.loads(Path(a.id).read_text(encoding="utf-8-sig")))
    if cmd in ("connect", "unbind", "submit"):
        action = "reports" if cmd == "submit" else cmd
        body = json.loads(Path(a.file).read_text(encoding="utf-8-sig")) if cmd == "submit" else {}
        return api(f"/api/sources/{a.id}/{action}", body)
    path = f"/api/boards/{a.id}" + ("" if cmd == "read" else "/" + cmd)
    payload = None if cmd in ("read", "recipe") else getattr(a, "changes", {})
    return api(path, payload)


def main():
    args = _arguments()
    cmd = args.command
    if cmd == "serve":
        serve()
    elif cmd == "config":
        bridge = {"command": sys.executable, "args": [str(ROOT / "mcp_bridge.py")]}
        print_json({"mcpServers": {"open-agent-dashboard": bridge}})
    elif cmd == "status":
        sys.stdout.write("Running\n" if healthy() else "Stopped\n")
    elif cmd == "stop":
        if healthy():
            api("/api/stop", {})
        sys.stdout.write("Stopped\n")
    else:
        ensure_running()
        if cmd == "start":
            sys.stdout.write("OpenAgent Dashboard running\n")
        elif cmd in ("open", "demo", "welcome", "sample"):
            link = api("/api/" + cmd, {})["url"]
            if args.no_browser or not webbrowser.open(link):
                sys.stdout.write(link + "\n")
        else:
            print_json(_request(args))


def cli():
    # Windows may default to a legacy code page when output is piped to a host.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, ValueError, RuntimeError) as e:
        sys.stderr.write(f"OpenAgent Dashboard {tr(str(e))}\n")
        sys.exit(1)


if __name__ == "__main__":
    cli()
