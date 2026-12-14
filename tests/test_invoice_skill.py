"""test_invoice_skill.py — Tests for multi-capability InvoiceSkill actions."""

from unittest.mock import patch
from skills.invoice import InvoiceSkill
from query_engine import validate_sql


def test_detect_action_routes_demo_questions_safely():
    """Original demo questions stay on sql_query while specialized tasks route to deterministic actions."""
    assert InvoiceSkill.detect_action("Show invoice INV-205.") == "sql_query"
    assert InvoiceSkill.detect_action("Which products are included in invoice INV-205?") == "sql_query"
    assert InvoiceSkill.detect_action("Calculate the total value of unpaid invoices.") == "sql_query"
    assert InvoiceSkill.detect_action("Show full invoice summary for INV-205.") == "invoice_summary"
    assert InvoiceSkill.detect_action("Show receivables and aging summary.") == "receivables_summary"
    assert InvoiceSkill.detect_action("Audit all invoices for calculation errors or price mismatches.") == "invoice_audit"
    assert InvoiceSkill.detect_action("Draft a payment reminder email for CUST-107.") == "payment_reminder"


def test_invoice_summary_action_runs_valid_sql():
    mock_rows = [
        {
            "invoice_number": "INV-205",
            "invoice_date": "2026-11-10",
            "invoice_status": "issued",
            "payment_status": "unpaid",
            "total_amount": "47700.00",
            "customer_id": "CUST-101",
            "customer_name": "Aarav Sharma",
            "customer_email": "aarav.sharma@example.com",
            "customer_city": "Mumbai",
            "product_id": "PROD-101",
            "product_name": "Laptop Pro X1",
            "category": "Electronics",
            "quantity": 1,
            "unit_price": "45000.00",
            "line_total": "45000.00",
        }
    ]
    with patch("skills.invoice.execute_readonly_query", return_value=mock_rows) as mock_exec:
        res = InvoiceSkill.execute_action("invoice_summary", "Show full invoice summary for INV-205.")
        assert res["status"] == "success"
        assert "INV-205" in res["answer"]
        assert "₹47700.00" in res["answer"]
        assert mock_exec.called
        sql, params = mock_exec.call_args[0]
        assert params == {"invoice_number": "INV-205"}
        assert "LIMIT 100" in validate_sql(sql, params)


def test_invoice_summary_without_id_requests_clarification():
    res = InvoiceSkill.execute_action("invoice_summary", "Show full invoice summary.")
    assert res["status"] == "clarification_required"


def test_receivables_summary_action():
    status_rows = [
        {"payment_status": "paid", "invoice_count": 2, "total_amount": "50000.00"},
        {"payment_status": "unpaid", "invoice_count": 1, "total_amount": "10000.00"},
    ]
    open_rows = [
        {
            "invoice_number": "INV-205",
            "customer_id": "CUST-101",
            "customer_name": "Aarav Sharma",
            "invoice_date": "2026-11-10",
            "payment_status": "unpaid",
            "total_amount": "10000.00",
            "days_since_issue": 34,
        }
    ]
    with patch("skills.invoice.execute_readonly_query", side_effect=[status_rows, open_rows]):
        res = InvoiceSkill.execute_action("receivables_summary", "Show receivables and aging summary.")
        assert res["status"] == "success"
        assert "Total Billed" in res["answer"]
        assert "₹60000.00" in res["answer"]
        assert "31+d: ₹10000.00" in res["answer"]


def test_invoice_audit_detects_mismatches_and_risk():
    rows = [
        {
            "invoice_number": "INV-203",
            "customer_id": "CUST-101",
            "customer_name": "Aarav Sharma",
            "invoice_date": "2026-10-20",
            "invoice_status": "issued",
            "payment_status": "overdue",
            "total_amount": "2400.00",
            "product_id": "PROD-102",
            "product_name": "Wireless Mouse",
            "catalog_price": "1200.00",
            "quantity": 2,
            "billed_unit_price": "1200.00",
            "line_total": "2400.00",
        },
        {
            "invoice_number": "INV-205",
            "customer_id": "CUST-101",
            "customer_name": "Aarav Sharma",
            "invoice_date": "2026-11-10",
            "invoice_status": "issued",
            "payment_status": "unpaid",
            "total_amount": "45000.00",
            "product_id": "PROD-101",
            "product_name": "Laptop Pro X1",
            "catalog_price": "45000.00",
            "quantity": 1,
            "billed_unit_price": "45000.00",
            "line_total": "45000.00",
        },
    ]
    with patch("skills.invoice.execute_readonly_query", return_value=rows):
        res = InvoiceSkill.execute_action("invoice_audit", "Audit all invoices.")
        assert res["status"] == "success"
        assert "PASS" in res["answer"]
        assert "CUST-101" in res["answer"]


def test_payment_reminder_action():
    rows = [
        {
            "customer_id": "CUST-107",
            "customer_name": "Rajesh Gupta",
            "customer_email": "rajesh.gupta@example.com",
            "invoice_number": "INV-209",
            "invoice_date": "2026-10-25",
            "payment_status": "overdue",
            "total_amount": "21200.00",
        }
    ]
    with patch("skills.invoice.execute_readonly_query", return_value=rows):
        res = InvoiceSkill.execute_action("payment_reminder", "Draft a payment reminder email for CUST-107.")
        assert res["status"] == "success"
        assert "Rajesh Gupta" in res["answer"]
        assert "INV-209" in res["answer"]
        assert "₹21200.00" in res["answer"]


def test_synthesize_answer_handles_none_and_currency():
    from agent import synthesize_answer

    assert "₹0.00" in synthesize_answer("Calculate the total value of unpaid invoices", [{"total": None}])
    assert synthesize_answer("Calculate the total value of unpaid invoices", [{"total": "144200.00"}]) == "Result: ₹144200.00"
    assert synthesize_answer("How many invoices are unpaid?", [{"count": 5}]) == "Result: 5"
    assert synthesize_answer("Find customer CUST-102 email", [{"email": "priya.patel@example.com"}]) == "Result: priya.patel@example.com"


def test_process_chat_dispatches_invoice_audit():
    from models import ChatRequest
    from agent import process_chat

    with patch("skills.invoice.execute_readonly_query", return_value=[]):
        resp = process_chat(ChatRequest(message="Audit all invoices for errors"))
        assert resp.capability_used == "InvoiceSkill:invoice_audit"
        assert resp.status == "not_found"
