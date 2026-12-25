"""Explicit test-only SQLite injection; production has no SQLite environment switch."""

import os

from twiggy_genie.app import create_app
from twiggy_genie.config import Settings
from twiggy_genie.database import Database


def create_test_app():
    database = Database(os.environ["TWIGGY_TEST_DATABASE_URL"], testing=True)
    return create_app(Settings.from_env(), database)
