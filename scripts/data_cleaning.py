#!/usr/bin/env python3
"""Rebuild the TasteGraph sample from Yelp's original JSON Lines files.

Usage:
    python3 rebuild_tastegraph_dataset.py /path/to/yelp_dataset.tar /path/to/output
    python3 rebuild_tastegraph_dataset.py /path/to/extracted-json /path/to/output

Requires only Python's standard library. The output directory must not exist.
Imported Yelp accounts have no passwords or email addresses; the application
must keep registration/login for new accounts separate from demo access.
"""

import argparse
from collections import Counter
import hashlib
import heapq
import json
from pathlib import Path
import sqlite3
import tarfile
import tempfile


FILES = {
    "business": "yelp_academic_dataset_business.json",
    "review": "yelp_academic_dataset_review.json",
    "user": "yelp_academic_dataset_user.json",
}
INCLUDE = {
    "Restaurants", "Fast Food", "Cafes", "Coffee & Tea", "Bakeries",
    "Desserts", "Ice Cream & Frozen Yogurt", "Juice Bars & Smoothies",
    "Donuts", "Bubble Tea", "Tea Rooms", "Food Trucks", "Food Stands",
}
EXCLUDE = {
    "Bars", "Pubs", "Breweries", "Brewpubs", "Wineries",
    "Wine Bars", "Cocktail Bars", "Beer Bar", "Nightlife",
}
TARGET_USERS = 5_000
SEED_USERS = 50
REVIEW_BYTE_LIMIT = 99_000_000
REVIEW_SEED = "tastegraph-review-sample-v1"
SOURCE_URL = "https://business.yelp.com/data/resources/open-dataset/"


def lines(source, kind):
    """Yield one source JSON object at a time, without unpacking the archive."""
    name = FILES[kind]
    if source.is_dir():
        matches = list(source.rglob(name))
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {name} under {source}; found {len(matches)}")
        with matches[0].open("rb") as stream:
            yield from stream
    else:
        with tarfile.open(source, "r|*") as archive:
            for member in archive:
                if member.isfile() and Path(member.name).name == name:
                    stream = archive.extractfile(member)
                    if stream is None:
                        break
                    yield from stream
                    return
        raise ValueError(f"Missing {name} in {source}")


def categories(business):
    return {part.strip() for part in (business.get("categories") or "").split(",")}


def friends(user):
    raw = user.get("friends") or ""
    values = raw.split(",") if isinstance(raw, str) else raw
    return {v.strip() for v in values if isinstance(v, str) and v.strip() and v.strip() != "None"}


def write_json(file, record):
    file.write(json.dumps(record, ensure_ascii=False) + "\n")


