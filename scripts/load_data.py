"""Load the cleaned Yelp data into Neo4j.

Usage (from the project root, with Neo4j running):
    python -m scripts.load_data            # load into an empty database
    python -m scripts.load_data --reset    # delete everything first, then load

Input: data/cleaned_*.jsonl, produced by the team's cleaning step.

What comes from Yelp and what this script generates (the report must say so):
    From Yelp:       user ids, first names, yelping_since, review/fan counts, friendships,
                     businesses, categories, cities, reviews.
    Synthetic:       username (readable, derived from name + id), email
                     (<username>@example.com) and one shared demo password for every
                     imported user; City nodes with normalized names; five demo
                     accounts and their one-way follows (source = 'synthetic_demo').
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import time
from pathlib import Path
from typing import Dict, Iterable, Iterator, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from db.connection import NEO4J_DATABASE, get_driver  # noqa: E402
from db.users import hash_password  # noqa: E402
from scripts.refresh_pagerank import refresh_pagerank  # noqa: E402

DATA_DIR = PROJECT_ROOT / "data"
DEMO_PASSWORD = "TasteGraph#2026"  # documented in the README; never shown in the app

SCHEMA = [
    "CREATE CONSTRAINT user_id IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS UNIQUE",
    "CREATE CONSTRAINT user_username IF NOT EXISTS FOR (u:User) REQUIRE u.username IS UNIQUE",
    "CREATE CONSTRAINT business_id IF NOT EXISTS FOR (b:Business) REQUIRE b.business_id IS UNIQUE",
    "CREATE CONSTRAINT review_id IF NOT EXISTS FOR (r:Review) REQUIRE r.review_id IS UNIQUE",
    "CREATE CONSTRAINT category_name IF NOT EXISTS FOR (c:Category) REQUIRE c.name IS UNIQUE",
    "CREATE CONSTRAINT city_id IF NOT EXISTS FOR (c:City) REQUIRE c.city_id IS UNIQUE",
    "CREATE INDEX user_name IF NOT EXISTS FOR (u:User) ON (u.name)",
    "CREATE INDEX review_date IF NOT EXISTS FOR (r:Review) ON (r.date)",
    "CREATE INDEX business_stars IF NOT EXISTS FOR (b:Business) ON (b.stars)",
]

LOAD_USERS = """
UNWIND $rows AS row
MERGE (u:User {user_id: row.user_id})
SET u.username = row.username, u.name = row.name, u.email = row.email, u.bio = row.bio,
    u.password_hash = $password_hash, u.yelping_since = row.yelping_since,
    u.yelp_review_count = row.yelp_review_count, u.yelp_fans = row.yelp_fans,
    u.source = row.source
"""

LOAD_CITIES = """
UNWIND $rows AS row
MERGE (c:City {city_id: row.city_id})
SET c.name = row.name, c.state = row.state
"""

LOAD_BUSINESSES = """
UNWIND $rows AS row
MERGE (b:Business {business_id: row.business_id})
SET b.name = row.name, b.stars = row.yelp_stars, b.review_count = row.yelp_review_count,
    b.latitude = row.latitude, b.longitude = row.longitude, b.is_open = row.is_open = 1,
    b.source = row.source
