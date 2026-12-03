"""Database layer: every Cypher query the TasteGraph app runs lives in this package.

Modules by use case:
    users.py      UC-1 register, UC-2 login, UC-3 view profile, UC-4 edit profile
    social.py     UC-5 follow, UC-6 unfollow, UC-7 following/followers,
                  UC-8 mutual connections, UC-13 degrees of separation
    discovery.py  UC-9 friend recommendations, UC-10 all users,
                  UC-11 search, UC-12 popular users
    businesses.py restaurant browsing and reviews (extra feature)
"""
