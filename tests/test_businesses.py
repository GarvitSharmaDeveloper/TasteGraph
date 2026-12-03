"""Home-page restaurant picks (db/businesses.py: featured_businesses). Read-only."""
from __future__ import annotations

import re

from db.businesses import featured_businesses

CATEGORIES = ["Breakfast & Brunch", "Sandwiches", "Pizza"]


def test_featured_picks_are_real_well_reviewed_businesses_with_5_star_quotes():
    picks = featured_businesses(CATEGORIES, per_category=3, min_reviews=50)

    assert list(picks) == CATEGORIES
    for businesses in picks.values():
        assert 1 <= len(businesses) <= 3
        stars = [(b["stars"], b["review_count"]) for b in businesses]
        assert stars == sorted(stars, reverse=True), "best-rated first"
        for business in businesses:
            assert business["review_count"] >= 50
            assert business["quotes"], "every pick has at least one 5-star review"
            assert all(q["text"] and q["author"] for q in business["quotes"])


def test_featured_picks_never_repeat_a_business_or_a_city_within_a_category():
    picks = featured_businesses(CATEGORIES)

    ids = [b["business_id"] for businesses in picks.values() for b in businesses]
    assert len(ids) == len(set(ids))
    for businesses in picks.values():
        cities = [(re.sub(r"[^a-z]", "", b["city"].lower()), b["state"]) for b in businesses]
        assert len(cities) == len(set(cities))
