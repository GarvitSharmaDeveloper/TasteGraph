"""Test setup: a small private graph of throwaway users, removed after each test.

Needs Neo4j running (docker compose up -d). Every test user's username starts
with `zzt_`, so the tests never touch the Yelp data or the demo accounts.
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.connection import get_driver, run_write  # noqa: E402
from db.users import register_user  # noqa: E402

PASSWORD = "Secret#123"


@pytest.fixture(scope="session", autouse=True)
def neo4j_available():
    try:
        get_driver()
    except Exception as error:  # pragma: no cover - only when Neo4j is down
        pytest.skip(f"Neo4j is not reachable: {error}")


@pytest.fixture
def prefix():
    """A unique username prefix per test; everything created with it is deleted afterwards."""
    tag = f"zzt_{uuid.uuid4().hex[:6]}_"
    yield tag
    run_write("MATCH (u:User) WHERE u.username STARTS WITH $tag DETACH DELETE u", tag=tag)


@pytest.fixture
def make_user(prefix):
    def make(short_name: str, name: str = "") -> str:
        username = f"{prefix}{short_name}"
        register_user(name or short_name.title(), username, f"{username}@example.com", PASSWORD)
        return username
    return make


@pytest.fixture
def follows():
    """Create FOLLOWS edges directly: follows([(a, b), ...])."""
    def create(pairs):
        run_write(
            """
            UNWIND $pairs AS pair
            MATCH (a:User {username: pair[0]}), (b:User {username: pair[1]})
            CREATE (a)-[:FOLLOWS {source: 'test'}]->(b)
            """,
            pairs=[list(pair) for pair in pairs],
        )
    return create
