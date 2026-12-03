from pathlib import Path
import random
import re

import streamlit as st

from neo4j_backend import (
    Neo4jConfigurationError,
    create_or_activate_account,
    find_account,
    get_database_name,
    get_driver,
    initialize_graph,
    public_account,
    record_login,
    seed_cleaned_users,
    verify_password,
)

st.set_page_config(
    page_title="TasteGraph | Welcome",
    page_icon="🍊",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def load_stylesheet():
    css_path = Path(__file__).with_name("style.css")
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def go_to_home(account, welcome_kind):
    st.session_state.current_user = public_account(account)
    st.session_state.welcome_kind = welcome_kind
    st.switch_page("pages/home_page.py")


load_stylesheet()

try:
    with st.spinner("Connecting to TasteGraph..."):
        neo4j_driver = get_driver()
        neo4j_database = get_database_name()
        initialize_graph(neo4j_driver, neo4j_database)
        seed_cleaned_users(
            neo4j_driver,
            neo4j_database,
            Path(__file__).parent / "data" / "cleaned_users.jsonl",
        )
except Neo4jConfigurationError:
    st.error("TasteGraph needs a Neo4j connection before anyone can sign up or log in.")
    st.info("Create .streamlit/secrets.toml from .streamlit/secrets.toml.example, then add your Neo4j URI and credentials.")
    st.stop()
except Exception:
    st.error("Could not connect to Neo4j. Check the URI, username, password, database, and network access in .streamlit/secrets.toml.")
    st.stop()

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
                login_identifier = st.text_input("Email or username", placeholder="you@example.com or username", key="login_identifier")
                login_password = st.text_input("Password", placeholder="Enter your password", type="password", key="login_password")
                login_submit = st.form_submit_button("Log in", type="primary", use_container_width=True)
            if login_submit:
                if not login_identifier.strip() or not login_password:
                    st.warning("Enter your email or username and password to continue.")
                else:
                    try:
                        account = find_account(neo4j_driver, neo4j_database, login_identifier)
                        if not account:
                            st.error("Login Failed. If you don't have an account, click Sign up to create a new account.")
                        elif not account.get("password_hash"):
                            st.info("Your dataset profile is ready. Use Sign up with your dataset username and full name to set a password.")
                        elif not verify_password(login_password, account):
                            st.error("That password doesn’t match this account.")
                        else:
                            record_login(neo4j_driver, neo4j_database, account["username"])
                            go_to_home(account, "returning")
                    except Exception:
                        st.error("TasteGraph couldn’t read your account from Neo4j. Check the database connection and try again.")

        with signup_tab:
            with st.form("signup_form"):
                name = st.text_input("Your full name", placeholder="Please enter your full name", key="signup_name")
                username = st.text_input("Username", placeholder="Please enter a username", key="signup_username")
                signup_email = st.text_input("Email address", placeholder="you@example.com", key="signup_email")
                signup_password = st.text_input("Create a password", placeholder="8+ characters, uppercase & symbol", type="password", key="signup_password")
                st.caption("Use at least 8 characters, including one uppercase letter and one special symbol.")
                signup_submit = st.form_submit_button("Create account", type="primary", use_container_width=True)
            if signup_submit:
                email = signup_email.strip().lower()
                if not name.strip() or not username.strip() or not email or not signup_password:
                    st.warning("Fill in your name, username, email, and password.")
                elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                    st.warning("Enter an email address that includes @ and a domain.")
                elif len(signup_password) < 8:
                    st.warning("Choose a password with at least 8 characters.")
                elif not any(character.isupper() for character in signup_password):
                    st.warning("Add at least one uppercase letter to your password.")
                elif not any(not character.isalnum() and not character.isspace() for character in signup_password):
                    st.warning("Add at least one special symbol, such as !, #, or $.")
                else:
                    try:
                        status, account = create_or_activate_account(
                            neo4j_driver,
                            neo4j_database,
                            name,
                            username,
                            email,
                            signup_password,
                        )
                        if status in {"created", "activated"}:
                            go_to_home(account, "new")
                        elif status == "profile_mismatch":
                            st.error("That dataset username was found, but the full name doesn’t match its profile.")
                        elif status == "email_exists":
                            st.error("That email is already linked to an account. Try logging in instead.")
                        elif status == "username_exists":
                            st.error("That username already has a TasteGraph account. Try logging in instead.")
                        else:
                            st.error("That email or username is already in use.")
                    except Exception:
                        st.error("TasteGraph couldn’t save your account to Neo4j. Check the database connection and try again.")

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


