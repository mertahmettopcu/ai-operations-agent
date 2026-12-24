"""Streamlit host for the inbox demo. The interface itself lives in ui/inbox.html.

The interface is a two-way component: it can send an email a visitor wrote back
to Python. That is off unless LIVE_DEMO and an API key are set (see src/live.py).
"""
import tempfile
from pathlib import Path

import streamlit as st

from src.live import MAX_PER_DAY, MAX_PER_SESSION, DailyCap, component, enabled, handle, senders
from src.page import build


st.set_page_config(page_title="AI Operations Agent", page_icon="📨", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown("""<style>
#MainMenu, header, footer {visibility: hidden;}
.block-container {padding: 0.6rem 0.8rem 0 0.8rem; max-width: 100%;}
</style>""", unsafe_allow_html=True)

# The page is served from a temporary folder, so the video needs a full address.
PAGES = "https://mertahmettopcu.github.io/ai-operations-agent/"


@st.cache_resource
def page(html):
    """Keyed on the page itself, so a new version is served as soon as the files change."""
    folder = Path(tempfile.mkdtemp())
    html = html.replace('"howto.', f'"{PAGES}howto.')
    html = html.replace("const hosted = false;", "const hosted = true;")
    (folder / "index.html").write_text(html, encoding="utf8")
    return component(folder)


@st.cache_resource
def daily_cap():
    return DailyCap(MAX_PER_DAY)


state = st.session_state
state.setdefault("result", None)
state.setdefault("seen", set())
state.setdefault("used", 0)

event = page(build())(live=dict(on=enabled(), left=MAX_PER_SESSION - state.used, senders=senders()), result=state.result,
               key="demo", default=None)

nonce = event.get("nonce") if isinstance(event, dict) else None
if isinstance(nonce, str) and len(nonce) <= 64 and nonce not in state.seen and len(state.seen) < 100:
    state.seen.add(nonce)
    state.result, state.used = handle(event, state.used, daily_cap())
    st.rerun()
