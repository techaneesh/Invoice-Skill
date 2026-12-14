"""ui/styles.py — Executive Dark Slate CSS and shared UI HTML helpers."""

import html
import streamlit as st


def inject_corporate_css() -> None:
    """Inject a crisp, high-contrast Executive Dark Slate theme across all Streamlit pages."""
    st.markdown(
        """
        <style>
        /* 1. Force dark slate theme variables globally */
        :root, .stApp {
            --primary-color: #3B82F6 !important;
            --background-color: #0B1120 !important;
            --secondary-background-color: #111827 !important;
            --text-color: #F8FAFC !important;
            color-scheme: dark !important;
        }

        /* 2. Top decoration strip & app header */
        [data-testid="stDecoration"] {
            background: linear-gradient(90deg, #2563EB 0%, #38BDF8 50%, #10B981 100%) !important;
            height: 3px !important;
        }
        [data-testid="stHeader"] {
            background-color: rgba(11, 17, 32, 0.9) !important;
            backdrop-filter: blur(8px);
            border-bottom: 1px solid #1E293B !important;
        }
        [data-testid="stHeader"] * {
            color: #CBD5E1 !important;
        }

        /* 3. Main page canvas & typography */
        [data-testid="stAppViewContainer"], .stApp {
            background-color: #0B1120 !important;
            color: #F8FAFC !important;
        }
        .block-container {
            max-width: 960px;
            padding-top: 2rem;
            padding-bottom: 3rem;
        }
        .stApp h1, .stApp h2, .stApp h3, .stApp h4 {
            color: #F8FAFC !important;
        }
        .stApp p, .stApp li, .stApp label,
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li {
            color: #E2E8F0 !important;
        }
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {
            color: #94A3B8 !important;
        }

        /* 4. Sidebar & navigation links */
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div {
            background-color: #0F172A !important;
            border-right: 1px solid #1E293B !important;
            color: #F8FAFC !important;
        }
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span {
            color: #E2E8F0 !important;
        }
        [data-testid="stSidebarNavLink"] {
            border-radius: 10px !important;
            margin: 0.15rem 0.4rem !important;
            padding: 0.45rem 0.75rem !important;
        }
        [data-testid="stSidebarNavLink"] span {
            color: #CBD5E1 !important;
            font-weight: 500 !important;
        }
        [data-testid="stSidebarNavLink"]:hover {
            background-color: #1E293B !important;
        }
        [data-testid="stSidebarNavLink"][aria-current="page"] {
            background: linear-gradient(90deg, rgba(37, 99, 235, 0.25), rgba(56, 189, 248, 0.12)) !important;
            border: 1px solid rgba(59, 130, 246, 0.45) !important;
        }
        [data-testid="stSidebarNavLink"][aria-current="page"] span {
            color: #F8FAFC !important;
            font-weight: 700 !important;
        }

        .sidebar-brand {
            padding: 0.2rem 0 0.35rem 0;
        }
        .sidebar-brand-title {
            font-size: 1.02rem !important;
            font-weight: 700 !important;
            color: #F8FAFC !important;
            margin: 0 !important;
        }
        .sidebar-brand-sub {
            font-size: 0.78rem !important;
            color: #94A3B8 !important;
            margin: 0.15rem 0 0 0 !important;
        }

        /* 5. Buttons */
        .stButton > button {
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #334155 !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }
        .stButton > button:hover {
            background-color: #334155 !important;
            border-color: #475569 !important;
            color: #FFFFFF !important;
        }
        .stButton > button p, .stButton > button span {
            color: #F8FAFC !important;
        }

        /* 6. Bottom chat input bar */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stBottomBlockContainer"] {
            background-color: #0B1120 !important;
            border-top: 1px solid #1E293B !important;
        }
        [data-testid="stChatInput"] {
            background-color: #111827 !important;
            border: 1.5px solid #334155 !important;
            border-radius: 14px !important;
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35) !important;
        }
        [data-testid="stChatInput"] > div {
            background-color: #111827 !important;
        }
        [data-testid="stChatInput"] textarea,
        [data-testid="stChatInput"] input {
            background-color: #111827 !important;
            color: #F8FAFC !important;
            -webkit-text-fill-color: #F8FAFC !important;
            caret-color: #38BDF8 !important;
        }
        [data-testid="stChatInput"] textarea::placeholder {
            color: #94A3B8 !important;
            -webkit-text-fill-color: #94A3B8 !important;
        }
        [data-testid="stChatInputSubmitButton"] {
            background-color: #2563EB !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
        }
        [data-testid="stChatInputSubmitButton"] svg {
            fill: #FFFFFF !important;
            color: #FFFFFF !important;
        }

        /* 7. Hero Header Card */
        .hero-card {
            background: linear-gradient(135deg, #111827 0%, #172554 100%) !important;
            border: 1px solid rgba(59, 130, 246, 0.35) !important;
            border-radius: 16px;
            padding: 1.35rem 1.65rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
            margin-bottom: 1.25rem;
        }
        .hero-card h1.hero-title {
            font-size: 1.55rem !important;
            font-weight: 800 !important;
            color: #F8FAFC !important;
            margin: 0 0 0.35rem 0 !important;
            letter-spacing: -0.02em;
            line-height: 1.25;
        }
        .hero-card p.hero-subtitle {
            font-size: 0.94rem !important;
            color: #CBD5E1 !important;
            margin: 0 0 0.85rem 0 !important;
            line-height: 1.5;
        }
        .hero-chips {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
        }
        .hero-chip {
            display: inline-block;
            font-size: 0.75rem !important;
            font-weight: 600 !important;
            color: #93C5FD !important;
            background: rgba(15, 23, 42, 0.8) !important;
            border: 1px solid rgba(96, 165, 250, 0.35) !important;
            border-radius: 999px;
            padding: 0.22rem 0.7rem;
        }

        /* 8. Info cards (Chat welcome state) */
        .info-card {
            background: #111827 !important;
            border: 1px solid #1E293B !important;
            border-radius: 14px;
            padding: 1.05rem 1.15rem;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
            height: 100%;
        }
        .info-card-title {
            font-size: 0.95rem !important;
            font-weight: 700 !important;
            color: #F8FAFC !important;
            margin: 0 0 0.35rem 0 !important;
        }
        .info-card-body {
            font-size: 0.85rem !important;
            color: #CBD5E1 !important;
            margin: 0 !important;
            line-height: 1.48;
        }

        /* 9. Documentation cards & flow steps (/demo-guide) */
        .doc-card {
            background: #111827 !important;
            border: 1px solid #1E293B !important;
            border-left: 4px solid #3B82F6 !important;
            border-radius: 12px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
        }
        .doc-card.emerald {
            border-left-color: #10B981 !important;
        }
        .doc-card.slate {
            border-left-color: #64748B !important;
        }
        .doc-card-title {
            font-size: 1rem !important;
            font-weight: 700 !important;
            color: #F8FAFC !important;
            margin: 0 0 0.4rem 0 !important;
        }
        .doc-card-meta {
            font-size: 0.87rem !important;
            color: #CBD5E1 !important;
            margin: 0.22rem 0 !important;
            line-height: 1.5;
        }
        .doc-card code, .flow-box code, .info-card code {
            background-color: #1E293B !important;
            color: #7DD3FC !important;
            border: 1px solid #334155 !important;
            padding: 0.1rem 0.36rem !important;
            border-radius: 5px !important;
            font-size: 0.82rem !important;
        }

        .flow-box {
            background: #111827 !important;
            border: 1px solid #1E293B !important;
            border-top: 3px solid #3B82F6 !important;
            border-radius: 12px;
            padding: 0.9rem 1rem;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
            height: 100%;
        }
        .flow-step-num {
            font-size: 0.72rem !important;
            font-weight: 700 !important;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #60A5FA !important;
            margin-bottom: 0.2rem;
        }
        .flow-step-title {
            font-size: 0.92rem !important;
            font-weight: 700 !important;
            color: #F8FAFC !important;
            margin-bottom: 0.25rem;
        }
        .flow-step-desc {
            font-size: 0.82rem !important;
            color: #CBD5E1 !important;
            margin: 0 !important;
            line-height: 1.42;
        }

        /* 10. Tabs (/demo-guide) */
        [data-testid="stTabs"] button[role="tab"] {
            color: #94A3B8 !important;
            font-weight: 600 !important;
            background-color: transparent !important;
        }
        [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
            color: #60A5FA !important;
            border-bottom-color: #3B82F6 !important;
        }

        /* 11. Chat message cards */
        [data-testid="stChatMessage"] {
            background-color: #111827 !important;
            border: 1px solid #1E293B !important;
            border-radius: 14px !important;
            padding: 0.95rem 1.15rem !important;
            margin-bottom: 0.75rem !important;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25) !important;
        }
        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] li,
        [data-testid="stChatMessage"] strong {
            color: #F1F5F9 !important;
        }

        /* 12. Skill pill badges */
        .skill-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            font-size: 0.76rem !important;
            font-weight: 600 !important;
            border-radius: 999px;
            padding: 0.2rem 0.65rem;
            margin-top: 0.35rem;
            margin-bottom: 0.45rem;
        }
        .skill-pill.general {
            background: #1E293B !important;
            color: #E2E8F0 !important;
            border: 1px solid #475569 !important;
        }
        .skill-pill.invoice-sql {
            background: rgba(37, 99, 235, 0.18) !important;
            color: #93C5FD !important;
            border: 1px solid rgba(59, 130, 246, 0.45) !important;
        }
        .skill-pill.invoice-action {
            background: rgba(16, 185, 129, 0.16) !important;
            color: #6EE7B7 !important;
            border: 1px solid rgba(16, 185, 129, 0.45) !important;
        }

        /* 13. Copyable code blocks */
        [data-testid="stCode"] {
            background-color: #0F172A !important;
            border: 1px solid #334155 !important;
            border-radius: 10px !important;
        }
        [data-testid="stCode"] pre,
        [data-testid="stCode"] code {
            background-color: #0F172A !important;
            color: #F1F5F9 !important;
            font-size: 0.87rem !important;
            font-weight: 500 !important;
        }
        [data-testid="stCode"] button {
            color: #93C5FD !important;
            background-color: #1E293B !important;
            border-radius: 6px !important;
        }

        /* 14. Alerts & status badges */
        [data-testid="stAlert"] {
            border-radius: 12px !important;
        }
        .status-badge {
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-size: 0.82rem !important;
            font-weight: 600 !important;
            padding: 0.48rem 0.72rem;
            border-radius: 10px;
            margin-bottom: 0.45rem;
            border: 1px solid #1E293B;
        }
        .status-ok {
            background: rgba(16, 185, 129, 0.12) !important;
            border-color: rgba(16, 185, 129, 0.35) !important;
            color: #6EE7B7 !important;
        }
        .status-ok span { color: #6EE7B7 !important; }
        .status-warn {
            background: rgba(245, 158, 11, 0.12) !important;
            border-color: rgba(245, 158, 11, 0.35) !important;
            color: #FCD34D !important;
        }
        .status-warn span { color: #FCD34D !important; }
        .status-err {
            background: rgba(239, 68, 68, 0.12) !important;
            border-color: rgba(239, 68, 68, 0.35) !important;
            color: #FCA5A5 !important;
        }
        .status-err span { color: #FCA5A5 !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero_header(title: str, subtitle: str, chips: list[str] | None = None) -> None:
    """Render a clean corporate hero header card."""
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    chips_html = ""
    if chips:
        chips_html = '<div class="hero-chips">' + "".join(
            f'<span class="hero-chip">{html.escape(c)}</span>' for c in chips
        ) + "</div>"

    st.markdown(
        f"""
        <div class="hero-card">
            <h1 class="hero-title">{safe_title}</h1>
            <p class="hero-subtitle">{safe_subtitle}</p>
            {chips_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_skill_badge(capability: str | None) -> None:
    """Render a color-coded pill badge showing which skill/action handled the query."""
    if not capability:
        return

    safe_cap = html.escape(capability)
    if capability == "GeneralQuery":
        css_cls = "general"
        label = "GeneralQuery"
    elif capability.startswith("InvoiceSkill:"):
        css_cls = "invoice-action"
        action = capability.split(":", 1)[1]
        label = f"InvoiceSkill • {html.escape(action)}"
    else:
        css_cls = "invoice-sql"
        label = safe_cap

    st.markdown(
        f'<span class="skill-pill {css_cls}">🏷️ {label}</span>',
        unsafe_allow_html=True,
    )
