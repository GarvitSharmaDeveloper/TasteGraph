"""Shared Neo4j connection for the TasteGraph app, loader and tests.

Connection settings come from environment variables. A `.env` file in the
project root is read too, so nobody has to export variables by hand:

    NEO4J_URI=bolt://localhost:7687
    NEO4J_USER=neo4j
    NEO4J_PASSWORD=tastegraph123
    NEO4J_DATABASE=neo4j
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List

from neo4j import Driver, GraphDatabase, RoutingControl

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_env_file() -> None:
    """Read KEY=VALUE lines from .env without overriding real env variables."""
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "tastegraph123")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")


@lru_cache(maxsize=1)
def get_driver() -> Driver:
    """Create the driver once per process and check that Neo4j is reachable."""
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    driver.verify_connectivity()
    return driver


def run_read(query: str, **params: Any) -> List[Dict[str, Any]]:
    """Run a read-only query and return each record as a dict."""
    records, _, _ = get_driver().execute_query(
        query, parameters_=params, routing_=RoutingControl.READ, database_=NEO4J_DATABASE
    )
    return [record.data() for record in records]


def run_write(query: str, **params: Any) -> List[Dict[str, Any]]:
    """Run a write query in its own transaction and return each record as a dict."""
    records, _, _ = get_driver().execute_query(
        query, parameters_=params, routing_=RoutingControl.WRITE, database_=NEO4J_DATABASE
    )
    return [record.data() for record in records]


def write_transaction(work: Callable[..., Any], *args: Any) -> Any:
    """Run several statements as one transaction (used when a check and a write must agree)."""
    with get_driver().session(database=NEO4J_DATABASE) as session:
        return session.execute_write(work, *args)
