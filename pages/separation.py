"""Degrees of Separation page: UC-13, the shortest directed follow path (max 4 hops)."""
import streamlit as st

from db.errors import TasteGraphError
from db.social import MAX_SEPARATION_HOPS, degrees_of_separation
from ui.common import back_home_button, brand, esc, require_login, setup_page

setup_page("Degrees of Separation", "🧭", extra_css="""
.separation-title { color: #1f6f63; font: 800 2.8rem 'Manrope', sans-serif; letter-spacing: -.06em; }
.separation-copy { color: #5f7470; font-size: 1rem; margin-bottom: 1rem; }
.path-row { display: flex; flex-wrap: wrap; align-items: center; gap: .6rem; margin: 1rem 0 .5rem; }
.path-node { padding: .7rem 1rem; border-radius: 16px; border: 1px solid #bfe7df;
             background: linear-gradient(145deg, #eefbf8, #d4f2eb); box-shadow: 0 8px 20px rgba(52,150,133,.1); }
.path-node strong { display: block; color: #1f4f48; font-size: .95rem; }
.path-node span { color: #4f7d75; font-size: .8rem; }
.path-arrow { color: #34968a; font-size: 1.4rem; font-weight: 800; }
.degrees-badge { display: inline-block; padding: .4rem .9rem; border-radius: 999px; background: #1f6f63;
                 color: white; font-weight: 800; }
""")
user = require_login()

brand()
st.markdown('<div class="separation-title">Degrees of Separation</div>', unsafe_allow_html=True)
st.markdown(
    f'<div class="separation-copy">How many follow steps does it take to get from one user to another? '
    f'Follows are one-way, so the path from A to B can differ from B to A. '
    f'We search up to {MAX_SEPARATION_HOPS} hops. Look up usernames on the Discover page under "All users".</div>',
    unsafe_allow_html=True,
)
back_home_button()

with st.form("separation_form"):
    left, right = st.columns(2)
    source = left.text_input("From username", value=user["username"])
    target = right.text_input("To username", placeholder="e.g. michelle_et8n")
    submitted = st.form_submit_button("Find shortest path", type="primary")

if submitted:
    try:
        result = degrees_of_separation(source, target)
    except TasteGraphError as error:
        st.error(str(error))
    else:
        start, end = source.strip().lower(), target.strip().lower()
        if not result["found"]:
            st.warning(f"No connection found from @{start} to @{end} within {MAX_SEPARATION_HOPS} hops.")
        else:
            degrees = result["degrees"]
            st.markdown(
                f'<span class="degrees-badge">Degrees of separation: {degrees}</span>',
                unsafe_allow_html=True,
            )
            nodes = '<span class="path-arrow">→</span>'.join(
                f'<div class="path-node"><strong>{esc(step["name"])}</strong><span>@{esc(step["username"])}</span></div>'
                for step in result["path"]
            )
            st.markdown(f'<div class="path-row">{nodes}</div>', unsafe_allow_html=True)
            if degrees == 0:
                st.caption("Both usernames are the same user.")
            else:
                st.caption(f"@{start} reaches @{end} in {degrees} follow step(s).")
