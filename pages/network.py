"""Your Network page: UC-7 following and followers (as separate lists),
UC-6 unfollow, UC-8 mutual connections."""
import streamlit as st

from db.errors import TasteGraphError
from db.social import get_followers, get_following, mutual_connections
from ui.common import USER_CARD_CSS, back_home_button, brand, require_login, show_page_message, setup_page, user_grid

MAX_CARDS = 60  # some Yelp users follow 3,000 people; show the first ones only

NETWORK_CSS = """
.network-page-title { color: #2354a8; font: 800 2.7rem 'Manrope', sans-serif; letter-spacing: -.06em; }
.network-page-copy { color: #666879; font-size: 1.05rem; margin-bottom: 1.5rem; }
.network-person { background: linear-gradient(145deg, #eaf4ff, #d7e9ff); border: 1px solid #c6ddfa; border-radius: 20px; padding: 1.25rem; margin: .4rem 0 1rem; box-shadow: 0 10px 25px rgba(46, 105, 180, .09); }
.network-avatar { display: grid; place-items: center; width: 54px; height: 54px; border-radius: 50%; background: linear-gradient(135deg, #68b5ff, #426de0); color: white; font-size: 1.35rem; margin-bottom: .85rem; }
.network-person h3 { margin: 0; color: #233957; font: 700 1.05rem 'Manrope', sans-serif; }
.network-person p { margin: .35rem 0 0; color: #58708f; font-size: .88rem; }
"""

setup_page("Your Network", "🔵", extra_css=NETWORK_CSS + USER_CARD_CSS)
user = require_login()
viewer = user["username"]

brand()
st.markdown('<div class="network-page-title">Your Network</div>', unsafe_allow_html=True)
st.markdown('<div class="network-page-copy">Meet fellow food lovers and discover what they’re craving.</div>', unsafe_allow_html=True)
back_home_button()
show_page_message()

following = get_following(viewer)
followers = get_followers(viewer)
card_style = {"card_class": "network-person", "avatar_class": "network-avatar"}


def show_list(users, empty_message, key_prefix, action):
    if not users:
        st.info(empty_message)
        return
    if len(users) > MAX_CARDS:
        st.caption(f"Showing the first {MAX_CARDS} of {len(users):,}, sorted by name.")
    user_grid(users[:MAX_CARDS], viewer, key_prefix, columns=4, action=action, **card_style)


following_tab, followers_tab, mutual_tab = st.tabs(
    [f"Following ({len(following):,})", f"Followers ({len(followers):,})", "Mutual connections"]
)

with following_tab:  # UC-7 (outgoing) + UC-6 unfollow
    st.caption("People you follow. Use Unfollow to remove a follow.")
    show_list(following, "You don't follow anyone yet. Find people on the Discover page.", "following", "unfollow")

with followers_tab:  # UC-7 (incoming)
    st.caption("People who follow you. Following is one-way, so this list can differ from the one you follow.")
    show_list(followers, "Nobody follows you yet.", "followers", "follow")

with mutual_tab:  # UC-8
    st.caption("Enter two usernames to see the users that both of them follow.")
    with st.form("mutual_form"):
        left, right = st.columns(2)
        first = left.text_input("First username", value=viewer)
        second = right.text_input("Second username", placeholder="e.g. demo_sofia")
        compare = st.form_submit_button("Find mutual connections", type="primary")
    if compare:
        st.session_state.mutual_pair = (first, second)
    if "mutual_pair" in st.session_state:
        first, second = st.session_state.mutual_pair
        try:
            mutual = mutual_connections(first, second, viewer=viewer)
        except TasteGraphError as error:
            st.error(str(error))
        else:
            if mutual:
                st.success(f"@{first.strip().lower()} and @{second.strip().lower()} both follow {len(mutual):,} user(s).")
                show_list(mutual, "", "mutual", "follow")
            else:
                st.info(f"@{first.strip().lower()} and @{second.strip().lower()} don't follow anyone in common.")
