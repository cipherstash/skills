"""Fixtures that more than one test file uses, as references/testing.md says."""

import sqlite3
from collections.abc import Iterator

import pytest

from practices.security import connect


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    yield conn
    conn.close()
