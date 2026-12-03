"""Social graph: UC-5 follow, UC-6 unfollow, UC-7 following/followers,
UC-8 mutual connections, UC-13 degrees of separation.

A follow is the directed relationship (:User)-[:FOLLOWS]->(:User).
"""
from __future__ import annotations

from typing import Any, Dict, List

from db.connection import run_read, run_write, write_transaction
from db.errors import ConflictError, NotFoundError, ValidationError
from db.users import normalize_username

MAX_SEPARATION_HOPS = 4  # UC-13 limit. Cypher cannot take a path length as a parameter.

# Fields shown for a user in any list, relative to the logged-in viewer.
USER_ROW = """
    username: u.username,
    name: u.name,
    bio: u.bio,
    followers: COUNT { (u)<-[:FOLLOWS]-() },
    is_me: u.username = $viewer,
    followed_by_me: EXISTS { (:User {username: $viewer})-[:FOLLOWS]->(u) }
"""


def _missing_users(*usernames: str) -> List[str]:
    """Return the usernames in the list that do not exist."""
    rows = run_read(
        """
        UNWIND $usernames AS name
        OPTIONAL MATCH (u:User {username: name})
        WITH name, u WHERE u IS NULL
        RETURN collect(name) AS missing
        """,
        usernames=list(usernames),
    )
    return rows[0]["missing"]


def _require_users(*usernames: str) -> None:
    missing = _missing_users(*usernames)
    if missing:
        raise NotFoundError("No user with the username " + ", ".join(f"@{m}" for m in missing) + ".")


# ---------- UC-5: Follow Another User ----------

def follow_user(viewer: str, target: str) -> None:
    """Create (viewer)-[:FOLLOWS]->(target), refusing self-follows and duplicates."""
    viewer, target = normalize_username(viewer), normalize_username(target)
    if viewer == target:
        raise ValidationError("You can't follow yourself.")

    def work(tx):
        record = tx.run(
            """
            MATCH (me:User {username: $viewer})
            MATCH (other:User {username: $target})
            RETURN EXISTS { (me)-[:FOLLOWS]->(other) } AS already_following
            """,
            viewer=viewer, target=target,
        ).single()
        if record is None:
            _require_users(viewer, target)
            raise NotFoundError(f"No user with the username @{target}.")
        if record["already_following"]:
            raise ConflictError(f"You already follow @{target}.")
        tx.run(
            """
            MATCH (me:User {username: $viewer})
            MATCH (other:User {username: $target})
            CREATE (me)-[:FOLLOWS {since: datetime(), source: 'app'}]->(other)
            """,
            viewer=viewer, target=target,
        )

    write_transaction(work)


# ---------- UC-6: Unfollow a User ----------

def unfollow_user(viewer: str, target: str) -> None:
    """Delete (viewer)-[:FOLLOWS]->(target). Raises NotFoundError if there is no such follow."""
    viewer, target = normalize_username(viewer), normalize_username(target)
    rows = run_write(
        """
        MATCH (:User {username: $viewer})-[follow:FOLLOWS]->(:User {username: $target})
        DELETE follow
        RETURN count(follow) AS removed
        """,
        viewer=viewer, target=target,
    )
    if rows[0]["removed"] == 0:
        _require_users(viewer, target)
        raise NotFoundError(f"You don't follow @{target}.")


# ---------- UC-7: View Following and Followers ----------

def get_following(username: str, viewer: str = "") -> List[Dict[str, Any]]:
    """Users that `username` follows (outgoing FOLLOWS)."""
    username = normalize_username(username)
    _require_users(username)
    rows = run_read(
        f"""
        MATCH (:User {{username: $username}})-[:FOLLOWS]->(u:User)
        RETURN {{{USER_ROW}}} AS user
        ORDER BY toLower(u.name), u.username
        """,
        username=username, viewer=normalize_username(viewer) or username,
    )
    return [row["user"] for row in rows]


def get_followers(username: str, viewer: str = "") -> List[Dict[str, Any]]:
    """Users that follow `username` (incoming FOLLOWS)."""
    username = normalize_username(username)
    _require_users(username)
    rows = run_read(
        f"""
        MATCH (:User {{username: $username}})<-[:FOLLOWS]-(u:User)
        RETURN {{{USER_ROW}}} AS user
        ORDER BY toLower(u.name), u.username
        """,
        username=username, viewer=normalize_username(viewer) or username,
    )
    return [row["user"] for row in rows]


# ---------- UC-8: Mutual Connections ----------

def mutual_connections(first: str, second: str, viewer: str = "") -> List[Dict[str, Any]]:
    """Users followed by both `first` and `second`, found with one graph pattern."""
    first, second = normalize_username(first), normalize_username(second)
    if not first or not second:
        raise ValidationError("Enter two usernames.")
    if first == second:
        raise ValidationError("Choose two different users.")
    _require_users(first, second)
    rows = run_read(
        f"""
        MATCH (:User {{username: $first}})-[:FOLLOWS]->(u:User)<-[:FOLLOWS]-(:User {{username: $second}})
        RETURN {{{USER_ROW}}} AS user
        ORDER BY toLower(u.name), u.username
        """,
        first=first, second=second, viewer=normalize_username(viewer) or first,
    )
    return [row["user"] for row in rows]


# ---------- UC-13: Find Degrees of Separation ----------

def degrees_of_separation(source: str, target: str) -> Dict[str, Any]:
    """Shortest directed FOLLOWS path from source to target, at most 4 hops.

    Returns {"found": bool, "degrees": int | None, "path": [{"username", "name"}, ...]}.
    """
    source, target = normalize_username(source), normalize_username(target)
    if not source or not target:
        raise ValidationError("Enter two usernames.")
    _require_users(source, target)
    if source == target:
        rows = run_read(
            "MATCH (u:User {username: $source}) RETURN u.username AS username, u.name AS name",
            source=source,
        )
        return {"found": True, "degrees": 0, "path": rows}

    rows = run_read(
        f"""
        MATCH (a:User {{username: $source}}), (b:User {{username: $target}})
        MATCH path = shortestPath((a)-[:FOLLOWS*..{MAX_SEPARATION_HOPS}]->(b))
        RETURN length(path) AS degrees,
               [n IN nodes(path) | {{username: n.username, name: n.name}}] AS path
        """,
        source=source, target=target,
    )
    if not rows:
        return {"found": False, "degrees": None, "path": []}
    return {"found": True, "degrees": rows[0]["degrees"], "path": rows[0]["path"]}
