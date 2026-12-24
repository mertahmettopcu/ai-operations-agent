"""Streamlit host for the inbox demo. The interface itself lives in ui/inbox.html."""
import streamlit as st
import streamlit.components.v1 as components

from src.page import build


st.set_page_config(page_title="AI Operations Agent", page_icon="📨", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown("""<style>
#MainMenu, header, footer {visibility: hidden;}
.block-container {padding: 0.6rem 0.8rem 0 0.8rem; max-width: 100%;}
</style>""", unsafe_allow_html=True)

# The page runs inside an iframe without its own address, so the video needs a full one.
PAGES = "https://mertahmettopcu.github.io/ai-operations-agent/"
html = build().replace('"howto.', f'"{PAGES}howto.')
components.html(html, height=900, scrolling=False)
