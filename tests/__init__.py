"""Keep every test offline and independent of this computer's language and time zone."""

import os
import tempfile
from unittest import mock

os.environ.update(TZ="Asia/Taipei", LC_ALL="zh_TW.UTF-8")
# Temporary server profiles must never inherit a real shared key directory.
os.environ.pop("OPEN_AGENT_DASHBOARD_KEY_HOME", None)
# macOS reaches its temporary folder through a link, which file sources refuse on purpose.
tempfile.tempdir = os.path.realpath(tempfile.gettempdir())


def _offline_public_sources():
    from board import connectors, public

    mock.patch.object(public, "_once", side_effect=connectors.ConnectorError("offline in tests")).start()


_offline_public_sources()


def assert_report_get(case, request, timeout, token):
    """Each private GitHub report read must be a bounded, bodyless GET."""
    case.assertGreater(timeout, 0)
    case.assertEqual(request.get_method(), "GET")
    case.assertEqual(request.get_header("Authorization"), "Bearer " + token)
    case.assertIsNone(request.data)


def open_browser(tools):
    """Chromium that reads Traditional Chinese. macOS ignores the --lang switch."""
    path = os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
    browser = tools.chromium.launch(args=["--lang=zh-TW"], executable_path=path, headless=True)
    new_page = browser.new_page
    browser.new_page = lambda **options: new_page(**{"locale": "zh-TW", **options})
    return browser
