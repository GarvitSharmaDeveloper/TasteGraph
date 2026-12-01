from pathlib import Path

import streamlit as st

st.set_page_config(page_title="TasteGraph | Discover", page_icon="🌱", layout="wide", initial_sidebar_state="collapsed")
root = Path(__file__).parent.parent
css = (root / "style.css").read_text(encoding="utf-8")
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
st.markdown("""
<style>
.discover-title { color: #376e45; font: 800 2.8rem 'Manrope', sans-serif; letter-spacing: -.06em; }
.discover-copy { color: #66736a; font-size: 1rem; margin-bottom: 1rem; }
.discover-card { min-height: 180px; padding: 1.1rem; margin: .4rem 0 1rem; border-radius: 20px; border: 1px solid #d7edcf; background: linear-gradient(145deg, #f0fbe9, #dcf1d3); box-shadow: 0 10px 24px rgba(75, 132, 69, .09); }
.discover-avatar { display: grid; place-items: center; width: 48px; height: 48px; margin-bottom: .7rem; border-radius: 50%; background: linear-gradient(135deg, #b6e89e, #78c884); font-size: 1.3rem; }
.discover-card h3 { margin: 0; color: #2e5137; font: 700 1.03rem 'Manrope', sans-serif; }
.discover-card p { margin: .35rem 0 0; color: #5e7663; font-size: .87rem; line-height: 1.45; }
.discover-tag { display: inline-block; margin-top: .65rem; color: #477253; font-size: .75rem; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

if "current_user" not in st.session_state:
    st.switch_page("first_screen.py")

st.markdown('<div class="brand"><span class="brand-mark">🍊</span> TasteGraph</div>', unsafe_allow_html=True)
st.markdown('<div class="discover-title">Discover</div>', unsafe_allow_html=True)
st.markdown('<div class="discover-copy">Find food lovers who share your appetite for something delicious.</div>', unsafe_allow_html=True)

people = [
    {"name": "Maya Chen", "bio": "Always searching for the perfect dumpling.", "emoji": "🥟", "popular": 97, "reason": "You both love trying new cuisines."},
    {"name": "Leo Martinez", "bio": "Weekend baker, weekday taco fan.", "emoji": "🌮", "popular": 84, "reason": "You both saved Mexican food spots."},
    {"name": "Ava Thompson", "bio": "Here for cozy soups and fresh pasta.", "emoji": "🍝", "popular": 72, "reason": "A nearby food lover with similar tastes."},
    {"name": "Noah Patel", "bio": "Rating every ramen spot in town.", "emoji": "🍜", "popular": 95, "reason": "You both have ramen on your favorites list."},
    {"name": "Sofia Nguyen", "bio": "Chasing bright flavors and good coffee.", "emoji": "☕", "popular": 68, "reason": "You both enjoy discovering local cafés."},
    {"name": "Ethan Brooks", "bio": "Big fan of spicy food and shared plates.", "emoji": "🌶️", "popular": 77, "reason": "You both like bold, spicy flavors."},
    {"name": "Zoe Kim", "bio": "Dessert first. Always.", "emoji": "🍰", "popular": 91, "reason": "You both have a sweet tooth."},
    {"name": "Miles Rivera", "bio": "Finding the best brunch one bite at a time.", "emoji": "🥑", "popular": 63, "reason": "You both follow brunch spots."},
]

query = st.text_input("Search users", placeholder="Search by name or food interest…", key="discover_search").strip().casefold()
filtered = [person for person in people if query in person["name"].casefold() or query in person["bio"].casefold()]
all_tab, popular_tab, recommendations_tab = st.tabs(["All users", "Popular users", "Friend recommendations"])

def show_people(matches, show_reason=False):
    if not matches:
        st.info("No users match that search. Try another name or food interest.")
        return
    columns = st.columns(3)
    for index, person in enumerate(matches):
        with columns[index % len(columns)]:
            extra = f'<span class="discover-tag">{person["reason"]}</span>' if show_reason else f'<span class="discover-tag">{person["popular"]} taste points</span>'
            st.markdown(f'<div class="discover-card"><div class="discover-avatar">{person["emoji"]}</div><h3>{person["name"]}</h3><p>{person["bio"]}</p>{extra}</div>', unsafe_allow_html=True)

with all_tab:
    show_people(filtered)
with popular_tab:
    popular_people = sorted(filtered, key=lambda person: person["popular"], reverse=True)
    show_people(popular_people)
with recommendations_tab:
    recommended = [person for person in filtered if person["name"] in {"Maya Chen", "Ava Thompson", "Sofia Nguyen", "Ethan Brooks"}]
    show_people(recommended, show_reason=True)

if st.button("← Back to home"):
    st.switch_page("pages/home_page.py")

