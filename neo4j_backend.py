from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

import streamlit as st
from neo4j import GraphDatabase
from neo4j.exceptions import ConstraintError

PASSWORD_ITERATIONS = 600_000
PASSWORD_ALGORITHM = "sha256"


class Neo4jConfigurationError(RuntimeError):
    """Raised when the app has no usable Neo4j connection settings."""


def _settings() -> dict[str, str]:
    try:
        secret_section = st.secrets.get("neo4j", {})
    except Exception:
        secret_section = {}

    def read_value(key: str, environment_name: str, default: str = "") -> str:
        return str(secret_section.get(key) or os.getenv(environment_name) or default).strip()

    config = {
        "uri": read_value("uri", "NEO4J_URI"),
        "username": read_value("username", "NEO4J_USERNAME"),
        "password": read_value("password", "NEO4J_PASSWORD"),
        "database": read_value("database", "NEO4J_DATABASE", "neo4j"),
    }
    missing = [key for key in ("uri", "username", "password") if not config[key]]
    if missing:
        raise Neo4jConfigurationError(
            "Neo4j is not configured. Add uri, username, and password to .streamlit/secrets.toml."
        )
    return config


@st.cache_resource(show_spinner=False)
def get_driver():
    config = _settings()
    driver = GraphDatabase.driver(config["uri"], auth=(config["username"], config["password"]))
    try:
        driver.verify_connectivity()
    except Exception:
        driver.close()
        raise
    return driver


def get_database_name() -> str:
    return _settings()["database"]


def initialize_graph(driver, database: str) -> None:
    constraints = (
        "CREATE CONSTRAINT tastegraph_dataset_id IF NOT EXISTS FOR (u:User) REQUIRE u.dataset_user_id IS UNIQUE",
        "CREATE CONSTRAINT tastegraph_username IF NOT EXISTS FOR (u:User) REQUIRE u.username_norm IS UNIQUE",
        "CREATE CONSTRAINT tastegraph_email IF NOT EXISTS FOR (u:User) REQUIRE u.email_norm IS UNIQUE",
        "CREATE CONSTRAINT tastegraph_config_key IF NOT EXISTS FOR (c:TasteGraphConfig) REQUIRE c.key IS UNIQUE",
    )
    with driver.session(database=database) as session:
        for statement in constraints:
            session.run(statement).consume()


def seed_cleaned_users(driver, database: str, dataset_path: Path, batch_size: int = 500) -> int:
    with driver.session(database=database) as session:
        seeded = session.run(
            "MATCH (c:TasteGraphConfig {key: $key}) RETURN c.key AS key LIMIT 1",
            key="cleaned_users_v1",
        ).single()
    if seeded:
        return 0
    if not dataset_path.exists():
        raise FileNotFoundError(f"Cleaned user dataset was not found at {dataset_path}")

    records: list[dict] = []
    with dataset_path.open("r", encoding="utf-8") as dataset_file:
        for line in dataset_file:
            if not line.strip():
                continue
            source_user = json.loads(line)
            user_id = str(source_user.get("user_id") or "").strip()
            username = str(source_user.get("username") or "").strip()
            if not user_id or not username:
                continue
            record = {
                "dataset_user_id": user_id,
                "username": username,
                "username_norm": username.casefold(),
                "name": str(source_user.get("name") or username).strip(),
                "bio": str(source_user.get("bio") or "").strip(),
                "source": str(source_user.get("source") or "cleaned_users.jsonl"),
            }
            yelping_since = source_user.get("yelping_since")
            if yelping_since:
                record["yelping_since"] = str(yelping_since)
            for key in ("yelp_review_count", "yelp_fans"):
                value = source_user.get(key)
                if isinstance(value, (int, float)):
                    record[key] = value
            records.append(record)

    with driver.session(database=database) as session:
        for start in range(0, len(records), batch_size):
            batch = records[start : start + batch_size]
            session.run(
                """
                UNWIND $users AS row
                MERGE (u:User {dataset_user_id: row.dataset_user_id})
                ON CREATE SET u += row
                """,
                users=batch,
            ).consume()
        session.run(
            """
            MERGE (c:TasteGraphConfig {key: $key})
            SET c.imported_count = $count, c.imported_at = datetime()
            """,
            key="cleaned_users_v1",
            count=len(records),
        ).consume()
    return len(records)


def _normalize_name(value: str) -> str:
    return " ".join(value.casefold().split())


def _password_hash(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        PASSWORD_ALGORITHM,
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )
    return salt.hex(), digest.hex()


