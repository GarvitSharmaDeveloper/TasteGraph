"""Helpers shared by every Streamlit page: page setup, login guard, user cards."""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import streamlit as st

from db.connection import NEO4J_URI, get_driver
from db.errors import TasteGraphError
from db.social import follow_user, unfollow_user

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def esc(value: Any) -> str:
    """Escape text before putting it inside HTML, so names like '<b>' can't break the page."""
    return html.escape("" if value is None else str(value))


def setup_page(title: str, icon: str, extra_css: str = "") -> None:
    st.set_page_config(page_title=f"TasteGraph | {title}", page_icon=icon, layout="wide",
                       initial_sidebar_state="collapsed")
    css = (PROJECT_ROOT / "style.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}{extra_css}</style>", unsafe_allow_html=True)
    try:
        get_driver()
    except Exception:  # any connection problem gets the same plain explanation
        st.error(f"Can't connect to Neo4j at {NEO4J_URI}. Start it with `docker compose up -d`, "
                 "check the password in your .env file, then refresh this page.")
        st.stop()


def brand() -> None:
    st.markdown('<div class="brand"><span class="brand-mark">🍊</span> TasteGraph</div>',
                unsafe_allow_html=True)


def require_login() -> Dict[str, Any]:
    """Send visitors who are not logged in back to the welcome screen."""
    if "current_user" not in st.session_state:
        st.switch_page("first_screen.py")
    return st.session_state.current_user


def back_home_button(key: str = "back_home") -> None:
    if st.button("← Back to home", key=key):
        st.switch_page("pages/home_page.py")


def run_action(action: Callable[[], Any], success_message: str) -> None:
    """Run a database action. Errors show right under the button; on success the
    page reloads (so lists and counts are current) and show_page_message() shows it."""
    try:
        action()
    except TasteGraphError as error:
        st.error(str(error))
        return
    st.session_state.page_message = success_message
    st.rerun()


def show_page_message() -> None:
    """Show the last action's success message at the top of the page and as a toast.

    The card that was clicked may be gone after the reload (for example, an
    unfollowed user leaves the Following list), so the message can't live there.
    """
    # Always create the slot, even when empty: if the page layout shifted between
    # reruns, Streamlit would rebuild the tabs below and jump back to the first tab.
    slot = st.container()
    message = st.session_state.pop("page_message", None)
    if message:
        with slot:
            st.success(message)
            st.toast(message, icon="✅")


def user_card(
    user: Dict[str, Any],
    viewer: str,
    key: str,
    card_class: str = "discover-card",
    avatar_class: str = "discover-avatar",
    note: Optional[str] = None,
    action: str = "follow",
) -> None:
    """Card for one user with a Follow (UC-5) or Unfollow (UC-6) button.

    The Follow button is shown for every user, including yourself and people you
    already follow: clicking it then shows the error message UC-5 requires.
    """
    tags = []
    if user.get("is_me"):
        tags.append("You")
    elif user.get("followed_by_me"):
        tags.append("Following")
    tag_html = "".join(f'<span class="user-tag">{esc(t)}</span>' for t in tags)
    bio = esc(user.get("bio") or "")
    note_html = f'<span class="discover-tag">{esc(note)}</span>' if note else ""
    initial = esc((user.get("name") or "?")[:1].upper())
    st.markdown(
        f'<div class="{card_class}"><div class="{avatar_class}">{initial}</div>'
        f'<h3>{esc(user.get("name"))} {tag_html}</h3>'
        f'<p class="user-handle">@{esc(user.get("username"))} · {user.get("followers", 0):,} followers</p>'
        f'<p>{bio}</p>{note_html}</div>',
        unsafe_allow_html=True,
    )
    target = user["username"]
    if action == "unfollow":
        if st.button("Unfollow", key=f"unfollow_{key}", use_container_width=True):
            run_action(lambda: unfollow_user(viewer, target), f"You unfollowed @{target}.")
    else:
        if st.button("Follow", key=f"follow_{key}", type="primary", use_container_width=True):
            run_action(lambda: follow_user(viewer, target), f"You now follow @{target}.")


def user_grid(
    users: List[Dict[str, Any]],
    viewer: str,
    key_prefix: str,
    columns: int = 3,
    notes: Optional[Callable[[Dict[str, Any]], Optional[str]]] = None,
    **card_options: Any,
) -> None:
    cols = st.columns(columns)
    for index, user in enumerate(users):
        with cols[index % columns]:
            user_card(user, viewer, f"{key_prefix}_{user['username']}",
                      note=notes(user) if notes else None, **card_options)


USER_CARD_CSS = """
.user-tag { display: inline-block; margin-left: .35rem; padding: .05rem .5rem; border-radius: 999px;
            background: #fff4d6; color: #9a6a12; font-size: .7rem; font-weight: 800; vertical-align: middle; }
.user-handle { color: #7b8a7f !important; font-size: .8rem !important; margin-top: .15rem !important; }
"""