WITH b, row
MATCH (city:City {city_id: row.city_id})
MERGE (b)-[:LOCATED_IN]->(city)
WITH b, row
UNWIND row.categories AS category_name
MERGE (cat:Category {name: category_name})
MERGE (b)-[:IN_CATEGORY]->(cat)
"""

# CREATE (not MERGE) is safe here: the input has no duplicate pairs and the
# loader starts from an empty database (or --reset), so it is much faster.
LOAD_FOLLOWS = """
UNWIND $rows AS row
MATCH (a:User {user_id: row.from_user_id})
MATCH (b:User {user_id: row.to_user_id})
CREATE (a)-[:FOLLOWS {source: row.source}]->(b)
"""

LOAD_REVIEWS = """
UNWIND $rows AS row
MATCH (u:User {user_id: row.user_id})
MATCH (b:Business {business_id: row.business_id})
CREATE (u)-[:WROTE]->(r:Review {
    review_id: row.review_id, stars: toInteger(row.stars), text: row.text,
    date: localdatetime(replace(row.date, ' ', 'T')), useful: row.useful, source: row.source
})-[:REVIEWS]->(b)
"""

# Five synthetic accounts with ONE-WAY follows. Every Yelp friendship is mutual,
# so these make the direction of FOLLOWS visible in UC-5..UC-9 and UC-13.
DEMO_USERS = [
    ("demo_maya", "Maya Chen", "Always searching for the perfect dumpling."),
    ("demo_leo", "Leo Martinez", "Weekend baker, weekday taco fan."),
    ("demo_ava", "Ava Thompson", "Here for cozy soups and fresh pasta."),
    ("demo_noah", "Noah Patel", "Rating every ramen spot in town."),
    ("demo_sofia", "Sofia Nguyen", "Chasing bright flavors and good coffee."),
]
DEMO_FOLLOWS = [
    ("demo_maya", "demo_leo"),
    ("demo_maya", "demo_ava"),
    ("demo_leo", "demo_noah"),    # maya -> leo -> noah and maya -> ava -> noah:
    ("demo_ava", "demo_noah"),    # noah is recommended to maya once (UC-9)
    ("demo_sofia", "demo_maya"),  # maya has a follower she doesn't follow back (UC-7)
    ("demo_sofia", "demo_leo"),   # maya and sofia both follow leo (UC-8)
    ("demo_noah", "@top1"),       # maya -> leo -> noah -> top1: 3 degrees (UC-13)
    ("demo_ava", "@top2"),        # top2 is a 2-hop recommendation for maya (UC-9)
]


def read_jsonl(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def batches(rows: Iterable[dict], size: int) -> Iterator[List[dict]]:
    batch: List[dict] = []
    for row in rows:
        batch.append(row)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def readable_usernames(users: List[dict]) -> Dict[str, str]:
    """Map Yelp user_id -> a short unique username such as 'walker_qvc8'."""
    taken = {name for name, _, _ in DEMO_USERS}
    result = {}
    for user in users:
        base = re.sub(r"[^a-z0-9]", "", (user["name"] or "").lower())[:15] or "user"
        id_part = re.sub(r"[^a-z0-9]", "", user["user_id"].lower())
        length = 4
        candidate = f"{base}_{id_part[:length]}"
        while candidate in taken:
            length += 1
            candidate = f"{base}_{id_part[:length]}" if length <= len(id_part) else f"{base}_{len(taken)}"
        taken.add(candidate)
        result[user["user_id"]] = candidate
    return result


def city_key(city: str, state: str) -> str:
    return f"{' '.join(city.split()).lower()}|{state.strip().upper()}"


class Loader:
    def __init__(self, batch_size: int):
        self.driver = get_driver()
        self.batch_size = batch_size

    def run(self, query: str, **params):
        records, _, _ = self.driver.execute_query(query, parameters_=params, database_=NEO4J_DATABASE)
        return [record.data() for record in records]

    def load_in_batches(self, label: str, query: str, rows: Iterable[dict], **params) -> int:
        start, total = time.time(), 0
        for batch in batches(rows, self.batch_size):
            self.run(query, rows=batch, **params)
            total += len(batch)
            print(f"\r  {label}: {total:,}", end="", flush=True)
        print(f"\r  {label}: {total:,} in {time.time() - start:.1f}s")
        return total

    def reset(self) -> None:
        print("Deleting existing data...")
        # Relationships first, then nodes, in small batches: one big DETACH DELETE
        # of ~800k relationships exceeds Neo4j's transaction memory limit.
        with self.driver.session(database=NEO4J_DATABASE) as session:
            session.run("MATCH ()-[r]->() CALL (r) { DELETE r } IN TRANSACTIONS OF 20000 ROWS").consume()
            session.run("MATCH (n) CALL (n) { DELETE n } IN TRANSACTIONS OF 20000 ROWS").consume()

    def ensure_empty(self) -> None:
        if self.run("MATCH (n) RETURN count(n) > 0 AS has_data")[0]["has_data"]:
            sys.exit("The database already has data. Re-run with --reset to replace it.")

    def create_schema(self) -> None:
        print("Creating constraints and indexes...")
        for statement in SCHEMA:
            self.run(statement)
        self.run("CALL db.awaitIndexes(300)")


def prepare_users(data_dir: Path) -> List[dict]:
    users = list(read_jsonl(data_dir / "cleaned_users.jsonl"))
    usernames = readable_usernames(users)
    for user in users:
        user["username"] = usernames[user["user_id"]]
        user["email"] = f"{user['username']}@example.com"
    return users


def prepare_businesses(data_dir: Path):
    businesses = list(read_jsonl(data_dir / "cleaned_businesses.jsonl"))
    spellings: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for business in businesses:
        key = city_key(business["city"], business["state"])
        business["city_id"] = key
        spellings[key][" ".join(business["city"].split())] += 1
    cities = [
        {"city_id": key, "name": counter.most_common(1)[0][0], "state": key.split("|")[1]}
        for key, counter in spellings.items()
    ]
    return businesses, cities


def load_demo_accounts(loader: Loader, password_hash: str) -> None:
    rows = [
        {"username": u, "name": n, "bio": b, "email": f"{u}@example.com"} for u, n, b in DEMO_USERS
    ]
    loader.run(
        """
        UNWIND $rows AS row
        MERGE (u:User {username: row.username})
        ON CREATE SET u.user_id = randomUUID(), u.created_at = datetime()
        SET u.name = row.name, u.bio = row.bio, u.email = row.email,
            u.password_hash = $password_hash, u.source = 'synthetic_demo'
        """,
        rows=rows, password_hash=password_hash,
    )
    top = loader.run(
        """
        MATCH (u:User {source: 'yelp'})
        RETURN u.username AS username ORDER BY COUNT { (u)<-[:FOLLOWS]-() } DESC, u.username LIMIT 2
        """
    )
    placeholders = {"@top1": top[0]["username"], "@top2": top[1]["username"]}
    follows = [
        {"from": src, "to": placeholders.get(dst, dst)} for src, dst in DEMO_FOLLOWS
    ]
    loader.run(
        """
        UNWIND $rows AS row
        MATCH (a:User {username: row.from}), (b:User {username: row.to})
        MERGE (a)-[f:FOLLOWS]->(b)
        ON CREATE SET f.source = 'synthetic_demo', f.since = datetime()
        """,
        rows=follows,
    )
    print(f"  demo accounts: {len(rows)}, demo follows: {len(follows)} "
          f"(top Yelp users used: {placeholders['@top1']}, {placeholders['@top2']})")


def print_summary(loader: Loader) -> None:
    nodes = loader.run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count ORDER BY count DESC")
    rels = loader.run("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS count ORDER BY count DESC")
    print("\nFinal database size")
    for row in nodes:
        print(f"  (:{row['label']}) {row['count']:>10,}")
    print(f"  nodes total      {sum(r['count'] for r in nodes):>10,}")
    for row in rels:
        print(f"  [:{row['type']}] {row['count']:>10,}")
    print(f"  relationships total {sum(r['count'] for r in rels):>7,}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--reset", action="store_true", help="delete all existing data first")
    parser.add_argument("--batch-size", type=int, default=5000)
    args = parser.parse_args()

    loader = Loader(args.batch_size)
    if args.reset:
        loader.reset()
    else:
        loader.ensure_empty()
    loader.create_schema()

    print("Loading data...")
    password_hash = hash_password(DEMO_PASSWORD)  # one shared hash: bcrypt is slow by design
    users = prepare_users(args.data_dir)
    loader.load_in_batches("users", LOAD_USERS, users, password_hash=password_hash)
    businesses, cities = prepare_businesses(args.data_dir)
    loader.load_in_batches("cities", LOAD_CITIES, cities)
    loader.load_in_batches("businesses", LOAD_BUSINESSES, businesses)
    loader.load_in_batches("follows", LOAD_FOLLOWS, read_jsonl(args.data_dir / "cleaned_follows.jsonl"))
    loader.load_in_batches("reviews", LOAD_REVIEWS, read_jsonl(args.data_dir / "cleaned_reviews.jsonl"))
    load_demo_accounts(loader, password_hash)
    refresh_pagerank()
    print_summary(loader)


if __name__ == "__main__":
    main()
