"""Discover page: UC-10 all users, UC-11 search, UC-12 popular users,
UC-9 friend recommendations. Every list has Follow buttons (UC-5)."""
import math

import streamlit as st

from db.discovery import (
    count_users, list_all_users, onboarding_suggestions, popular_users,
    recommendation_reason, recommend_friends, search_users,
)
from db.errors import TasteGraphError
from ui.common import USER_CARD_CSS, back_home_button, brand, require_login, show_page_message, setup_page, user_grid

PAGE_SIZE = 24

setup_page("Discover", "🌱", extra_css="""
.discover-title { color: #376e45; font: 800 2.8rem 'Manrope', sans-serif; letter-spacing: -.06em; }
.discover-copy { color: #66736a; font-size: 1rem; margin-bottom: 1rem; }
.discover-card { min-height: 180px; padding: 1.1rem; margin: .4rem 0 1rem; border-radius: 20px; border: 1px solid #d7edcf; background: linear-gradient(145deg, #f0fbe9, #dcf1d3); box-shadow: 0 10px 24px rgba(75, 132, 69, .09); }
.discover-avatar { display: grid; place-items: center; width: 48px; height: 48px; margin-bottom: .7rem; border-radius: 50%; background: linear-gradient(135deg, #b6e89e, #78c884); font-size: 1.3rem; }
.discover-card h3 { margin: 0; color: #2e5137; font: 700 1.03rem 'Manrope', sans-serif; }
.discover-card p { margin: .35rem 0 0; color: #5e7663; font-size: .87rem; line-height: 1.45; }
.discover-tag { display: inline-block; margin-top: .65rem; color: #477253; font-size: .75rem; font-weight: 700; }
""" + USER_CARD_CSS)
user = require_login()
viewer = user["username"]

brand()
st.markdown('<div class="discover-title">Discover</div>', unsafe_allow_html=True)
st.markdown('<div class="discover-copy">Find food lovers who share your appetite for something delicious.</div>', unsafe_allow_html=True)
back_home_button("back_home_top")
show_page_message()

all_tab, search_tab, popular_tab, recommendations_tab = st.tabs(
    ["All users", "Search users", "Popular users", "Friend recommendations"]
)

with all_tab:  # UC-10
    total = count_users()
    pages = max(1, math.ceil(total / PAGE_SIZE))
    page = st.number_input(f"Page (1-{pages})", min_value=1, max_value=pages, value=1, step=1, key="all_users_page")
    first = (page - 1) * PAGE_SIZE
    st.caption(f"Showing users {first + 1:,}-{min(first + PAGE_SIZE, total):,} of {total:,}, sorted by name.")
    user_grid(list_all_users(viewer, skip=first, limit=PAGE_SIZE), viewer, "all")

with search_tab:  # UC-11
    term = st.text_input("Search by name or username (full or partial)", placeholder="e.g. maya or demo_", key="search_term")
    if term.strip():
        try:
            results = search_users(viewer, term)
        except TasteGraphError as error:
            st.error(str(error))
        else:
            if results["total"] == 0:
                st.info("No users match that search. Try another name or username.")
            else:
                shown = len(results["users"])
                st.caption(f"{results['total']:,} users match \"{term.strip()}\"" + (f"; showing the first {shown}." if shown < results["total"] else "."))
                user_grid(results["users"], viewer, "search")

with popular_tab:  # UC-12
    st.caption("The most-followed users, ranked by follower count.")
    ranked = popular_users(viewer, limit=21)
    user_grid(ranked, viewer, "popular", notes=lambda u: f"#{ranked.index(u) + 1} most followed")

with recommendations_tab:  # UC-9
    st.caption("People followed by the people you follow (exactly two hops: you → A → B). "
               "Excludes you and anyone you already follow.")
    recommendations = recommend_friends(viewer)
    if recommendations["total"] == 0:
        st.info("No eligible two-hop connections yet. Follow a few people, then check back here.")
    else:
        shown = len(recommendations["users"])
        st.caption(f"{recommendations['total']:,} people found" + (f"; showing the top {shown} by hybrid score." if shown < recommendations["total"] else "."))
        user_grid(
            recommendations["users"], viewer, "recs",
            notes=recommendation_reason,
        )

    starters = onboarding_suggestions(viewer)
    if starters:
        st.subheader("People who like your favorite categories")
        st.caption("Based on the categories you picked at signup. PageRank breaks ties.")
        user_grid(starters, viewer, "starter", notes=lambda u:
                  f"Rated {u['matches']} matching places 4+ stars · {', '.join(u['categories'])}")
