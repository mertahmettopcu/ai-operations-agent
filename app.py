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

components.html(build(), height=900, scrolling=False)
