"""Restaurants and reviews (an extra feature beyond the 13 required use cases).

Graph: (:User)-[:WROTE]->(:Review)-[:REVIEWS]->(:Business)
       (:Business)-[:IN_CATEGORY]->(:Category)
       (:Business)-[:LOCATED_IN]->(:City)
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from db.connection import run_read, run_write
from db.errors import NotFoundError, ValidationError
from db.users import normalize_username

MIN_REVIEW_LENGTH = 10
MAX_REVIEW_LENGTH = 2000

BUSINESS_ROW = """
    business_id: b.business_id,
    name: b.name,
    stars: b.stars,
    review_count: b.review_count,
    city: city.name,
    state: city.state,
    categories: [(b)-[:IN_CATEGORY]->(c:Category) | c.name][..4]
"""


BUSINESS_FILTERS = """
    ($city_id IS NULL OR city.city_id = $city_id)
    AND ($name IS NULL OR toLower(b.name) CONTAINS $name)
    AND ($category IS NULL OR EXISTS { (b)-[:IN_CATEGORY]->(:Category {name: $category}) })
"""


def list_cities(limit: int = 12) -> List[Dict[str, Any]]:
    """Cities with the most businesses, for the city filter."""
    return run_read(
        """
        MATCH (c:City)<-[:LOCATED_IN]-(b:Business)
        RETURN c.city_id AS city_id, c.name + ', ' + c.state AS label, count(b) AS businesses
        ORDER BY businesses DESC LIMIT $limit
        """,
        limit=limit,
    )


def list_categories(city_id: Optional[str] = None, limit: int = 40) -> List[str]:
    """Most common categories, optionally within one city."""
    rows = run_read(
        """
        MATCH (cat:Category)<-[:IN_CATEGORY]-(b:Business)-[:LOCATED_IN]->(city:City)
        WHERE $city_id IS NULL OR city.city_id = $city_id
        RETURN cat.name AS name, count(b) AS businesses
        ORDER BY businesses DESC LIMIT $limit
        """,
        city_id=city_id, limit=limit,
    )
    return [row["name"] for row in rows]


def find_businesses(
    city_id: Optional[str] = None,
    category: Optional[str] = None,
    name: Optional[str] = None,
    limit: int = 24,
) -> List[Dict[str, Any]]:
    """Businesses matching the filters, best-rated and most-reviewed first."""
    rows = run_read(
        f"""
        MATCH (b:Business)-[:LOCATED_IN]->(city:City)
        WHERE {BUSINESS_FILTERS}
        WITH b, city ORDER BY b.stars DESC, b.review_count DESC LIMIT $limit
        RETURN {{{BUSINESS_ROW}}} AS business
        """,
        city_id=city_id, category=category,
        name=(name or "").strip().lower() or None, limit=limit,
    )
    return [row["business"] for row in rows]


def places_followed_users_like(
    viewer: str, city_id: Optional[str] = None, category: Optional[str] = None,
    name: Optional[str] = None, limit: int = 24,
) -> List[Dict[str, Any]]:
    """Rank businesses by distinct outgoing follows who gave them at least four stars."""
    rows = run_read(
        f"""
        MATCH (:User {{username: $viewer}})-[:FOLLOWS]->(friend:User)
              -[:WROTE]->(r:Review)-[:REVIEWS]->(b:Business)-[:LOCATED_IN]->(city:City)
        WHERE r.stars >= 4 AND {BUSINESS_FILTERS}
        WITH b, city, count(DISTINCT friend) AS supporters
        ORDER BY supporters DESC, b.stars DESC, b.review_count DESC, b.business_id
        LIMIT $limit
        RETURN {{{BUSINESS_ROW}, supporters: supporters, latitude: b.latitude,
                longitude: b.longitude}} AS business
        """,
        viewer=normalize_username(viewer), city_id=city_id, category=category,
        name=(name or "").strip().lower() or None, limit=limit,
    )
    return [row["business"] for row in rows]


def similar_taste_places(
    viewer: str, city_id: Optional[str] = None, category: Optional[str] = None,
    name: Optional[str] = None, limit: int = 24,
) -> List[Dict[str, Any]]:
    """Unreviewed places liked by reviewers who share a 4+ star favorite with the viewer."""
    rows = run_read(
        f"""
        MATCH (me:User {{username: $viewer}})-[:WROTE]->(r:Review)-[:REVIEWS]->(shared:Business)
        WHERE r.stars >= 4
        WITH DISTINCT me, shared
        MATCH (peer:User)-[:WROTE]->(pr:Review)-[:REVIEWS]->(shared)
        WHERE peer <> me AND pr.stars >= 4
        WITH me, peer, count(DISTINCT shared) AS affinity
        MATCH (peer)-[:WROTE]->(pick:Review)-[:REVIEWS]->(b:Business)-[:LOCATED_IN]->(city:City)
        WHERE pick.stars >= 4 AND NOT EXISTS {{ (me)-[:WROTE]->(:Review)-[:REVIEWS]->(b) }}
          AND {BUSINESS_FILTERS}
        WITH DISTINCT peer, affinity, b, city
        WITH b, city, count(peer) AS supporters, sum(affinity) AS score
        ORDER BY score DESC, supporters DESC, b.stars DESC, b.business_id
        LIMIT $limit
        RETURN {{{BUSINESS_ROW}, supporters: supporters, score: score}} AS business
        """,
        viewer=normalize_username(viewer), city_id=city_id, category=category,
        name=(name or "").strip().lower() or None, limit=limit,
    )
    return [row["business"] for row in rows]


def featured_businesses(
    categories: List[str], per_category: int = 3, min_reviews: int = 50
) -> Dict[str, List[Dict[str, Any]]]:
    """Home-page picks: the best-rated businesses in each category, each with up to
    five 5-star reviews written by users in our graph (`quotes`: text and author,
    most useful first).

    Only businesses with at least `min_reviews` Yelp reviews qualify, so a place
    with a single 5-star rating can't top the list. For variety, each category
    shows at most one business per city, and a business listed in several
    categories appears only under the first. Returns {category: [business, ...]}.
    """
    rows = run_read(
        f"""
        UNWIND $categories AS category_name
        CALL (category_name) {{
            MATCH (:Category {{name: category_name}})<-[:IN_CATEGORY]-(b:Business)-[:LOCATED_IN]->(city:City)
            WHERE b.review_count >= $min_reviews
              AND EXISTS {{ (b)<-[:REVIEWS]-(r:Review) WHERE r.stars = 5 AND size(r.text) >= 80 }}
            WITH b, city ORDER BY b.stars DESC, b.review_count DESC LIMIT $candidates
            CALL (b) {{
                MATCH (author:User)-[:WROTE]->(r:Review)-[:REVIEWS]->(b)
                WHERE r.stars = 5 AND size(r.text) >= 80
                WITH r, author ORDER BY r.useful DESC, r.date DESC LIMIT 5
                RETURN collect({{text: r.text, author: author.name}}) AS quotes
            }}
            RETURN b, city, quotes
        }}
        RETURN category_name AS category, {{{BUSINESS_ROW}, quotes: quotes}} AS business
        """,
        categories=categories, min_reviews=min_reviews, candidates=per_category * 6,
    )
    by_category: Dict[str, List[Dict[str, Any]]] = {name: [] for name in categories}
    for row in rows:
        by_category[row["category"]].append(row["business"])

    picks: Dict[str, List[Dict[str, Any]]] = {}
    used_ids = set()
    for name in categories:
        ranked = sorted(by_category[name], key=lambda b: (-b["stars"], -b["review_count"], b["name"]))
        chosen, cities = [], set()
        for business in ranked:
            # "St Pete Beach" and "St. Pete Beach" count as one city here
            city = (re.sub(r"[^a-z]", "", business["city"].lower()), business["state"])
            if business["business_id"] in used_ids or city in cities:
                continue
            chosen.append(business)
            cities.add(city)
            used_ids.add(business["business_id"])
            if len(chosen) == per_category:
                break
        picks[name] = chosen
    return picks


def latest_reviews(business_id: str, limit: int = 3) -> List[Dict[str, Any]]:
    return run_read(
        """
        MATCH (u:User)-[:WROTE]->(r:Review)-[:REVIEWS]->(:Business {business_id: $business_id})
        RETURN u.name AS author, u.username AS username, r.stars AS stars,
               left(r.text, 400) AS text, left(toString(r.date), 10) AS date
        ORDER BY r.date DESC LIMIT $limit
        """,
        business_id=business_id, limit=limit,
    )


def add_review(username: str, business_id: str, stars: int, text: str) -> Dict[str, Any]:
    """Create (user)-[:WROTE]->(review)-[:REVIEWS]->(business)."""
    if stars not in (1, 2, 3, 4, 5):
        raise ValidationError("Pick a rating from 1 to 5 stars.")
    text = (text or "").strip()
    if len(text) < MIN_REVIEW_LENGTH:
        raise ValidationError(f"Write at least {MIN_REVIEW_LENGTH} characters in your review.")
    if len(text) > MAX_REVIEW_LENGTH:
        raise ValidationError(f"Reviews can be at most {MAX_REVIEW_LENGTH} characters.")
    rows = run_write(
        """
        MATCH (u:User {username: $username})
        MATCH (b:Business {business_id: $business_id})
        CREATE (u)-[:WROTE]->(r:Review {
            review_id: randomUUID(), stars: $stars, text: $text,
            date: localdatetime(), useful: 0, source: 'app'
        })-[:REVIEWS]->(b)
        RETURN r.review_id AS review_id
        """,
        username=normalize_username(username), business_id=business_id, stars=stars, text=text,
    )
    if not rows:
        raise NotFoundError("That user or restaurant no longer exists.")
    return rows[0]


def reviews_by_user(username: str, limit: int = 5) -> List[Dict[str, Any]]:
    return run_read(
        """
        MATCH (:User {username: $username})-[:WROTE]->(r:Review)-[:REVIEWS]->(b:Business)
        RETURN b.name AS business, r.stars AS stars, left(r.text, 200) AS text,
               left(toString(r.date), 10) AS date
        ORDER BY r.date DESC LIMIT $limit
        """,
        username=normalize_username(username), limit=limit,
    )
