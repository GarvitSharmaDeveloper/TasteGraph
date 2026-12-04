"""Small directed fixtures for TasteGraph's hybrid score and friends' restaurant map."""
import math

import pytest

from db.businesses import places_followed_users_like
from db.connection import run_write
from db.discovery import CITY_BONUS, HYBRID_WEIGHTS, recommend_friends


@pytest.fixture
def review_fixture(prefix):
    # Tag every test-owned node so reviews, business and city are cleaned on failure.
    run_write("""
        CREATE (b:Business {business_id: $tag, name: 'Cafe', stars: 4.5, review_count: 8,
                            latitude: 39.9, longitude: -75.2, fixture: $tag})
               -[:LOCATED_IN]->(:City {city_id: $tag, name: 'Test City', state: 'PA', fixture: $tag})
    """, tag=prefix)

    def reviews(username, stars):
        run_write("""
            MATCH (u:User {username: $username}), (b:Business {business_id: $tag})
            UNWIND $stars AS rating
            CREATE (u)-[:WROTE]->(:Review {stars: rating, fixture: $tag})-[:REVIEWS]->(b)
        """, username=username, tag=prefix, stars=stars)
    yield reviews
    run_write("MATCH (n {fixture: $tag}) DETACH DELETE n", tag=prefix)


def test_hybrid_uses_distinct_shared_places_and_city(make_user, follows, review_fixture):
    me, middle, plain, taste, outsider = [make_user(n) for n in ("me", "mid", "aaa", "zzz", "out")]
    follows([(me, middle), (middle, plain), (middle, taste)])
    for u in (me, taste, outsider):
        review_fixture(u, [3, 4])
    result = recommend_friends(me, limit=1)
    assert result["total"] == 2
    top, = result["users"]
    assert (top["username"], top["shared_places"], top["shared_city"]) == (taste, 1, "Test City")
    mutual, aa, places = HYBRID_WEIGHTS
    assert top["score"] == pytest.approx(mutual + aa / math.log(2) + places + CITY_BONUS)
    assert recommend_friends(outsider) == {"total": 0, "users": []}


def test_places_count_each_outgoing_follow_once(make_user, follows, review_fixture, prefix):
    me, a, b, low, incoming = [make_user(n) for n in ("me", "a", "b", "low", "incoming")]
    follows([(me, a), (me, b), (me, low), (incoming, me)])
    for u, stars in [(a, [5, 4]), (b, [4]), (low, [3]), (incoming, [5])]:
        review_fixture(u, stars)
    cafe, = places_followed_users_like(me, city_id=prefix)
    assert (cafe["business_id"], cafe["supporters"]) == (prefix, 2)
    assert places_followed_users_like(me, city_id=prefix, name="pizza") == []


def test_onboarding_separate_from_two_hops_and_ends_at_three_follows(make_user, follows, review_fixture, prefix):
    from db.discovery import onboarding_suggestions

    me, a, b, mid = [make_user(n) for n in ("me", "aa", "bb", "mid")]
    run_write("""
        MATCH (me:User {username: $me}), (b:Business {business_id: $tag})
        SET me.favorite_categories = [$tag]
        CREATE (b)-[:IN_CATEGORY]->(:Category {name: $tag, fixture: $tag})
    """, me=me, tag=prefix)
    run_write("MATCH (u:User {username: $b}) SET u.pagerank = 0.2", b=b)
    review_fixture(a, [5])
    review_fixture(b, [4, 4])
    assert [r["username"] for r in onboarding_suggestions(me)] == [b, a]
    assert recommend_friends(me)["users"] == []
    follows([(me, a), (me, b), (me, mid)])
    assert onboarding_suggestions(me) == []


def test_similar_taste_places_excludes_reviewed_and_deduplicates_peers(make_user, review_fixture, prefix):
    from db.businesses import similar_taste_places

    me, peer = make_user("me"), make_user("peer")
    review_fixture(me, [5])
    review_fixture(peer, [4, 5])
    run_write("""
        MATCH (u:User {username: $peer}), (c:City {city_id: $tag})
        CREATE (b:Business {business_id: $id, name: 'New Cafe', fixture: $tag})-[:LOCATED_IN]->(c)
        WITH u, b UNWIND [4, 5] AS rating
        CREATE (u)-[:WROTE]->(:Review {stars: rating, fixture: $tag})-[:REVIEWS]->(b)
    """, peer=peer, tag=prefix, id=prefix + "new")
    pick, = similar_taste_places(me, city_id=prefix)
    assert (pick["business_id"], pick["supporters"], pick["score"]) == (prefix + "new", 1, 1)
