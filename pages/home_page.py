"""Home page: top-rated restaurants, navigation, UC-3 View Profile and UC-4 Edit Profile."""
import re

import streamlit as st

from db.businesses import featured_businesses, reviews_by_user
from db.errors import TasteGraphError
from db.users import get_profile, update_profile
from ui.common import brand, esc, require_login, setup_page

setup_page("Home", "🍊")
user = require_login()
name = user.get("name", "Food lover").strip() or "Food lover"
first_name = esc(name.split()[0])
brand()
welcome_kind = st.session_state.get("welcome_kind", "returning")
if welcome_kind == "new":
    st.markdown(f'<section class="hero home-hero"><div class="eyebrow">✦ &nbsp; YOUR TASTE JOURNEY STARTS HERE</div><h1>Hello, {first_name}!<br><span>Welcome to TasteGraph</span></h1><p class="hero-copy">We’re so glad you’re here. Your next favorite flavor is waiting to be found—let’s make every bite a little more you.</p></section>', unsafe_allow_html=True)
else:
    st.markdown(f'<section class="hero home-hero"><div class="eyebrow">✦ &nbsp; YOUR TASTE JOURNEY CONTINUES</div><h1>Welcome Back,<br><span>{first_name}!</span></h1><p class="hero-copy">So many delicious restaurants to discover. Find a place that sparks your appetite and makes today taste a little brighter.</p></section>', unsafe_allow_html=True)
FEATURED_CATEGORIES = {"Breakfast & Brunch": "🍳", "Sandwiches": "🥪", "Pizza": "🍕"}
QUOTE_LENGTH = 150
DEPENDENT_START = re.compile(r"(because|and|but|so|also|plus|then|which)\b", re.IGNORECASE)


@st.cache_data(ttl=600, show_spinner=False)
def load_featured():
    """Top-rated places from the database; cached because they rarely change."""
    return featured_businesses(list(FEATURED_CATEGORIES))


def pick_quote(quotes):
    """One readable sentence from a 5-star review, with its author.

    Skips sentences that are mostly numbers or symbols (dates, "---" dividers),
    list items ("Food - 5 stars") and ones that only make sense after the
    previous sentence ("Because..."). If none fit, shortens the first review.
    """
    for quote in quotes:
        text = " ".join(quote["text"].split())
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            sentence = re.sub(r"^[^A-Za-z]+", "", sentence)  # drop leading "---", "*", numbers
            if not sentence:
                continue
            letters = sum(ch.isalpha() or ch.isspace() for ch in sentence)
            if (40 <= len(sentence) <= QUOTE_LENGTH and letters / len(sentence) > 0.9
                    and " - " not in sentence and not DEPENDENT_START.match(sentence)):
                return sentence, quote["author"]
    if not quotes:
        return None, None
    text = " ".join(quotes[0]["text"].split())
    return text[:QUOTE_LENGTH].rsplit(" ", 1)[0] + "…", quotes[0]["author"]


def stars_text(stars):
    full = int(stars)  # never round up: 4.5 shows four full stars
    return "★" * full + "☆" * (5 - full)


def featured_card(category, icon, business):
    quote, author = pick_quote(business["quotes"])
    quote_html = f"<p>“{esc(quote)}”</p><div class='meal-author'>— {esc(author)}, 5-star review</div>" if quote else ""
    return (
        f'<div class="meal-item"><div class="meal-icon">{icon}</div>'
        f'<div class="meal-label">{esc(category)}</div>'
        f'<h3>{esc(" ".join(business["name"].split()))}</h3>'
        f'<div class="meal-place">{esc(business["city"])}, {esc(business["state"])}</div>'
        f'<div class="meal-rating">{stars_text(business["stars"])} <span>{business["stars"]:.1f} · '
        f'{business["review_count"]:,} Yelp reviews</span></div>{quote_html}</div>'
    )


