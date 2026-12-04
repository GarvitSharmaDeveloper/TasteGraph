"""User management: UC-1 register, UC-2 login, UC-3 view profile, UC-4 edit profile.

Passwords are hashed with bcrypt and the hash never leaves this module:
every query that returns a user uses PROFILE_FIELDS, which leaves it out.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

import bcrypt
from neo4j.exceptions import ConstraintError

from db.connection import run_read, run_write
from db.errors import ConflictError, NotFoundError, ValidationError

USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,30}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_NAME_LENGTH = 80
MAX_BIO_LENGTH = 240

# The public view of a user. password_hash is deliberately not in this list.
PROFILE_FIELDS = """
    username: u.username,
    name: u.name,
    email: u.email,
    bio: u.bio,
    source: u.source,
    member_since: left(coalesce(u.yelping_since, toString(u.created_at)), 10)
"""


# ---------- input checks shared by register and edit ----------

def normalize_username(username: Optional[str]) -> str:
    return (username or "").strip().lower()


def _clean_name(name: Optional[str]) -> str:
    name = (name or "").strip()
    if not name:
        raise ValidationError("Please enter your name.")
    if len(name) > MAX_NAME_LENGTH:
        raise ValidationError(f"Name must be at most {MAX_NAME_LENGTH} characters.")
    return name


def _clean_email(email: Optional[str]) -> str:
    email = (email or "").strip().lower()
    if not email:
        raise ValidationError("Please enter your email address.")
    if not EMAIL_PATTERN.match(email):
        raise ValidationError("Enter a valid email address, like you@example.com.")
    return email


def _clean_bio(bio: Optional[str]) -> Optional[str]:
    bio = (bio or "").strip()
    if len(bio) > MAX_BIO_LENGTH:
        raise ValidationError(f"Bio must be at most {MAX_BIO_LENGTH} characters.")
    return bio or None


def _check_password(password: Optional[str]) -> str:
    password = password or ""
    if len(password) < 8:
        raise ValidationError("Choose a password with at least 8 characters.")
    if not any(ch.isupper() for ch in password):
        raise ValidationError("Add at least one uppercase letter to your password.")
    if not any(not ch.isalnum() and not ch.isspace() for ch in password):
        raise ValidationError("Add at least one special symbol, such as !, #, or $.")
    return password


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# ---------- UC-1: User Registration ----------

def register_user(
    name: str, username: str, email: str, password: str, bio: Optional[str] = None,
    favorite_categories: Optional[list[str]] = None,
) -> Dict[str, Any]:
    """Create a new user. Raises ConflictError if the username is already taken."""
    name = _clean_name(name)
    username = normalize_username(username)
    if not username:
        raise ValidationError("Please choose a username.")
    if not USERNAME_PATTERN.match(username):
        raise ValidationError(
            "Usernames are 3-30 characters: lowercase letters, numbers and underscores."
        )
    email = _clean_email(email)
    bio = _clean_bio(bio)
    categories = list(dict.fromkeys(favorite_categories or []))
    if categories and len(categories) != 3:
        raise ValidationError("Pick three favorite categories, or leave the selection empty.")
    password_hash = hash_password(_check_password(password))

    if user_exists(username):
        raise ConflictError(f"The username @{username} is already taken. Please choose another.")
    try:
        rows = run_write(
            f"""
            CREATE (u:User {{
                user_id: randomUUID(), username: $username, name: $name, email: $email,
                bio: $bio, favorite_categories: $categories, password_hash: $password_hash, source: 'app', created_at: datetime()
            }})
            RETURN {{{PROFILE_FIELDS}}} AS user
            """,
            username=username, name=name, email=email, bio=bio, categories=categories, password_hash=password_hash,
        )
    except ConstraintError:
        # Two sign-ups raced for the same username; the uniqueness constraint stopped the second.
        raise ConflictError(f"The username @{username} is already taken. Please choose another.")
    return rows[0]["user"]


def user_exists(username: str) -> bool:
    rows = run_read(
        "RETURN EXISTS { MATCH (:User {username: $username}) } AS found",
        username=normalize_username(username),
    )
    return rows[0]["found"]


# ---------- UC-2: User Login ----------

def authenticate(username: str, password: str) -> Optional[Dict[str, Any]]:
    """Return the user's profile if the credentials are valid, otherwise None.

    An unknown username and a wrong password both return None, so the login
    screen does not reveal which usernames exist.
    """
    username = normalize_username(username)
    if not username or not password:
        return None
    rows = run_read(
        f"""
        MATCH (u:User {{username: $username}})
        RETURN u.password_hash AS password_hash, {{{PROFILE_FIELDS}}} AS user
        """,
        username=username,
    )
    if not rows or not rows[0]["password_hash"]:
        return None
    stored_hash = rows[0]["password_hash"].encode("utf-8")
    if not bcrypt.checkpw(password.encode("utf-8"), stored_hash):
        return None
    return rows[0]["user"]


# ---------- UC-3: View Profile ----------

def get_profile(username: str) -> Dict[str, Any]:
    """Profile details plus follower, following and review counts. Never the password."""
    rows = run_read(
        f"""
        MATCH (u:User {{username: $username}})
        RETURN {{{PROFILE_FIELDS},
                 followers: COUNT {{ (u)<-[:FOLLOWS]-(:User) }},
                 following: COUNT {{ (u)-[:FOLLOWS]->(:User) }},
                 reviews:   COUNT {{ (u)-[:WROTE]->(:Review) }}
               }} AS user
        """,
        username=normalize_username(username),
    )
    if not rows:
        raise NotFoundError(f"No user with the username @{normalize_username(username)}.")
    return rows[0]["user"]


# ---------- UC-4: Edit Profile ----------

def update_profile(username: str, name: str, email: str, bio: Optional[str]) -> Dict[str, Any]:
    """Update name, email and bio. The username is the key and is never changed."""
    name = _clean_name(name)
    email = _clean_email(email)
    bio = _clean_bio(bio)
    rows = run_write(
        f"""
        MATCH (u:User {{username: $username}})
        SET u.name = $name, u.email = $email, u.bio = $bio, u.updated_at = datetime()
        RETURN {{{PROFILE_FIELDS}}} AS user
        """,
        username=normalize_username(username), name=name, email=email, bio=bio,
    )
    if not rows:
        raise NotFoundError(f"No user with the username @{normalize_username(username)}.")
    return rows[0]["user"]