def verify_password(password: str, account: dict) -> bool:
    salt = account.get("password_salt")
    expected = account.get("password_hash")
    if not salt or not expected:
        return False
    iterations = int(account.get("password_iterations") or PASSWORD_ITERATIONS)
    digest = hashlib.pbkdf2_hmac(
        PASSWORD_ALGORITHM,
        password.encode("utf-8"),
        bytes.fromhex(salt),
        iterations,
    ).hex()
    return hmac.compare_digest(digest, str(expected))


def find_account(driver, database: str, identifier: str) -> dict | None:
    key = identifier.strip().casefold()
    if not key:
        return None
    with driver.session(database=database) as session:
        record = session.run(
            "MATCH (u:User {email_norm: $key}) RETURN properties(u) AS user LIMIT 1",
            key=key,
        ).single()
        if not record:
            record = session.run(
                "MATCH (u:User {username_norm: $key}) RETURN properties(u) AS user LIMIT 1",
                key=key,
            ).single()
    return dict(record["user"]) if record else None


def public_account(account: dict) -> dict:
    return {
        "name": account.get("name") or account.get("username") or "Food lover",
        "email": account.get("email") or "",
        "bio": account.get("bio") or "",
        "username": account.get("username") or "",
        "dataset_user_id": account.get("dataset_user_id"),
    }


def create_or_activate_account(
    driver,
    database: str,
    name: str,
    username: str,
    email: str,
    password: str,
) -> tuple[str, dict | None]:
    salt, digest = _password_hash(password)
    username_norm = username.strip().casefold()
    email_norm = email.strip().casefold()
    normalized_name = _normalize_name(name)

    def write_account(tx):
        if tx.run(
            "MATCH (u:User {email_norm: $email}) RETURN u.username AS username LIMIT 1",
            email=email_norm,
        ).single():
            return "email_exists", None

        result = tx.run(
            "MATCH (u:User {username_norm: $username}) RETURN properties(u) AS user LIMIT 1",
            username=username_norm,
        ).single()
        if result:
            existing = dict(result["user"])
            if existing.get("password_hash"):
                return "username_exists", None
            if not existing.get("dataset_user_id"):
                return "username_exists", None
            if _normalize_name(str(existing.get("name") or "")) != normalized_name:
                return "profile_mismatch", None
            activated = tx.run(
                """
                MATCH (u:User {dataset_user_id: $dataset_id})
                WHERE u.password_hash IS NULL
                SET u.email = $email, u.email_norm = $email_norm,
                    u.password_salt = $salt, u.password_hash = $hash,
                    u.password_iterations = $iterations, u.account_status = 'active',
                    u.created_at = coalesce(u.created_at, datetime()),
                    u.last_login_at = datetime()
                RETURN properties(u) AS user
                """,
                dataset_id=existing["dataset_user_id"],
                email=email.strip(),
                email_norm=email_norm,
                salt=salt,
                hash=digest,
                iterations=PASSWORD_ITERATIONS,
            ).single()
            return ("activated", dict(activated["user"])) if activated else ("username_exists", None)

        created = tx.run(
            """
            CREATE (u:User {
                username: $username, username_norm: $username_norm,
                name: $name, email: $email, email_norm: $email_norm,
                bio: '', password_salt: $salt, password_hash: $hash,
                password_iterations: $iterations, account_status: 'active',
                created_at: datetime(), last_login_at: datetime()
            })
            RETURN properties(u) AS user
            """,
            username=username.strip(),
            username_norm=username_norm,
            name=name.strip(),
            email=email.strip(),
            email_norm=email_norm,
            salt=salt,
            hash=digest,
            iterations=PASSWORD_ITERATIONS,
        ).single()
        return "created", dict(created["user"])

    try:
        with driver.session(database=database) as session:
            status, account = session.execute_write(write_account)
    except ConstraintError:
        return "duplicate", None
    return status, public_account(account) if account else None


def record_login(driver, database: str, username: str) -> None:
    with driver.session(database=database) as session:
        session.run(
            "MATCH (u:User {username_norm: $username}) SET u.last_login_at = datetime()",
            username=username.strip().casefold(),
        ).consume()


def update_profile(driver, database: str, username: str, name: str, bio: str) -> None:
    with driver.session(database=database) as session:
        result = session.run(
            """
            MATCH (u:User {username_norm: $username})
            SET u.name = $name, u.bio = $bio, u.updated_at = datetime()
            RETURN u.username_norm AS username
            """,
            username=username.strip().casefold(),
            name=name.strip(),
            bio=bio.strip(),
        ).single()
    if not result:
        raise LookupError("TasteGraph account was not found in Neo4j.")
