"""Restaurants page: browse real Yelp businesses, read and write reviews (extra feature)."""
import streamlit as st

from db.businesses import add_review, find_businesses, latest_reviews, list_categories, list_cities
from db.errors import TasteGraphError
from ui.common import back_home_button, brand, esc, require_login, setup_page, show_page_message

RESTAURANT_CSS = """
.restaurant-title { color: #a95b43; font: 800 2.8rem 'Manrope', sans-serif; letter-spacing: -.06em; }
.restaurant-copy { color: #756a67; font-size: 1rem; margin-bottom: 1rem; }
.restaurant-card { min-height: 195px; padding: 1.15rem; margin: .4rem 0 1rem; border-radius: 20px; border: 1px solid #f2d9c9; background: linear-gradient(145deg, #fff5e9, #ffe5d5); box-shadow: 0 10px 24px rgba(176, 102, 68, .09); }
.restaurant-emoji { display: grid; place-items: center; width: 48px; height: 48px; margin-bottom: .7rem; border-radius: 50%; background: #fffaf3; font-size: 1.35rem; }
.restaurant-card h3 { margin: 0; color: #674335; font: 700 1.03rem 'Manrope', sans-serif; }
.restaurant-meta { margin: .3rem 0 0; color: #aa694f; font-size: .78rem; font-weight: 700; }
.restaurant-card p { margin: .45rem 0 0; color: #77665e; font-size: .87rem; line-height: 1.45; }
.restaurant-stars { color: #d9822b; font-weight: 800; }
"""

setup_page("Restaurants", "🍽️", extra_css=RESTAURANT_CSS)
user = require_login()

brand()
st.markdown('<div class="restaurant-title">Restaurants</div>', unsafe_allow_html=True)
st.markdown('<div class="restaurant-copy">Real places from the Yelp dataset, best rated first. Open one to read reviews or add your own.</div>', unsafe_allow_html=True)
back_home_button("back_home_top")
show_page_message()

cities = list_cities(limit=12)
city_labels = ["All cities"] + [city["label"] for city in cities]
city_ids = {city["label"]: city["city_id"] for city in cities}

filters = st.columns([1, 1, 1.2])
city_label = filters[0].selectbox("City", city_labels, index=1 if len(city_labels) > 1 else 0)
city_id = city_ids.get(city_label)
category = filters[1].selectbox("Cuisine or category", ["All categories"] + list_categories(city_id))
name = filters[2].text_input("Restaurant name contains", placeholder="e.g. pizza")

results = find_businesses(
    city_id=city_id,
    category=None if category == "All categories" else category,
    name=name,
    limit=24,
)
if not results:
    st.info("No restaurants match these filters.")

columns = st.columns(3)
for index, business in enumerate(results):
    with columns[index % 3]:
        tags = " · ".join(business["categories"])
        st.markdown(
            f'<div class="restaurant-card"><div class="restaurant-emoji">🍽️</div>'
            f'<h3>{esc(business["name"])}</h3>'
            f'<div class="restaurant-meta">{esc(business["city"])}, {esc(business["state"])} · '
            f'<span class="restaurant-stars">★ {business["stars"]}</span> · {business["review_count"]:,} Yelp reviews</div>'
            f'<p>{esc(tags)}</p></div>',
            unsafe_allow_html=True,
        )
        with st.expander("Reviews"):
            for review in latest_reviews(business["business_id"]):
                st.markdown(f"**{'★' * int(review['stars'])}** by {esc(review['author'])} · {review['date']}")
                st.caption(review["text"])
            with st.form(f"review_form_{business['business_id']}"):
                stars = st.slider("Your rating", 1, 5, 5)
                text = st.text_area("Your review", max_chars=2000, placeholder="What did you eat? Would you go back?")
                post = st.form_submit_button("Post review", type="primary")
            if post:
                try:
                    add_review(user["username"], business["business_id"], stars, text)
                except TasteGraphError as error:
                    st.error(str(error))
                else:
                    st.session_state.page_message = f"Thanks! Your review of {business['name']} was posted."
                    st.rerun()