featured = load_featured()
rows = max((len(picks) for picks in featured.values()), default=0)
cards = [  # row by row, so each column of the grid is one category
    featured_card(category, FEATURED_CATEGORIES[category], featured[category][row])
    for row in range(rows) for category in FEATURED_CATEGORIES if row < len(featured[category])
]
if cards:
    st.markdown('<div class="meal-source">Top-rated on Yelp, with 5-star reviews from TasteGraph members</div>'
                f'<div class="meal-frame">{"".join(cards)}</div>', unsafe_allow_html=True)
st.markdown('<div class="network-prompt">Meet the people behind your next favorite bite.</div>', unsafe_allow_html=True)


def show_profile_panel(user):
    """UC-3: show name, username, email and bio (never the password). UC-4: edit them."""
    try:
        profile = get_profile(user["username"])
    except TasteGraphError as error:
        st.error(str(error))
        return
    st.markdown(f"### {esc(profile['name'])}")
    st.markdown(f"**Username:** @{esc(profile['username'])}")
    st.markdown(f"**Email:** {esc(profile['email'] or 'Not set')}")
    st.markdown(f"**Bio:** {esc(profile['bio'] or 'Add a little something about yourself.')}")
    st.caption(f"{profile['followers']:,} followers · {profile['following']:,} following · "
               f"{profile['reviews']:,} reviews · member since {profile['member_since'] or '-'}")
    if st.session_state.pop("profile_saved", False):
        st.success("Profile updated.")
    with st.form("profile_form"):
        st.text_input("Username (can't be changed)", value=profile["username"], disabled=True)
        updated_name = st.text_input("Name", value=profile["name"] or "")
        updated_email = st.text_input("Email", value=profile["email"] or "")
        updated_bio = st.text_area("Bio", value=profile["bio"] or "", max_chars=240, placeholder="What do you love to eat?")
        save_profile = st.form_submit_button("Save changes", type="primary", use_container_width=True)
    if save_profile:
        try:
            saved = update_profile(profile["username"], updated_name, updated_email, updated_bio)
        except TasteGraphError as error:
            st.error(str(error))
        else:
            st.session_state.current_user = saved
            st.session_state.profile_saved = True
            st.rerun()
    my_reviews = reviews_by_user(profile["username"], limit=3)
    if my_reviews:
        st.markdown("**Your latest reviews**")
        for review in my_reviews:
            st.caption(f"{'★' * int(review['stars'])} {review['business']} · {review['date']}")


actions = st.columns([0.3, 1, 1, 1, 1, 1, 1, 0.3])
with actions[1]:
    with st.container(key="network_launch"):
        if st.button("👥  Your Network", key="your_network_button"):
            st.switch_page("pages/network.py")
with actions[2]:
    with st.container(key="profile_launch"):
        with st.popover("👤  My Profile"):
            show_profile_panel(user)
with actions[3]:
    with st.container(key="restaurants_launch"):
        if st.button("🍽️  Restaurants", key="restaurants_button"):
            st.switch_page("pages/restaurants.py")
with actions[4]:
    with st.container(key="discover_launch"):
        if st.button("🔎  Discover", key="discover_button"):
            st.switch_page("pages/discover.py")


@st.dialog("Are you sure you want to log out?")
def logout_confirmation():
    st.write("You can sign back in anytime.")
    cancel_col, confirm_col = st.columns(2)
    with cancel_col:
        if st.button("Cancel", use_container_width=True):
            st.session_state.show_logout_confirmation = False
            st.rerun()
    with confirm_col:
        if st.button("Yes, log out", type="primary", use_container_width=True):
            st.session_state.pop("current_user", None)
            st.session_state.pop("welcome_kind", None)
            st.session_state.show_logout_confirmation = False
            st.switch_page("first_screen.py")

with actions[5]:
    with st.container(key="separation_launch"):
        if st.button("🧭  Degrees of Separation", key="separation_button"):
            st.switch_page("pages/separation.py")

with actions[6]:
    with st.container(key="logout_launch"):
        if st.button("🚪  ➜  Log out", key="logout_button"):
            st.session_state.show_logout_confirmation = True
        if st.session_state.get("show_logout_confirmation", False):
            logout_confirmation()
