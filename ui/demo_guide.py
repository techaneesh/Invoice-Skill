"""ui/demo_guide.py — Separate documentation & copyable demo playbook page (/demo-guide)."""

import streamlit as st

from ui.styles import render_hero_header


def _render_copy_grid(questions: list[str]) -> None:
    """Render demo questions in a clean 2-column grid with 1-click Copy code boxes."""
    cols = st.columns(2, gap="medium")
    for idx, q in enumerate(questions):
        with cols[idx % 2]:
            st.code(q, language=None)


def render_demo_guide_page() -> None:
    """Render the Skill Guide & Demo Playbook presentation page."""
    render_hero_header(
        title="📘 Invoice Skill Guide & Demo Playbook",
        subtitle="Presentation reference explaining how the agent works, what each capability does, and 1-click copyable questions for your live demo.",
        chips=["Architecture Flow", "GeneralQuery + 4 Invoice Tools", "1-Click Copy Questions"],
    )

    # Compact 4-step pipeline
    s1, s2, s3, s4 = st.columns(4, gap="medium")
    with s1:
        st.markdown(
            """
            <div class="flow-box">
                <div class="flow-step-num">Step 1</div>
                <div class="flow-step-title">User Question</div>
                <p class="flow-step-desc">Plain-English question sent to FastAPI <code>/api/chat</code>.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            """
            <div class="flow-box">
                <div class="flow-step-num">Step 2</div>
                <div class="flow-step-title">Intent Router</div>
                <p class="flow-step-desc">Blocks writes, clarifies vague prompts, or picks <code>GeneralQuery</code> vs <code>InvoiceSkill</code>.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            """
            <div class="flow-box">
                <div class="flow-step-num">Step 3</div>
                <div class="flow-step-title">Skill Execution</div>
                <p class="flow-step-desc"><code>InvoiceSkill</code> picks one of 4 deterministic tools or generates SQL with 9 rules.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s4:
        st.markdown(
            """
            <div class="flow-box">
                <div class="flow-step-num">Step 4</div>
                <div class="flow-step-title">AST + Read-Only DB</div>
                <p class="flow-step-desc">SQLGlot checks allowlists; PostgreSQL runs in a read-only transaction.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("")
    st.caption("Select a tab below during your demo to view speaker notes and copy questions in 1 click:")

    tabs = st.tabs(
        [
            "GeneralQuery",
            "1. Invoice Summary",
            "2. Receivables & Aging",
            "3. Invoice Audit",
            "4. Payment Reminder",
            "5. AI SQL (9 Rules)",
        ]
    )

    with tabs[0]:
        st.markdown(
            """
            <div class="doc-card slate">
                <div class="doc-card-title">🏷️ GeneralQuery — Customer Directory & Product Catalog</div>
                <p class="doc-card-meta"><b>What it does:</b> Answers standalone questions about <code>customers</code> (email, city, phone) and <code>products</code> (category, catalog price, stock) without using invoice logic.</p>
                <p class="doc-card-meta"><b>Demo note:</b> Questions about customer spend or product sales automatically go to <code>InvoiceSkill</code> instead.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_copy_grid(
            [
                "Show all products in the electronics category.",
                "Find customer CUST-101's email.",
                "Which products have stock below 30?",
                "List all customers in Mumbai.",
            ]
        )

    with tabs[1]:
        st.markdown(
            """
            <div class="doc-card emerald">
                <div class="doc-card-title">Tool 1: invoice_summary (Full Invoice Card)</div>
                <p class="doc-card-meta"><b>What it does:</b> Deterministic Python + SQL tool that joins <code>invoices</code>, <code>customers</code>, JSONB <code>items</code>, and <code>products</code> for one invoice number.</p>
                <p class="doc-card-meta"><b>When it triggers:</b> Invoice ID (e.g. <code>INV-205</code>) + <i>full</i>, <i>summary</i>, <i>breakdown</i>, <i>receipt</i>, <i>statement</i>, or <i>document</i>.</p>
                <p class="doc-card-meta"><b>Output:</b> Customer contact card, status, ₹ total, and full itemized product table.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_copy_grid(
            [
                "Show full invoice summary for INV-205.",
                "Give me the complete breakdown of INV-214.",
                "Generate a receipt for INV-209.",
            ]
        )

    with tabs[2]:
        st.markdown(
            """
            <div class="doc-card emerald">
                <div class="doc-card-title">Tool 2: receivables_summary (Payment & Aging Report)</div>
                <p class="doc-card-meta"><b>What it does:</b> Totals all issued invoices by <code>payment_status</code> (<code>paid</code>, <code>unpaid</code>, <code>partially_paid</code>, <code>overdue</code>), computes collection %, and groups open dues into <code>0–15d</code>, <code>16–30d</code>, and <code>31+d</code> age buckets.</p>
                <p class="doc-card-meta"><b>When it triggers:</b> <i>receivable</i>, <i>aging</i>, <i>payment summary</i>, <i>payment overview</i>, or <i>collection rate</i>.</p>
                <p class="doc-card-meta"><b>Output:</b> Executive receivables summary + open invoices sorted oldest-first.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_copy_grid(
            [
                "Show receivables and aging summary.",
                "Give me a payment overview of our invoices.",
                "What is our collection rate and aging?",
            ]
        )

    with tabs[3]:
        st.markdown(
            """
            <div class="doc-card emerald">
                <div class="doc-card-title">Tool 3: invoice_audit (Data Integrity & Credit Risk Check)</div>
                <p class="doc-card-meta"><b>What it does:</b> Verifies (1) <code>qty × unit_price == line_total</code>, (2) <code>sum(line_total) == total_amount</code>, (3) billed vs catalog price drift, (4) excluded <code>void</code> invoice value, and (5) customers with both <code>overdue</code> and new <code>unpaid</code> invoices.</p>
                <p class="doc-card-meta"><b>When it triggers:</b> <i>audit</i>, <i>mismatch</i>, <i>discrepancy</i>, <i>calculation error</i>, <i>price drift</i>, <i>integrity check</i>, or <i>credit risk</i>.</p>
                <p class="doc-card-meta"><b>Output:</b> 5-row verification table (<code>PASS</code>, <code>INFO</code>, <code>ALERT</code> flagging e.g. <code>CUST-101</code>).</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_copy_grid(
            [
                "Audit all invoices for calculation errors or price mismatches.",
                "Run an integrity check on our invoices.",
                "Check for invoice discrepancies or credit risk.",
            ]
        )

    with tabs[4]:
        st.markdown(
            """
            <div class="doc-card emerald">
                <div class="doc-card-title">Tool 4: payment_reminder (Grounded Email Follow-Up Draft)</div>
                <p class="doc-card-meta"><b>What it does:</b> Queries real open issued invoices for a customer (or all overdue customers) and drafts a ready-to-send payment reminder using exact invoice numbers, dates, and ₹ totals from PostgreSQL.</p>
                <p class="doc-card-meta"><b>When it triggers:</b> <i>reminder</i>, <i>follow up</i>, <i>dunning</i>, or <i>draft</i> + <i>email</i>/<i>notice</i>/<i>payment</i>.</p>
                <p class="doc-card-meta"><b>Output:</b> Recipient email, subject, reminder body, and supporting open invoice table.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_copy_grid(
            [
                "Draft a payment reminder email for CUST-107.",
                "Write follow-up notices for all overdue customers.",
                "Prepare a dunning message for CUST-101.",
            ]
        )

    with tabs[5]:
        st.markdown(
            """
            <div class="doc-card">
                <div class="doc-card-title">Mode 5: sql_query (AI-Generated SQL + 9 Domain Rules)</div>
                <p class="doc-card-meta"><b>What it does:</b> Handles any custom invoice, spend, or product-sales question using 9 strict SQL rules (void exclusion, header-only <code>SUM</code> to avoid JSONB double counting, <code>CROSS JOIN LATERAL</code> for line items, <code>LEFT JOIN</code> for 0-invoice customers, relative date math).</p>
                <p class="doc-card-meta"><b>When it triggers:</b> Any invoice/billing/spend/sales question outside the 4 fixed tools.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_copy_grid(
            [
                "Show invoice INV-205.",
                "Show the latest invoice for customer CUST-101.",
                "Which customer does invoice INV-205 belong to?",
                "Which products are included in invoice INV-205?",
                "Show each product's quantity and price in invoice INV-205.",
                "Show all unpaid invoices.",
                "Show unpaid invoices above ₹10,000.",
                "Find invoices issued last month.",
                "Calculate the total value of unpaid invoices.",
                "How many invoices does each customer have?",
                "How much did customer CUST-101 spend?",
                "Show voided invoices.",
            ]
        )
