from pathlib import Path

import streamlit as st
from neo4j_backend import get_database_name, get_driver, update_profile

st.set_page_config(page_title="TasteGraph | Home", page_icon="🍊", layout="wide", initial_sidebar_state="collapsed")
css_path = Path(__file__).parent.parent / "style.css"
st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
if "current_user" not in st.session_state:
    st.switch_page("first_screen.py")
user = st.session_state.current_user
name = user.get("name", "Food lover").strip() or "Food lover"
first_name = name.split()[0]
st.markdown('<div class="brand"><span class="brand-mark">🍊</span> TasteGraph</div>', unsafe_allow_html=True)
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
actions = st.columns([0.5, 1, 1, 1, 1, 1, 0.5])
with actions[1]:
    with st.container(key="network_launch"):
        if st.button("👥  Your Network", key="your_network_button"):
            st.switch_page("pages/network.py")
with actions[2]:
    with st.container(key="profile_launch"):
        with st.popover("👤  My Profile"):
            st.markdown(f"### {user.get('name', '')}")
            st.caption(user.get("email", ""))
            st.write(user.get("bio", "") or "Add a little something about yourself.")
            with st.form("profile_form"):
                updated_name = st.text_input("Name", value=user.get("name", ""))
                st.text_input("Email", value=user.get("email", ""), disabled=True)
                updated_bio = st.text_area("Bio", value=user.get("bio", ""), max_chars=240, placeholder="What do you love to eat?")
                save_profile = st.form_submit_button("Save changes", type="primary", use_container_width=True)
            if save_profile:
                updated_name = updated_name.strip()
                if not updated_name:
                    st.error("Please enter your name.")
                else:
                    try:
                        update_profile(
                            get_driver(),
                            get_database_name(),
                            user.get("username", ""),
                            updated_name,
                            updated_bio.strip(),
                        )
                    except Exception:
                        st.error("TasteGraph couldn’t save your profile to Neo4j. Check your connection and try again.")
                    else:
                        user["name"] = updated_name
                        user["bio"] = updated_bio.strip()
                        st.session_state.current_user = user
                        st.rerun()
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
    with st.container(key="logout_launch"):
        if st.button("🚪  ➜  Log out", key="logout_button"):
            st.session_state.show_logout_confirmation = True
        if st.session_state.get("show_logout_confirmation", False):
            logout_confirmation()












