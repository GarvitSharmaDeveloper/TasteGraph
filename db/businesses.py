"""Restaurants and reviews (an extra feature beyond the 13 required use cases).

Graph: (:User)-[:WROTE]->(:Review)-[:REVIEWS]->(:Business)
       (:Business)-[:IN_CATEGORY]->(:Category)
       (:Business)-[:LOCATED_IN]->(:City)
"""
from __future__ import annotations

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
        WHERE ($city_id IS NULL OR city.city_id = $city_id)
          AND ($name IS NULL OR toLower(b.name) CONTAINS $name)
          AND ($category IS NULL OR EXISTS {{ (b)-[:IN_CATEGORY]->(:Category {{name: $category}}) }})
        WITH b, city ORDER BY b.stars DESC, b.review_count DESC LIMIT $limit
        RETURN {{{BUSINESS_ROW}}} AS business
        """,
        city_id=city_id, category=category,
        name=(name or "").strip().lower() or None, limit=limit,
    )
    return [row["business"] for row in rows]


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
