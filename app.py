"""app.py — Multi-page Streamlit entry router for Invoice Agent POC."""

import os
import requests
import streamlit as st
from dotenv import load_dotenv

from ui.chat_page import render_chat_page
from ui.demo_guide import render_demo_guide_page
from ui.styles import inject_corporate_css

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8000")


@st.cache_data(ttl=10)
def check_backend_health(api_url: str) -> tuple[str, str | None]:
    """Check FastAPI and DB health with short caching to avoid UI reruns stalling."""
    try:
        health_resp = requests.get(f"{api_url}/health", timeout=3)
        if health_resp.status_code == 200:
            return "ok", None
        return "db_unavailable", None
    except Exception as e:
        return "offline", str(e)


def chat_page_view() -> None:
    """Wrapper view for the main AI Chat Assistant page."""
    render_chat_page(API_URL)


st.set_page_config(
    page_title="AI Agent with Invoice Skill",
    page_icon="🧾",
    layout="wide",
)

inject_corporate_css()

chat_page = st.Page(
    chat_page_view,
    title="AI Chat Assistant",
    icon="💬",
    default=True,
)
guide_page = st.Page(
    render_demo_guide_page,
    title="Skill & Demo Guide",
    icon="📘",
    url_path="demo-guide",
)

pg = st.navigation([chat_page, guide_page])

with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            <p class="sidebar-brand-title">🧾 Invoice Agent POC</p>
            <p class="sidebar-brand-sub">Natural-Language DB & InvoiceSkill</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    st.subheader("System Status")
    health_state, _ = check_backend_health(API_URL)
    if health_state == "ok":
        st.markdown('<div class="status-badge status-ok"><span>Backend API</span><span>● Online</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="status-badge status-ok"><span>PostgreSQL DB</span><span>● Connected</span></div>', unsafe_allow_html=True)
    elif health_state == "db_unavailable":
        st.markdown('<div class="status-badge status-ok"><span>Backend API</span><span>● Online</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="status-badge status-warn"><span>PostgreSQL DB</span><span>● Unavailable</span></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="status-badge status-err"><span>Backend API</span><span>● Offline</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="status-badge status-err"><span>PostgreSQL DB</span><span>● Unreachable</span></div>', unsafe_allow_html=True)

    st.divider()
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

pg.run()
