"""Translate server pages and messages. Traditional Chinese is the source language.

Each file in locales/ maps a source message to one language. {0} marks a value.
Add a language by adding a file and listing it in LANGUAGES and the studio locale.js.
"""

import html
import json
import locale
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

SOURCE = "zh-TW"
LANGUAGES = (SOURCE, "zh-CN", "ja", "en")
COOKIE = "oad_lang"
_HAN = re.compile("[\u3040-\u30ff\u3400-\u9fff]")
_SLOT = re.compile(r"\{\d\}")


def choose(cookie="", accept=""):
    """Prefer the menu choice, then the browser. Programs that send neither get the source."""
    if cookie in LANGUAGES:
        return cookie
    if not accept or accept.strip() == "*":
        return SOURCE
    for name in re.findall(r"[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]+)*", re.sub(r";[^,]*", "", accept)):
        name = name.lower()
        if name.startswith("zh"):
            return SOURCE if re.search("hant|tw|hk|mo", name) else "zh-CN"
        if name[:2] in ("ja", "en"):
            return name[:2]
    return "en"


def system():
    """Language for the command line, from the terminal or the operating system."""
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if (value := os.environ.get(name, "").split(".")[0].replace("_", "-")) not in ("", "C", "POSIX"):
            return choose(accept=value)
    if sys.platform == "win32":
        import ctypes

        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "en")
        return choose(accept=name.replace("_", "-"))
    return SOURCE


@lru_cache(maxsize=len(LANGUAGES))
def _messages(lang):
    file = Path(__file__).with_name("locales") / f"{lang}.json"
    messages = json.loads(file.read_text(encoding="utf-8"))
    patterns = []
    for source, target in messages.items():
        if _SLOT.search(source):
            literal = _SLOT.split(source)
            pattern = "(.+?)".join(map(re.escape, literal))
            patterns.append((sum(map(len, literal)), re.compile(pattern, re.DOTALL), target))
    patterns.sort(key=lambda row: -row[0])
    return messages, [row[1:] for row in patterns]


def _phrase(text, lang):
    messages, patterns = _messages(lang)
    if text in messages:
        return messages[text]
    for pattern, target in patterns:
        if match := pattern.fullmatch(text):
            values = [_value(value, lang) for value in match.groups()]
            return "".join(values[int(p[1])] if _SLOT.fullmatch(p) else p for p in re.split(r"(\{\d\})", target))
    return None


def _list(text, lang):
    return (", " if lang == "en" else "、").join(_value(part, lang) for part in text.split("、"))


def _value(text, lang):
    done = translate(text, lang)
    if done == text and "、" in text:
        done = _list(text, lang)
    messages = _messages(lang)[0]
    head, space, tail = text.rpartition(" ")
    if done == text and space and tail in messages:
        return f"{messages.get(head, head)} {messages[tail]}"
    return _name(text, lang) if done == text else done


def _name(text, lang):
    """Translate built-in names, and a source followed by its metric. Keep the owner's names."""
    messages = _messages(lang)[0]
    source, space, metric = text.rpartition(" ")
    if space and metric in messages and (source in messages or not _HAN.search(source)):
        return f"{messages.get(source, source)} {messages[metric]}"
    if text.startswith("日均") and text[2:] in messages:
        return _phrase(text, lang)
    return messages.get(text, text)


@lru_cache(maxsize=4096)
def translate(text, lang):
    """Return the message in this language. Unknown text, such as a name, stays as written."""
    if lang == SOURCE or lang not in LANGUAGES or not _HAN.search(text):
        return text
    core = text.strip()
    if (done := _phrase(core, lang)) is None and core.startswith("· "):
        core = core[2:]
        done = _phrase(core, lang)
    if done is None and "、" in core and all(part in _messages(lang)[0] for part in core.split("、")):
        done = _list(core, lang)
    if done is None and " · " in core:
        done = " · ".join(_value(part, lang) for part in core.split(" · "))
    if done is None:
        sentences = re.findall(r"[^。]+。?", core)
        if len(sentences) < 2:
            return text
        gap = " " if lang == "en" else ""
        done = gap.join(_phrase(part.strip(), lang) or part.strip() for part in sentences)
    return text.replace(core, done, 1)


_TOKEN = re.compile(r"<!--.*?-->|<(?:script|style|textarea|code)\b.*?</(?:script|style|textarea|code)>|<[^>]*>", re.DOTALL)
_ATTRIBUTE = re.compile(r'\b(placeholder|aria-label|title|alt)="([^"]*)"')


def page(source, lang):
    """Translate visible text in a finished page. Skip code and anything marked data-user."""
    if lang == SOURCE:
        return source

    def text(value):
        return html.escape(translate(html.unescape(value), lang)) if _HAN.search(value) else value

    out, at, skip, depth = [], 0, None, 0
    for match in [*_TOKEN.finditer(source), None]:
        stop = match.start() if match else len(source)
        out.append(source[at:stop] if skip else text(source[at:stop]))
        if not match:
            break
        tag, at = match[0], match.end()
        name = re.match(r"</?([a-z0-9]+)", tag)
        if skip:
            if name and name[1] == skip:
                depth += -1 if tag.startswith("</") else 1
                skip = skip if depth else None
        elif name and " data-user" in tag:
            skip, depth = name[1], 1
        else:
            tag = _ATTRIBUTE.sub(lambda m: f'{m[1]}="{text(m[2])}"', tag)
        out.append(tag)
    return re.sub(r'<html lang="[^"]*"', f'<html lang="{lang}"', "".join(out), count=1)


_SENTENCES = {"error", "last_error", "reason", "headline", "summary", "action", "aggregation", "delivery", "state", "status"}
_NAMES = {"label", "unit", "agent", "source_label"}


def payload(data, lang):
    """Translate generated messages in an API answer. Titles and goals belong to the owner."""
    if lang == SOURCE:
        return data
    if isinstance(data, list):
        return [payload(item, lang) for item in data]
    if not isinstance(data, dict):
        return data
    done = {}
    for key, value in data.items():
        if isinstance(value, str) and key in _SENTENCES:
            value = translate(value, lang)
        elif isinstance(value, str) and key in _NAMES:
            value = _name(value, lang)
        elif key == "warnings" and isinstance(value, list):
            value = [translate(item, lang) if isinstance(item, str) else item for item in value]
        else:
            value = payload(value, lang)
        done[key] = value
    return done
