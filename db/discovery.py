"""Search and exploration: UC-9 friend recommendations, UC-10 all users,
UC-11 search, UC-12 popular users.

Every list returns the same row shape (see social.USER_ROW), so the UI can
show a Follow button on any of them (UC-5).
"""
from __future__ import annotations

from typing import Any, Dict, List

from db.connection import run_read
from db.errors import ValidationError
from db.social import USER_ROW, _require_users
from db.users import normalize_username

MAX_SEARCH_TERM_LENGTH = 50


# ---------- UC-9: Friend Recommendations ----------

def recommend_friends(viewer: str, limit: int = 30) -> Dict[str, Any]:
    """Users reached by an exactly two-hop follow path: viewer -> A -> B.

    B is excluded if it is the viewer or already followed by the viewer.
    Aggregating on B means a user reached through several paths appears once;
    `via` counts those paths so the best-connected suggestions come first.
    Returns {"total": int, "users": [...]}.
    """
    viewer = normalize_username(viewer)
    _require_users(viewer)
    candidates = """
        MATCH (me:User {username: $viewer})-[:FOLLOWS]->(middle:User)-[:FOLLOWS]->(u:User)
        WHERE u <> me AND NOT (me)-[:FOLLOWS]->(u)
    """
    total = run_read(candidates + " RETURN count(DISTINCT u) AS total", viewer=viewer)[0]["total"]
    rows = run_read(
        candidates
        + f"""
        WITH u, count(DISTINCT middle) AS via_count, collect(DISTINCT middle.name)[..3] AS via_names
        ORDER BY via_count DESC, u.username
        LIMIT $limit
        RETURN {{{USER_ROW}, via_count: via_count, via_names: via_names}} AS user
        """,
        viewer=viewer, limit=limit,
    )
    return {"total": total, "users": [row["user"] for row in rows]}


# ---------- UC-10: View All Users ----------

def count_users() -> int:
    return run_read("MATCH (u:User) RETURN count(u) AS total")[0]["total"]


def list_all_users(viewer: str, skip: int = 0, limit: int = 24) -> List[Dict[str, Any]]:
    """One page of every user, including the viewer and users the viewer already follows."""
    rows = run_read(
        f"""
        MATCH (u:User)
        WITH u ORDER BY toLower(u.name), u.username
        SKIP $skip LIMIT $limit
        RETURN {{{USER_ROW}}} AS user
        """,
        viewer=normalize_username(viewer), skip=max(0, int(skip)), limit=int(limit),
    )
    return [row["user"] for row in rows]


# ---------- UC-11: Search Users ----------

def search_users(viewer: str, term: str, limit: int = 30) -> Dict[str, Any]:
    """Case-insensitive partial match on name or username.

    Returns {"total": int, "users": [...]}; exact matches are listed first.
    """
    term = (term or "").strip().lower().lstrip("@")
    if not term:
        raise ValidationError("Type a name or username to search for.")
    if len(term) > MAX_SEARCH_TERM_LENGTH:
        raise ValidationError(f"Search terms can be at most {MAX_SEARCH_TERM_LENGTH} characters.")
    matches = """
        MATCH (u:User)
        WHERE toLower(u.name) CONTAINS $term OR u.username CONTAINS $term
    """
    total = run_read(matches + " RETURN count(u) AS total", term=term)[0]["total"]
    rows = run_read(
        matches
        + f"""
        WITH u, (toLower(u.name) = $term OR u.username = $term) AS exact
        ORDER BY exact DESC, toLower(u.name), u.username
        LIMIT $limit
        RETURN {{{USER_ROW}}} AS user
        """,
        term=term, viewer=normalize_username(viewer), limit=limit,
    )
    return {"total": total, "users": [row["user"] for row in rows]}


# ---------- UC-12: Explore Popular Users ----------

def popular_users(viewer: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Users ranked by follower count, most-followed first."""
    rows = run_read(
        f"""
        MATCH (u:User)
        WITH u, COUNT {{ (u)<-[:FOLLOWS]-(:User) }} AS follower_count
        ORDER BY follower_count DESC, u.username
        LIMIT $limit
        RETURN {{{USER_ROW}}} AS user
        """,
        viewer=normalize_username(viewer), limit=limit,
    )
    return [row["user"] for row in rows]
