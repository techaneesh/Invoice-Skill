"""ui/chat_page.py — Clean corporate chat assistant view."""

import requests
import streamlit as st

from ui.styles import render_hero_header, render_skill_badge


def _render_assistant_payload(
    status: str,
    answer: str,
    badge: str | None,
    data: list[dict] | None,
    error: str | None = None,
) -> None:
    """Render an assistant message consistently in live view and history."""
    if status == "clarification_required":
        st.warning(f"⚠️ {answer}")
    elif status == "not_found":
        st.info(f"ℹ️ {answer}")
    elif status == "error":
        st.error(f"❌ {answer}")
        if error:
            with st.expander("Error details"):
                st.code(error, language=None)
    else:
        st.markdown(answer)

    render_skill_badge(badge)

    if data:
        st.dataframe(data, use_container_width=True, hide_index=True)


def render_chat_page(api_url: str) -> None:
    """Render the main AI Chat Assistant page."""
    render_hero_header(
        title="🧾 AI Invoice & Database Assistant",
        subtitle="Ask natural-language questions about customers, products, and invoices. Open Skill & Demo Guide in the sidebar to copy sample demo questions.",
        chips=["Read-Only PostgreSQL", "SQLGlot AST Security", "InvoiceSkill (5 Modes)"],
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if not st.session_state.messages:
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            st.markdown(
                """
                <div class="info-card">
                    <div class="info-card-title">💬 General DB Queries</div>
                    <p class="info-card-body">Ask about customers, emails, cities, product categories, catalog prices, and stock levels using <b>GeneralQuery</b>.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                """
                <div class="info-card">
                    <div class="info-card-title">🧾 InvoiceSkill (AI + 4 Tools)</div>
                    <p class="info-card-body">Handles open-ended invoice SQL plus deterministic <b>Summary</b>, <b>Receivables/Aging</b>, <b>Audit</b>, and <b>Payment Reminder</b> tools.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c3:
            st.markdown(
                """
                <div class="info-card">
                    <div class="info-card-title">🛡️ Read-Only Guardrails</div>
                    <p class="info-card-body">Rejects write/delete attempts, validates every SQL query AST with SQLGlot, and executes inside read-only transactions.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg["role"] == "user":
                st.markdown(msg["content"])
            else:
                _render_assistant_payload(
                    status=msg.get("status", "success"),
                    answer=msg["content"],
                    badge=msg.get("badge"),
                    data=msg.get("data"),
                    error=msg.get("error"),
                )

    user_prompt = st.chat_input("Ask a question about invoices, customers, or products...")
    if user_prompt:
        st.session_state.messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Analyzing request and querying database..."):
                try:
                    resp = requests.post(
                        f"{api_url}/api/chat",
                        json={"message": user_prompt, "session_id": "streamlit-session"},
                        timeout=30,
                    )
                    if not resp.ok:
                        payload = {
                            "status": "error",
                            "answer": f"Backend API returned HTTP {resp.status_code}.",
                            "error": resp.text,
                            "data": None,
                            "capability_used": None,
                        }
                    else:
                        payload = resp.json()
                except Exception as e:
                    payload = {
                        "status": "error",
                        "answer": f"Failed to connect to backend API: {e}",
                        "error": str(e),
                        "data": None,
                        "capability_used": None,
                    }

            status = payload.get("status", "error")
            answer = payload.get("answer", "")
            data = payload.get("data")
            badge = payload.get("capability_used")
            error = payload.get("error")

            _render_assistant_payload(
                status=status,
                answer=answer,
                badge=badge,
                data=data,
                error=error,
            )

            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "status": status,
                    "content": answer,
                    "badge": badge,
                    "data": data,
                    "error": error,
                }
            )
