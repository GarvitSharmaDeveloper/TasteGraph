from pathlib import Path
import random

import streamlit as st

st.set_page_config(
    page_title="TasteGraph | Your Network",
    page_icon="🔵",
    layout="wide",
    initial_sidebar_state="collapsed",
)

root = Path(__file__).parent.parent
css = (root / "style.css").read_text(encoding="utf-8")
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
st.markdown(
    """
    <style>
    .network-page-title { color: #2354a8; font: 800 2.7rem 'Manrope', sans-serif; letter-spacing: -.06em; }
    .network-page-copy { color: #666879; font-size: 1.05rem; margin-bottom: 1.5rem; }
    .network-person { background: linear-gradient(145deg, #eaf4ff, #d7e9ff); border: 1px solid #c6ddfa; border-radius: 20px; padding: 1.25rem; margin: .4rem 0 1rem; box-shadow: 0 10px 25px rgba(46, 105, 180, .09); }
    .network-avatar { display: grid; place-items: center; width: 54px; height: 54px; border-radius: 50%; background: linear-gradient(135deg, #68b5ff, #426de0); color: white; font-size: 1.35rem; margin-bottom: .85rem; }
    .network-person h3 { margin: 0; color: #233957; font: 700 1.05rem 'Manrope', sans-serif; }
    .network-person p { margin: .35rem 0 0; color: #58708f; font-size: .88rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "current_user" not in st.session_state:
    st.switch_page("first_screen.py")

st.markdown('<div class="brand"><span class="brand-mark">🍊</span> TasteGraph</div>', unsafe_allow_html=True)
st.markdown('<div class="network-page-title">Your Network</div>', unsafe_allow_html=True)
st.markdown('<div class="network-page-copy">Meet fellow food lovers and discover what they’re craving.</div>', unsafe_allow_html=True)

if st.button("← Back to home"):
    st.switch_page("pages/home_page.py")

people = [
    ("Maya Chen", "Always searching for the perfect dumpling.", "🥟"),
    ("Leo Martinez", "Weekend baker, weekday taco fan.", "🌮"),
    ("Ava Thompson", "Here for cozy soups and fresh pasta.", "🍝"),
    ("Noah Patel", "Rating every ramen spot in town.", "🍜"),
    ("Sofia Nguyen", "Chasing bright flavors and good coffee.", "☕"),
    ("Ethan Brooks", "Big fan of spicy food and shared plates.", "🌶️"),
    ("Zoe Kim", "Dessert first. Always.", "🍰"),
    ("Miles Rivera", "Finding the best brunch one bite at a time.", "🥑"),
]
selected_people = random.sample(people, k=len(people))
columns = st.columns(4)
for index, (person_name, bio, emoji) in enumerate(selected_people):
    with columns[index % 4]:
        st.markdown(
            f'<div class="network-person"><div class="network-avatar">{emoji}</div><h3>{person_name}</h3><p>{bio}</p></div>',
            unsafe_allow_html=True,
        )

