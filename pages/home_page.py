"""Home page: navigation, UC-3 View Profile and UC-4 Edit Profile."""
import streamlit as st

from db.businesses import reviews_by_user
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
st.markdown("""
<div class="meal-frame">
  <div class="meal-item">
    <div class="meal-icon">🍳</div>
    <div class="meal-label">Breakfast</div>
    <h3>Sunrise &amp; Skillet</h3>
    <div class="meal-rating">★★★★★ <span>4.8</span></div>
    <p>“The lemon ricotta pancakes were so light, and the coffee kept coming. A lovely start to the day.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🥪</div>
    <div class="meal-label">Lunch</div>
    <h3>Little Garden Café</h3>
    <div class="meal-rating">★★★★★ <span>4.7</span></div>
    <p>“Fresh, colorful bowls and a relaxed patio. The kind of place you want to linger over lunch.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🍝</div>
    <div class="meal-label">Dinner</div>
    <h3>Ember &amp; Olive</h3>
    <div class="meal-rating">★★★★★ <span>4.9</span></div>
    <p>“Handmade pasta and beautifully charred vegetables made this an easy favorite for dinner.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🥞</div>
    <div class="meal-label">Breakfast</div>
    <h3>Sunny Side Café</h3>
    <div class="meal-rating">★★★★★ <span>4.6</span></div>
    <p>“The breakfast sandwich was hearty, the eggs perfectly soft, and the staff made us feel right at home.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🥗</div>
    <div class="meal-label">Lunch</div>
    <h3>Market Bowl</h3>
    <div class="meal-rating">★★★★★ <span>4.8</span></div>
    <p>“Seasonal ingredients, generous portions, and a bright lemon dressing that tied everything together.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🍲</div>
    <div class="meal-label">Dinner</div>
    <h3>Saffron &amp; Smoke</h3>
    <div class="meal-rating">★★★★★ <span>4.7</span></div>
    <p>“The fragrant rice and slow-roasted vegetables were wonderful. A warm, relaxed spot for dinner.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🥐</div>
    <div class="meal-label">Breakfast</div>
    <h3>Morning Fig</h3>
    <div class="meal-rating">★★★★★ <span>4.9</span></div>
    <p>“Flaky pastries, seasonal fruit, and a lovely cappuccino. We already want to come back.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🥙</div>
    <div class="meal-label">Lunch</div>
    <h3>Panini Grove</h3>
    <div class="meal-rating">★★★★★ <span>4.5</span></div>
    <p>“A crisp, melty panini and fresh side salad made for an easy and satisfying lunch.”</p>
  </div>
  <div class="meal-item">
    <div class="meal-icon">🍛</div>
    <div class="meal-label">Dinner</div>
    <h3>Copper Pot</h3>
    <div class="meal-rating">★★★★★ <span>4.8</span></div>
    <p>“Deep, comforting flavors and friendly service. The kind of dinner that feels like a treat.”</p>
  </div>
</div>
""", unsafe_allow_html=True)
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
