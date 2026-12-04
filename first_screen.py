"""Welcome screen: UC-1 User Registration and UC-2 User Login."""
import random

import streamlit as st
from neo4j.exceptions import ServiceUnavailable

from db.businesses import list_categories
from db.errors import TasteGraphError
from db.users import authenticate, register_user
from ui.common import setup_page

setup_page("Welcome", "🍊")


@st.cache_data(ttl=600, show_spinner=False)
def signup_categories():
    return list_categories(limit=80)


def go_to_home(user, welcome_kind):
    """Remember who logged in (never the password) and open the home page."""
    st.session_state.current_user = user
    st.session_state.welcome_kind = welcome_kind
    st.switch_page("pages/home_page.py")


st.markdown('<div class="brand"><span class="brand-mark">🍊</span> TasteGraph</div>', unsafe_allow_html=True)

left, right = st.columns([1.08, 0.92], gap="large", vertical_alignment="center")

with left:
    st.markdown(
        """
        <section class="hero">
          <div class="eyebrow">✦ &nbsp; YOUR NEXT FAVORITE, FOUND</div>
          <h1>Welcome To<br><span>TasteGraph</span></h1>
          <p class="hero-copy">A little inspiration for your next great bite. Discover flavors you love, save the dishes that spark joy, and find your way to something delicious.</p>
          <p class="hero-note">A more <strong>delicious</strong> way to decide what’s next. <span>✳</span></p>
        </section>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="auth_card"): 
        st.markdown('<div class="card-kicker">Come on in</div><div class="card-title">Your next favorite spot awaits</div><div class="card-subtitle">Log in or create an account to get started.</div>', unsafe_allow_html=True)
        login_tab, signup_tab = st.tabs(["Log in", "Sign up"])

        with login_tab:
            with st.form("login_form"):
                login_username = st.text_input("Username", placeholder="your_username", key="login_username")
                login_password = st.text_input("Password", placeholder="Enter your password", type="password", key="login_password")
                login_submit = st.form_submit_button("Log in", type="primary", use_container_width=True)
            if login_submit:
                if not login_username.strip() or not login_password:
                    st.warning("Enter your username and password to continue.")
                else:
                    user = authenticate(login_username, login_password)
                    if user is None:
                        st.error("Invalid username or password. Please try again.")
                    else:
                        go_to_home(user, "returning")

        with signup_tab:
            with st.form("signup_form"):
                name = st.text_input("Your name *", placeholder="Please enter your full name", key="signup_name")
                signup_username = st.text_input("Username *", placeholder="3-30 lowercase letters, numbers or _", key="signup_username")
                signup_email = st.text_input("Email address *", placeholder="you@example.com", key="signup_email")
                signup_password = st.text_input("Create a password *", placeholder="8+ characters, uppercase & symbol", type="password", key="signup_password")
                try:
                    categories = signup_categories()
                except ServiceUnavailable:
                    categories = []
                favorites = st.multiselect("Three favorite categories (optional)", categories, max_selections=3)
                signup_bio = st.text_area("Bio (optional)", placeholder="What do you love to eat?", max_chars=240, key="signup_bio")
                st.caption("Use at least 8 characters, including one uppercase letter and one special symbol. Your username can't be changed later.")
                signup_submit = st.form_submit_button("Create account", type="primary", use_container_width=True)
            if signup_submit:
                try:
                    user = register_user(name, signup_username, signup_email, signup_password, signup_bio, favorites)
                except TasteGraphError as error:
                    st.error(str(error))
                else:
                    go_to_home(user, "new")

        st.caption("By continuing, you agree to our Terms of Service and Privacy Policy.")


with right:
    meal_ideas = [
        ("🌮", "Baja Fish Tacos", "4.9", "“Crispy fish, bright cabbage, and tangy crema make every bite taste like sunshine.”"),
        ("🫓", "Crispy Cheese Quesadillas", "4.8", "“Golden and gooey with a lively salsa on the side. Simple, warm, and so satisfying.”"),
        ("🌯", "Smoky Bean Burrito", "4.9", "“Packed with smoky beans, rice, and fresh pico. Generous, comforting, and full of flavor.”"),
        ("🧀", "Loaded Garden Nachos", "4.8", "“A colorful pile of crunchy chips, roasted peppers, creamy guacamole, and just enough heat.”"),
        ("🌶️", "Enchiladas Verdes", "4.7", "“Tender tortillas wrapped around a savory filling, covered in bright tomatillo salsa.”"),
        ("🌽", "Street Corn Elote", "4.9", "“Sweet charred corn with lime, herbs, and a little chili. A perfect snack to share.”"),
    ]
    if "welcome_meal_taco" not in st.session_state:
        st.session_state.welcome_meal_taco = random.choice(meal_ideas)
    meal_emoji, meal_name, meal_rating, meal_review = st.session_state.welcome_meal_taco

    st.markdown(
        f"""
        <div class="food-card">
          <div class="food-top"><span class="food-label">A meal worth discovering</span><span class="food-label">★ {meal_rating}</span></div>
          <div class="food-orbit"></div>
          <span class="food-emoji">🌮</span>
          <div class="food-choices"><span title="Tacos">🌮</span><span title="Quesadillas">🫓🧀</span><span title="Burritos">🌯</span><span title="Nachos">🥑🧀</span><span title="Enchiladas">🫔</span><span title="Street corn">🌽</span></div>
          <span class="food-spark spark-one">✦</span><span class="food-spark spark-two">✧</span><span class="food-spark spark-three">✴</span>
          <div class="food-bottom"><div class="food-bottom-copy">{meal_name}<small>{meal_review}</small></div><span class="floating-heart">♥</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
