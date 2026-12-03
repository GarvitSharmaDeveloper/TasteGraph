"""One or more tests per required use case (UC-1 .. UC-13), run against Neo4j."""
from __future__ import annotations

import pytest

from db import discovery, social, users
from db.connection import run_read
from db.errors import ConflictError, NotFoundError, ValidationError
from tests.conftest import PASSWORD


def usernames(rows):
    return [row["username"] for row in rows]


# UC-1 User Registration
def test_register_stores_user_with_hashed_password(prefix):
    user = users.register_user("Test Person", f"{prefix}tp", f"{prefix}tp@example.com", PASSWORD, "Loves tacos")
    assert user["username"] == f"{prefix}tp" and user["bio"] == "Loves tacos"
    stored = run_read("MATCH (u:User {username: $u}) RETURN u.password_hash AS h", u=f"{prefix}tp")[0]["h"]
    assert stored.startswith("$2") and PASSWORD not in stored


def test_register_rejects_duplicate_username(make_user, prefix):
    make_user("dup")
    with pytest.raises(ConflictError):
        users.register_user("Someone Else", f"{prefix}dup", "other@example.com", PASSWORD)


@pytest.mark.parametrize("field, value", [("name", ""), ("email", "not-an-email"), ("password", "short"), ("username", "Bad Name!")])
def test_register_rejects_bad_input(prefix, field, value):
    data = {"name": "Ok", "username": f"{prefix}ok", "email": "ok@example.com", "password": PASSWORD}
    data[field] = value
    with pytest.raises(ValidationError):
        users.register_user(**data)


# UC-2 User Login
def test_login_with_valid_and_invalid_credentials(make_user, prefix):
    name = make_user("login")
    assert users.authenticate(name, PASSWORD)["username"] == name
    assert users.authenticate(name, "Wrong#123") is None
    assert users.authenticate(f"{prefix}nobody", PASSWORD) is None


# UC-3 View Profile
def test_profile_never_contains_password(make_user):
    profile = users.get_profile(make_user("view"))
    assert {"name", "username", "email", "bio"} <= profile.keys()
    assert not any("password" in key for key in profile)


# UC-4 Edit Profile
def test_edit_profile_changes_name_email_bio_but_not_username(make_user):
    name = make_user("edit")
    users.update_profile(name, "New Name", "new@example.com", "New bio")
    profile = users.get_profile(name)
    assert (profile["username"], profile["name"], profile["email"], profile["bio"]) == (name, "New Name", "new@example.com", "New bio")


# UC-5 Follow Another User
def test_follow_creates_directed_relationship(make_user):
    a, b = make_user("a"), make_user("b")
    social.follow_user(a, b)
    assert usernames(social.get_following(a)) == [b]
    assert usernames(social.get_following(b)) == []


def test_follow_self_and_duplicate_are_refused(make_user):
    a, b = make_user("a"), make_user("b")
    with pytest.raises(ValidationError):
        social.follow_user(a, a)
    social.follow_user(a, b)
    with pytest.raises(ConflictError):
        social.follow_user(a, b)
    count = run_read("MATCH (:User {username: $a})-[f:FOLLOWS]->(:User {username: $b}) RETURN count(f) AS n", a=a, b=b)
    assert count[0]["n"] == 1


# UC-6 Unfollow a User
def test_unfollow_removes_relationship(make_user):
    a, b = make_user("a"), make_user("b")
    social.follow_user(a, b)
    social.unfollow_user(a, b)
    assert social.get_following(a) == []
    with pytest.raises(NotFoundError):
        social.unfollow_user(a, b)


# UC-7 View Following and Followers
def test_following_and_followers_are_separate(make_user, follows):
    a, b, c = make_user("a"), make_user("b"), make_user("c")
    follows([(a, b), (c, a)])
    assert usernames(social.get_following(a)) == [b]
    assert usernames(social.get_followers(a)) == [c]


# UC-8 Mutual Connections
def test_mutual_connections(make_user, follows):
    a, b, m, x = make_user("a"), make_user("b"), make_user("m"), make_user("x")
    follows([(a, m), (b, m), (a, x)])
    assert usernames(social.mutual_connections(a, b)) == [m]


# UC-9 Friend Recommendations
def test_recommendations_are_exactly_two_hops_deduplicated(make_user, follows):
    me, a, c, b, d, e = (make_user(n) for n in ["me", "a", "c", "b", "d", "e"])
    # me->a->b and me->c->b (b once); b->d is 3 hops (excluded); a->me (self, excluded);
    # c->a (already followed, excluded); a->e (included).
    follows([(me, a), (me, c), (a, b), (c, b), (b, d), (a, me), (c, a), (a, e)])
    result = discovery.recommend_friends(me)
    assert sorted(usernames(result["users"])) == sorted([b, e])
    assert result["total"] == 2
    assert next(u for u in result["users"] if u["username"] == b)["via_count"] == 2


# UC-10 View All Users
def test_all_users_includes_everyone(make_user):
    a = make_user("a")
    total = discovery.count_users()
    everyone = discovery.list_all_users(a, skip=0, limit=total)
    assert len(everyone) == total and a in usernames(everyone)


# UC-11 Search Users
def test_search_partial_name_and_username(make_user, prefix):
    name = make_user("searchme", name="Quinoa Lover")
    assert name in usernames(discovery.search_users(name, "quinoa lo")["users"])
    assert name in usernames(discovery.search_users(name, f"{prefix}search")["users"])
    with pytest.raises(ValidationError):
        discovery.search_users(name, "   ")


# UC-12 Explore Popular Users
def test_popular_users_sorted_by_followers(make_user):
    viewer = make_user("v")
    ranked = discovery.popular_users(viewer, limit=10)
    counts = [u["followers"] for u in ranked]
    assert counts == sorted(counts, reverse=True)


# UC-13 Find Degrees of Separation
def test_degrees_of_separation_is_directed_and_capped(make_user, follows):
    a, b, c, d, e, f = (make_user(n) for n in "abcdef")
    follows([(a, b), (b, c), (c, d), (d, e), (e, f)])
    result = social.degrees_of_separation(a, d)
    assert result["degrees"] == 3 and usernames(result["path"]) == [a, b, c, d]
    assert social.degrees_of_separation(d, a)["found"] is False      # no path backwards
    assert social.degrees_of_separation(a, f)["found"] is False      # 5 hops > limit
    assert social.degrees_of_separation(a, e)["degrees"] == 4