def file_stats(path):
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        for line in stream:
            count += 1
            digest.update(line)
    return {"records": count, "bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def review_rank(review_id):
    return hashlib.sha256(f"{REVIEW_SEED}:{review_id}".encode()).digest()


def build(source, output):
    if not source.exists():
        raise FileNotFoundError(source)
    if output.exists():
        raise FileExistsError(f"Output exists; choose a new directory: {output}")

    # First business pass: exact category sets and the six most-reviewed closed
    # examples, as used for the original TasteGraph sample.
    open_ids = set()
    philly_open_ids = set()
    top_closed = []
    for line in lines(source, "business"):
        business = json.loads(line)
        cats = categories(business)
        if not cats & INCLUDE or cats & EXCLUDE:
            continue
        business_id = business["business_id"]
        if business.get("is_open") == 1:
            open_ids.add(business_id)
            if (business.get("city") or "").strip().casefold() == "philadelphia":
                philly_open_ids.add(business_id)
        else:
            entry = (
                int(business.get("review_count") or 0), business_id,
                business.get("name") or "", business.get("city") or "",
            )
            if len(top_closed) < 6:
                heapq.heappush(top_closed, entry)
            else:
                heapq.heappushpop(top_closed, entry)
    if len(top_closed) < 6:
        raise ValueError("Fewer than six eligible closed businesses")
    closed_ids = {item[1] for item in top_closed}
    eligible_businesses = open_ids | closed_ids
    philly_businesses = philly_open_ids | {
        item[1] for item in top_closed if item[3].strip().casefold() == "philadelphia"
    }

    # Review counts are indexed on disk so the original multi-million-row file
    # need not be held in memory. Counts only include eligible food businesses.
    with tempfile.TemporaryDirectory(prefix="tastegraph-work-") as temp:
        db = sqlite3.connect(str(Path(temp) / "counts.sqlite"))
        db.execute("CREATE TABLE counts (user_id TEXT PRIMARY KEY, total INTEGER NOT NULL, philly INTEGER NOT NULL)")
        pending = Counter()

        def flush():
            if pending:
                with db:
                    db.executemany(
                        "INSERT INTO counts VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
                        "total=total+excluded.total, philly=philly+excluded.philly",
                        ((uid, pair[0], pair[1]) for uid, pair in pending.items()),
                    )
                pending.clear()

        for line_number, line in enumerate(lines(source, "review"), 1):
            review = json.loads(line)
            bid, uid = review.get("business_id"), review.get("user_id")
            if bid in eligible_businesses and uid:
                total, philly = pending.get(uid, (0, 0))
                pending[uid] = (total + 1, philly + int(bid in philly_businesses))
            if line_number % 50_000 == 0:
                flush()
        flush()

        candidates = dict(db.execute("SELECT user_id, philly FROM counts WHERE philly >= 20"))
        top_seeds = []
        for line in lines(source, "user"):
            user = json.loads(line)
            uid = user.get("user_id")
            if uid not in candidates:
                continue
            entry = (int(user.get("fans") or 0), candidates[uid], uid, user.get("name") or "")
            if len(top_seeds) < SEED_USERS:
                heapq.heappush(top_seeds, entry)
            else:
                heapq.heappushpop(top_seeds, entry)
        if len(top_seeds) != SEED_USERS:
            raise ValueError("Not enough Philadelphia seed users")
        seed_ids = {entry[2] for entry in top_seeds}

        nominations = Counter()
        for line in lines(source, "user"):
            user = json.loads(line)
            if user.get("user_id") in seed_ids:
                nominations.update(friends(user) - seed_ids)

        ranked = []
        ids = sorted(nominations)
        for start in range(0, len(ids), 900):
            chunk = ids[start:start + 900]
            placeholders = ",".join("?" for _ in chunk)
            ranked.extend(
                (-nominations[uid], -total, uid)
                for uid, total in db.execute(
                    f"SELECT user_id, total FROM counts WHERE user_id IN ({placeholders}) AND total >= 1",
                    chunk,
                )
            )
        ranked.sort()
        if len(ranked) < TARGET_USERS - SEED_USERS:
            raise ValueError("Not enough eligible first-hop users")
        chosen = {entry[2] for entry in ranked[:TARGET_USERS - SEED_USERS]}
        selected_users = seed_ids | chosen
        db.close()

        # Preserve the original source order and JSON field ordering of the
        # cleaning steps. Yelp's source counts are labelled as Yelp totals.
        output.mkdir(parents=True)
        found_users = set()
        follow_count = 0
        with (output / "cleaned_users.jsonl").open("w", encoding="utf-8") as users_out, \
             (output / "cleaned_follows.jsonl").open("w", encoding="utf-8") as follows_out:
            for line in lines(source, "user"):
                user = json.loads(line)
                uid = user.get("user_id")
                if uid not in selected_users:
                    continue
                if uid in found_users:
                    raise ValueError(f"Duplicate user ID: {uid}")
                write_json(users_out, {
                    "user_id": uid, "username": "yelp_" + uid,
                    "name": user.get("name") or "Yelp user", "email": None, "bio": None,
                    "yelping_since": user.get("yelping_since"),
                    "yelp_review_count": user.get("review_count"),
                    "yelp_fans": user.get("fans"), "source": "yelp",
                })
                found_users.add(uid)
                for target in sorted(friends(user) & selected_users):
                    if target != uid:
                        write_json(follows_out, {
                            "from_user_id": uid, "to_user_id": target,
                            "source": "yelp_friendship",
                        })
                        follow_count += 1
        if found_users != selected_users:
            raise ValueError(f"Missing {len(selected_users - found_users)} selected users")

        # Build the original, untrimmed review set in scratch. We then retain
        # one hash-ranked review for each user and business, and randomly fill
        # the byte budget by the same stable hash order.
        full_review_path = Path(temp) / "full_reviews.jsonl"
        referenced_businesses = set()
        with full_review_path.open("w", encoding="utf-8") as full:
            for line in lines(source, "review"):
                review = json.loads(line)
                if review.get("user_id") not in selected_users or review.get("business_id") not in eligible_businesses:
                    continue
                referenced_businesses.add(review["business_id"])
                write_json(full, {
                    "review_id": review["review_id"], "user_id": review["user_id"],
                    "business_id": review["business_id"], "stars": review.get("stars"),
                    "date": review.get("date"), "text": review.get("text"),
                    "useful": review.get("useful"), "source": "yelp",
                })

        best_user, best_business = {}, {}
        review_metadata = []
        seen_review_ids = set()
        with full_review_path.open("rb") as full:
            for line in full:
                review = json.loads(line)
                rid = review["review_id"]
                if rid in seen_review_ids:
                    raise ValueError(f"Duplicate review ID: {rid}")
                seen_review_ids.add(rid)
                entry = (review_rank(rid), rid, review["user_id"], review["business_id"], len(line))
                review_metadata.append(entry)
                uid, bid = entry[2], entry[3]
                if uid not in best_user or entry[:2] < best_user[uid][:2]:
                    best_user[uid] = entry
                if bid not in best_business or entry[:2] < best_business[bid][:2]:
                    best_business[bid] = entry
        if len(best_user) != TARGET_USERS:
            raise ValueError("Some selected users have no qualifying review")
        selected_reviews = {e[1] for e in best_user.values()} | {e[1] for e in best_business.values()}
        size = sum(e[4] for e in review_metadata if e[1] in selected_reviews)
        if size > REVIEW_BYTE_LIMIT:
            raise ValueError("Coverage reviews exceed review byte limit")
        for entry in sorted(review_metadata):
            if entry[1] not in selected_reviews and size + entry[4] <= REVIEW_BYTE_LIMIT:
                selected_reviews.add(entry[1])
                size += entry[4]

        kept_businesses = set()
        kept_users = set()
        with full_review_path.open("rb") as full, (output / "cleaned_reviews.jsonl").open("wb") as out:
            for line in full:
                review = json.loads(line)
                if review["review_id"] in selected_reviews:
                    out.write(line)
                    kept_businesses.add(review["business_id"])
                    kept_users.add(review["user_id"])
        if (output / "cleaned_reviews.jsonl").stat().st_size != size:
            raise ValueError("Review byte count mismatch")
        if kept_businesses != referenced_businesses or kept_users != selected_users:
            raise ValueError("Reduced reviews lost a business or user")

        selected_businesses = referenced_businesses | closed_ids
        found_businesses = set()
        with (output / "cleaned_businesses.jsonl").open("w", encoding="utf-8") as businesses_out:
            for line in lines(source, "business"):
                business = json.loads(line)
                bid = business.get("business_id")
                if bid not in selected_businesses:
                    continue
                if bid in found_businesses:
                    raise ValueError(f"Duplicate business ID: {bid}")
                write_json(businesses_out, {
                    "business_id": bid, "name": business.get("name"),
                    "city": business.get("city"), "state": business.get("state"),
                    "latitude": business.get("latitude"), "longitude": business.get("longitude"),
                    "categories": [c.strip() for c in (business.get("categories") or "").split(",") if c.strip()],
                    "is_open": business.get("is_open"), "yelp_stars": business.get("stars"),
                    "yelp_review_count": business.get("review_count"), "source": "yelp",
                })
                found_businesses.add(bid)
        if found_businesses != selected_businesses:
            raise ValueError("Selected businesses not found in source")

        stats = {name: file_stats(output / name) for name in (
            "cleaned_users.jsonl", "cleaned_businesses.jsonl",
            "cleaned_reviews.jsonl", "cleaned_follows.jsonl",
        )}
        assert stats["cleaned_users.jsonl"]["records"] == TARGET_USERS
        assert stats["cleaned_follows.jsonl"]["records"] == follow_count
        assert stats["cleaned_reviews.jsonl"]["bytes"] == size
        manifest = {
            "source": "Yelp Open Dataset", "source_url": SOURCE_URL,
            "sampling": "50 Philadelphia seed users; 4,950 eligible first-hop users",
            "business_filter": "Food places; alcohol/nightlife categories excluded",
            "closed_businesses_retained": 6,
            "review_text": "Full original text retained for sampled reviews",
            "generated_fields": ["Imported usernames use 'yelp_' plus the original user_id"],
            "imported_user_credentials": "No email or password supplied by Yelp",
            "friendship_mapping": "Each listed Yelp friend becomes a directed FOLLOWS record; imported friendships are reciprocal",
            "files": stats,
            "review_sampling": {
                "method": "One hash-ranked review per user and business, then hash-ranked random fill",
                "seed": REVIEW_SEED, "byte_limit": REVIEW_BYTE_LIMIT,
                "original_reviews": len(review_metadata),
                "retained_reviews": len(selected_reviews), "full_text_retained": True,
            },
        }
        (output / "dataset_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({name: info["records"] for name, info in stats.items()}, indent=2))
        print(f"Review bytes: {size:,}; output: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Yelp .tar archive or directory with original JSON files")
    parser.add_argument("output", type=Path, help="New output directory; must not already exist")
    args = parser.parse_args()
    build(args.source.expanduser().resolve(), args.output.expanduser().resolve())


if __name__ == "__main__":
    main()
