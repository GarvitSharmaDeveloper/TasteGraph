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

# Weights for distinct intermediaries, directed Adamic–Adar and shared businesses.
HYBRID_WEIGHTS = (0.25, 4.0, 1.0)
CITY_BONUS = 0.25

# Keep viewer and candidate review summaries live, including reviews posted in the app.
# City ties use the normalized city_id so the result is stable.
HYBRID_QUERY = f"""
    MATCH (me:User {{username: $viewer}})
    CALL (me) {{
        MATCH (me)-[:WROTE]->(:Review)-[:REVIEWS]->(b:Business)-[:LOCATED_IN]->(c:City)
        WITH c, count(*) AS visits, collect(DISTINCT b) AS places
        ORDER BY visits DESC, c.city_id
        RETURN head(collect(c)) AS home, collect(places) AS place_groups
    }}
    WITH me, home, reduce(all_places = [], places IN place_groups | all_places + places) AS mine
    CALL (me) {{
        MATCH (me)-[:FOLLOWS]->(middle:User)
        WITH DISTINCT middle, COUNT {{ (middle)-[:FOLLOWS]->() }} AS degree
        MATCH (middle)-[:FOLLOWS]->(u:User)
        WHERE u <> me
        WITH DISTINCT me, u, middle, degree
        WITH me, u, count(*) AS via_count, collect(middle.name)[..3] AS via_names,
             sum(1.0 / log(CASE WHEN degree < 2 THEN 2 ELSE degree END)) AS aa
        WHERE NOT (me)-[:FOLLOWS]->(u)
        WITH u, via_count, via_names, aa, $mutual * via_count + $aa * aa AS base
        ORDER BY base DESC, u.username
        RETURN collect({{node: u, via: via_count, names: via_names, aa: aa, base: base}}) AS pool
    }}
    // Even a candidate sharing every reviewed place can gain at most this bonus.
    // Score every candidate who could tie or beat the kth social score.
    WITH pool, home, mine, coalesce(pool[$limit - 1].base, 0) - size(mine) * $places
                            - $city_bonus - 0.00000001 AS cutoff
    CALL (pool, home, mine, cutoff) {{
        UNWIND pool AS pick
        WITH pick, home, mine WHERE pick.base >= cutoff AND $limit > 0
        WITH pick.node AS u, pick.via AS via_count, pick.names AS via_names,
             pick.aa AS adamic_adar, pick.base AS base, home, mine
        CALL (u, mine, home) {{
            MATCH (u)-[:WROTE]->(:Review)-[:REVIEWS]->(b:Business)-[:LOCATED_IN]->(city:City)
            WHERE home IS NOT NULL
            WITH city, count(*) AS visits, count(DISTINCT CASE WHEN b IN mine THEN b END) AS overlap
            ORDER BY visits DESC, city.city_id
            RETURN sum(overlap) AS shared_places, head(collect(city)) AS candidate_home
        }}
        WITH u, base, via_count, via_names, adamic_adar, shared_places,
             CASE WHEN home = candidate_home THEN home.name END AS shared_city
        WITH *, round(base + $places * shared_places
                  + CASE WHEN shared_city IS NULL THEN 0 ELSE $city_bonus END, 8) AS score
        ORDER BY score DESC, u.username
        LIMIT $limit
        RETURN collect({{{USER_ROW}, via_count: via_count, via_names: via_names,
                        adamic_adar: adamic_adar, shared_places: shared_places,
                        shared_city: shared_city, score: score}}) AS users
    }}
    RETURN size(pool) AS total, users
"""


def recommend_friends(viewer: str, limit: int = 30) -> Dict[str, Any]:
    """Rank distinct, exactly two-hop users; return total eligible and top results."""
    viewer = normalize_username(viewer)
    _require_users(viewer)
    mutual, aa, places = HYBRID_WEIGHTS
    return run_read(
        HYBRID_QUERY, viewer=viewer, limit=max(0, int(limit)), mutual=mutual,
        aa=aa, places=places, city_bonus=CITY_BONUS,
    )[0]


def recommendation_reason(user: Dict[str, Any]) -> str:
    via = user["via_count"]
    parts = [f"{via} two-hop {'connection' if via == 1 else 'connections'} via "
             + ", ".join(user["via_names"])]
    shared = user["shared_places"]
    if shared:
        parts.append(f"both reviewed {shared} {'place' if shared == 1 else 'places'}")
    if user["shared_city"]:
        parts.append(f"both review most often in {user['shared_city']}")
    return f"Score {user['score']:.2f} · " + " · ".join(parts)


def onboarding_suggestions(viewer: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Separate cold-start discovery for users with preferences and fewer than three follows."""
    rows = run_read(
        f"""
        MATCH (me:User {{username: $viewer}})
        WHERE COUNT {{ (me)-[:FOLLOWS]->() }} < 3
        UNWIND me.favorite_categories AS preference
        MATCH (:Category {{name: preference}})<-[:IN_CATEGORY]-(b:Business)
              <-[:REVIEWS]-(r:Review)<-[:WROTE]-(u:User)
        WHERE r.stars >= 4 AND me <> u AND NOT (me)-[:FOLLOWS]->(u)
        WITH u, count(DISTINCT b) AS matches, collect(DISTINCT preference) AS categories
        ORDER BY matches DESC, coalesce(u.pagerank, 0) DESC, u.username
        LIMIT $limit
        RETURN {{{USER_ROW}, matches: matches, categories: categories}} AS user
        """,
        viewer=normalize_username(viewer), limit=limit,
    )
    return [row["user"] for row in rows]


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
