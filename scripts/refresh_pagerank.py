"""Refresh the PageRank snapshot used to break ties in new-user suggestions."""
from db.connection import run_read, run_write


def refresh_pagerank():
    rows = run_read("""
        MATCH (u:User) OPTIONAL MATCH (u)-[:FOLLOWS]->(v:User)
        RETURN u.username AS username, collect(DISTINCT v.username) AS targets
    """)
    n = len(rows)
    if not n:
        return
    index = {r["username"]: i for i, r in enumerate(rows)}
    incoming = [[] for _ in rows]
    degree = []
    for i, row in enumerate(rows):
        degree.append(len(row["targets"]))
        for target in row["targets"]:
            incoming[index[target]].append(i)
    rank = [1 / n] * n
    for _ in range(100):
        base = (0.15 + 0.85 * sum(v for v, d in zip(rank, degree) if not d)) / n
        share = [v / max(d, 1) for v, d in zip(rank, degree)]
        updated = [base + 0.85 * sum(share[j] for j in parents) for parents in incoming]
        change = sum(abs(a - b) for a, b in zip(updated, rank))
        rank = updated
        if change < 1e-10:
            break
    run_write("""
        UNWIND $rows AS row MATCH (u:User {username: row.username}) SET u.pagerank = row.rank
    """, rows=[{"username": row["username"], "rank": rank[i]} for i, row in enumerate(rows)])


if __name__ == "__main__":
    refresh_pagerank()
