"""Windows desktop entry. Starting OpenAgent Dashboard never changes sign-in preferences."""

import argparse
import os
import re
import subprocess
import sys
import webbrowser
from pathlib import Path

from board import i18n
from board.lifecycle import api, ensure_running, port


def set_login(enabled):
    if os.name != "nt":
        raise RuntimeError("登入時自動啟用僅適用於 Windows。")
    import winreg

    interpreter = Path(sys.executable).with_name("pythonw.exe")
    cmd = subprocess.list2cmdline([str(interpreter), str(Path(__file__).resolve()), "--background"])
    if enabled and (not interpreter.is_file() or len(cmd) > 260):
        raise RuntimeError("找不到 pythonw.exe 或路徑過長。請檢查安裝資料夾。")
    path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    name = "LS-Labs OpenAgent Dashboard"
    with winreg.CreateKeyEx(
        winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE
    ) as key:
        try:
            previous, kind = winreg.QueryValueEx(key, name)
        except FileNotFoundError:
            if enabled:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, cmd)
            return
        if previous != cmd or kind != winreg.REG_SZ:
            raise RuntimeError("已有另一份 OpenAgent Dashboard 設定登入自啟，請先從原資料夾停用。")
        if not enabled:
            winreg.DeleteValue(key, name)


def say(text):
    return i18n.translate(text, i18n.system())


def main(argv=None):
    parser = argparse.ArgumentParser(description="OpenAgent Dashboard · LS-Labs")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--background", action="store_true", help=say("只啟動背景程序"))
    group.add_argument("--enable-login", action="store_true", help=say("Windows 登入時啟用背景程序"))
    group.add_argument("--disable-login", action="store_true", help=say("取消登入時啟用"))
    args = parser.parse_args(argv)
    if args.enable_login or args.disable_login:
        set_login(args.enable_login)
        if sys.stdout:
            sys.stdout.write(say("已啟用登入自啟。" if args.enable_login else "已取消登入自啟。") + "\n")
        return
    ensure_running()
    if args.background:
        return
    url = api("/api/welcome", {}).get("url", "")
    if not re.fullmatch(rf"http://127\.0\.0\.1:{port()}/welcome/[A-Za-z0-9_-]+", url):
        raise RuntimeError("未取得本機授權頁，請重新啟動 OpenAgent Dashboard。")
    if not webbrowser.open(url):
        raise RuntimeError("瀏覽器未能開啟。請設定預設瀏覽器後重試。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        message = say(str(error))
        if os.name == "nt" and not sys.stderr:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, "OpenAgent Dashboard", 0x10)
        elif sys.stderr:
            sys.stderr.write(f"OpenAgent Dashboard: {message}\n")
        sys.exit(1)
