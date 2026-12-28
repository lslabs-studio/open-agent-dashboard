"""Keep every test offline and independent of this computer's language and time zone."""

import os
from unittest import mock

os.environ.update(TZ="Asia/Taipei", LC_ALL="zh_TW.UTF-8")

from board import connectors, public

mock.patch.object(public, "_once", side_effect=connectors.ConnectorError("offline in tests")).start()
