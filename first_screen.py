from pathlib import Path

import random
import streamlit as st

st.set_page_config(
    page_title="TasteGraph | Welcome",
    page_icon="🍊",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def load_stylesheet():
    css_path = Path(__file__).with_name("style.css")
    css = css_path.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def go_to_home(name, email, bio, welcome_kind):
    st.session_state.current_user = {"name": name, "email": email, "bio": bio}
    st.session_state.welcome_kind = welcome_kind
    st.switch_page("pages/home_page.py")


load_stylesheet()

# The account store is session-only for this prototype. Connect a real auth provider
# and database before using it for public accounts.
if "accounts" not in st.session_state:
    st.session_state.accounts = {}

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
                login_email = st.text_input("Email address", placeholder="you@example.com", key="login_email")
                login_password = st.text_input("Password", placeholder="Enter your password", type="password", key="login_password")
                login_submit = st.form_submit_button("Log in", type="primary", use_container_width=True)
            if login_submit:
                email = login_email.strip().lower()
                account = st.session_state.accounts.get(email)
                if not email or not login_password:
                    st.warning("Enter your email and password to continue.")
                elif account and account["password"] == login_password:
                    go_to_home(account["name"], email, account.get("bio", ""), "returning")
                elif account:
                    st.error("That password doesn’t match this account.")
                else:
                    # Let returning visitors reach the page in this front-end prototype.
                    name = email.split("@")[0].replace(".", " ").replace("_", " ").title()
                    go_to_home(name, email, "", "returning")

        with signup_tab:
            with st.form("signup_form"):
                name = st.text_input("Your name", placeholder="Please enter your full name", key="signup_name")
                signup_email = st.text_input("Email address", placeholder="you@example.com", key="signup_email")
                signup_password = st.text_input("Create a password", placeholder="8+ characters, uppercase & symbol", type="password", key="signup_password")
                st.caption("Use at least 8 characters, including one uppercase letter and one special symbol.")
                signup_submit = st.form_submit_button("Create account", type="primary", use_container_width=True)
            if signup_submit:
                email = signup_email.strip().lower()
                if not name.strip() or not email or not signup_password:
                    st.warning("Fill in each field to create your account.")
                elif "@" not in email:
                    st.warning("Enter a valid email address.")
                elif len(signup_password) < 8:
                    st.warning("Choose a password with at least 8 characters.")
                elif not any(character.isupper() for character in signup_password):
                    st.warning("Add at least one uppercase letter to your password.")
                elif not any(not character.isalnum() and not character.isspace() for character in signup_password):
                    st.warning("Add at least one special symbol, such as !, #, or $.")
                elif email in st.session_state.accounts:
                    st.warning("An account with that email already exists. Try logging in.")
                else:
                    account = {"name": name.strip(), "password": signup_password, "bio": ""}
                    st.session_state.accounts[email] = account
                    go_to_home(account["name"], email, account["bio"], "new")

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







