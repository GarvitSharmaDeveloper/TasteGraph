from pathlib import Path

import streamlit as st

st.set_page_config(page_title="TasteGraph | Restaurants", page_icon="🍽️", layout="wide", initial_sidebar_state="collapsed")
root = Path(__file__).parent.parent
css = (root / "style.css").read_text(encoding="utf-8")
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
st.markdown("""
<style>
.restaurant-title { color: #a95b43; font: 800 2.8rem 'Manrope', sans-serif; letter-spacing: -.06em; }
.restaurant-copy { color: #756a67; font-size: 1rem; margin-bottom: 1rem; }
.restaurant-card { min-height: 195px; padding: 1.15rem; margin: .4rem 0 1rem; border-radius: 20px; border: 1px solid #f2d9c9; background: linear-gradient(145deg, #fff5e9, #ffe5d5); box-shadow: 0 10px 24px rgba(176, 102, 68, .09); }
.restaurant-emoji { display: grid; place-items: center; width: 48px; height: 48px; margin-bottom: .7rem; border-radius: 50%; background: #fffaf3; font-size: 1.35rem; }
.restaurant-card h3 { margin: 0; color: #674335; font: 700 1.03rem 'Manrope', sans-serif; }
.restaurant-meta { margin: .3rem 0 0; color: #aa694f; font-size: .78rem; font-weight: 700; }
.restaurant-card p { margin: .45rem 0 0; color: #77665e; font-size: .87rem; line-height: 1.45; }
</style>
""", unsafe_allow_html=True)

if "current_user" not in st.session_state:
    st.switch_page("first_screen.py")

st.markdown('<div class="brand"><span class="brand-mark">🍊</span> TasteGraph</div>', unsafe_allow_html=True)
st.markdown('<div class="restaurant-title">Restaurants</div>', unsafe_allow_html=True)
st.markdown('<div class="restaurant-copy">A few delicious ideas for wherever your appetite takes you.</div>', unsafe_allow_html=True)

restaurants = [
    {"name": "Lemon & Thyme", "cuisine": "Mediterranean", "price": "$$", "emoji": "🍊", "description": "Bright plates, fresh herbs, and shareable mezze."},
    {"name": "Little Ember", "cuisine": "Korean", "price": "$$", "emoji": "🔥", "description": "Comforting bowls, sizzling barbecue, and banchan."},
    {"name": "Taco Lantern", "cuisine": "Mexican", "price": "$", "emoji": "🌮", "description": "Colorful tacos with slow-cooked fillings and house salsa."},
    {"name": "Nori & Noodle", "cuisine": "Japanese", "price": "$$", "emoji": "🍜", "description": "A cozy stop for ramen, rice bowls, and hand rolls."},
    {"name": "Cedar Oven", "cuisine": "Lebanese", "price": "$$", "emoji": "🫓", "description": "Warm pita, smoky dips, and generous family-style plates."},
    {"name": "Curry Garden", "cuisine": "Indian", "price": "$$", "emoji": "🍛", "description": "Aromatic curries, fragrant rice, and plenty of spice."},
    {"name": "Sunday Table", "cuisine": "Brunch", "price": "$$", "emoji": "🥞", "description": "Pancakes, seasonal fruit, and leisurely weekend favorites."},
    {"name": "Moss & Maple", "cuisine": "Vegetarian", "price": "$$", "emoji": "🥬", "description": "Colorful plant-forward bowls and satisfying comfort food."},
]

cuisines = ["All cuisines"] + sorted({restaurant["cuisine"] for restaurant in restaurants})
selected_cuisine = st.selectbox("Filter by cuisine", cuisines)
visible_restaurants = restaurants if selected_cuisine == "All cuisines" else [restaurant for restaurant in restaurants if restaurant["cuisine"] == selected_cuisine]
columns = st.columns(3)
for index, restaurant in enumerate(visible_restaurants):
    with columns[index % len(columns)]:
        st.markdown(
            f'<div class="restaurant-card"><div class="restaurant-emoji">{restaurant["emoji"]}</div><h3>{restaurant["name"]}</h3><div class="restaurant-meta">{restaurant["cuisine"]} · {restaurant["price"]}</div><p>{restaurant["description"]}</p></div>',
            unsafe_allow_html=True,
        )

if st.button("← Back to home"):
    st.switch_page("pages/home_page.py")

