"""skills/invoice.py — Multi-capability InvoiceSkill (SQL rules + deterministic tools)."""

import re
from collections import defaultdict
from decimal import Decimal
from typing import Any

from database import execute_readonly_query
from query_engine import validate_sql


class InvoiceSkill:
    """Specialized skill providing invoice-domain SQL rules and deterministic invoice actions."""

    NAME = "InvoiceSkill"

    @staticmethod
    def get_prompt_rules() -> str:
        """Return strict SQL generation rules for invoice and billing queries."""
        return """
INVOICE DOMAIN RULES (CRITICAL - YOU MUST FOLLOW THESE):

1. VOID INVOICE EXCLUSION:
   Unless the user explicitly asks for 'void' or 'voided' invoices, ALWAYS exclude void invoices:
   WHERE i.invoice_status = :invoice_status (with parameter invoice_status = 'issued')
   or WHERE invoice_status = :invoice_status.

2. HEADER-ONLY AGGREGATION (PREVENTS DOUBLE COUNTING):
   When querying invoice counts, invoice-level totals (SUM(total_amount)), averages, statuses,
   or dates WITHOUT requesting individual line-item product details, query the `invoices` table directly.
   NEVER expand `jsonb_array_elements(items)` for invoice-level sums or counts, because expanding
   line items duplicates invoice header rows and multiplies totals by the number of line items!

3. CANONICAL JSONB LINE-ITEM EXPANSION PATTERN:
   When querying products, quantities, unit prices, or line totals inside an invoice,
   ALWAYS use this exact CROSS JOIN LATERAL pattern with explicit `AS item(value)` aliasing:

   SELECT
       p.product_id,
       p.name AS product_name,
       CAST(item.value ->> 'quantity' AS INTEGER) AS quantity,
       CAST(item.value ->> 'unit_price' AS NUMERIC) AS unit_price,
       CAST(item.value ->> 'line_total' AS NUMERIC) AS line_total
   FROM invoices AS i
   CROSS JOIN LATERAL jsonb_array_elements(i.items) AS item(value)
   JOIN products AS p ON p.product_id = (item.value ->> 'product_id')
   WHERE i.invoice_number = :invoice_number
   LIMIT 100

4. TYPE CAST RULE:
   ALWAYS use `CAST(x AS NUMERIC)` or `CAST(x AS INTEGER)` or `CAST(x AS DATE)`.
   NEVER use PostgreSQL double-colon syntax (e.g. `::numeric` or `::text`), because the `:`
   character is strictly reserved for SQLAlchemy named bind parameters (`:param_name`).

5. DATE CALCULATIONS:
   "Last month" means the previous calendar month:
   WHERE invoice_date >= DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')
     AND invoice_date < DATE_TRUNC('month', CURRENT_DATE)
   "This month" means:
   WHERE invoice_date >= DATE_TRUNC('month', CURRENT_DATE)

6. CASE-INSENSITIVE TEXT MATCHING:
   Use `LOWER(col) = LOWER(:param)` or `col ILIKE :param` when filtering customer names, cities,
   or product names/categories.

7. CUSTOMER INVOICE COUNTS & SPEND (LEFT JOIN):
   When asked how many invoices each customer has or total spend per customer, start from
   `customers AS c LEFT JOIN invoices AS i ON c.customer_id = i.customer_id AND i.invoice_status = :invoice_status`
   (with `invoice_status = 'issued'`) and use `COUNT(i.id)` and `COALESCE(SUM(i.total_amount), 0)`
   so customers with zero invoices are included with 0.

8. HISTORICAL VS CATALOG PRICE & NULL SAFETY:
   `item.value ->> 'unit_price'` is the billed unit price on that invoice, while `products.price`
   is the current catalog price. Always wrap nullable totals in `COALESCE(SUM(...), 0)`.

9. SCHEMA BOUNDARIES:
   `invoices` has `invoice_date` and `payment_status` ('unpaid', 'partially_paid', 'paid', 'overdue').
   There is no `due_date` or `paid_amount` column; use `(CURRENT_DATE - i.invoice_date)` for age in days.
""".strip()

    @staticmethod
    def detect_action(user_question: str) -> str:
        """Determine whether to run a specialized deterministic action or open-ended SQL."""
        q = user_question.lower()

        if any(
            kw in q
            for kw in (
                "audit",
                "mismatch",
                "discrepancy",
                "calculation error",
                "price drift",
                "integrity check",
                "credit risk",
            )
        ):
            return "invoice_audit"

        if any(
            kw in q
            for kw in (
                "receivable",
                "receivables",
                "aging",
                "ageing",
                "payment summary",
                "payment overview",
                "collection rate",
            )
        ):
            return "receivables_summary"

        if any(kw in q for kw in ("reminder", "follow up", "follow-up", "dunning")) or (
            "draft" in q and any(w in q for w in ("email", "message", "notice", "payment"))
        ):
            return "payment_reminder"

        if re.search(r"\binv-\d+\b", q) and any(
            kw in q
            for kw in (
                "full ",
                "breakdown",
                "complete detail",
                "summary",
                "receipt",
                "statement",
                "document",
            )
        ):
            return "invoice_summary"

        return "sql_query"

    @staticmethod
    def _run_safe_sql(sql: str, parameters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Validate SQL via SQLGlot AST allowlists and execute in a read-only transaction."""
        params = parameters or {}
        validated = validate_sql(sql, params)
        return execute_readonly_query(validated, params)

    @classmethod
    def execute_action(cls, action: str, user_question: str) -> dict[str, Any]:
        """Dispatch a specialized deterministic InvoiceSkill action."""
        if action == "invoice_summary":
            return cls._run_invoice_summary(user_question)
        if action == "receivables_summary":
            return cls._run_receivables_summary()
        if action == "invoice_audit":
            return cls._run_invoice_audit()
        if action == "payment_reminder":
            return cls._run_payment_reminder(user_question)
        raise ValueError(f"Unsupported deterministic InvoiceSkill action: {action}")

    @classmethod
    def _run_invoice_summary(cls, user_question: str) -> dict[str, Any]:
        match = re.search(r"\b(INV-\d+)\b", user_question, re.IGNORECASE)
        if not match:
            return {
                "status": "clarification_required",
                "answer": "Please specify the invoice number (for example, INV-205) for a full invoice summary.",
                "data": None,
            }

        invoice_number = match.group(1).upper()
        sql = """
        SELECT
            i.invoice_number,
            i.invoice_date,
            i.invoice_status,
            i.payment_status,
            i.total_amount,
            c.customer_id,
            c.name AS customer_name,
            c.email AS customer_email,
            c.city AS customer_city,
            p.product_id,
            p.name AS product_name,
            p.category,
            CAST(item.value ->> 'quantity' AS INTEGER) AS quantity,
            CAST(item.value ->> 'unit_price' AS NUMERIC) AS unit_price,
            CAST(item.value ->> 'line_total' AS NUMERIC) AS line_total
        FROM invoices AS i
        JOIN customers AS c ON c.customer_id = i.customer_id
        CROSS JOIN LATERAL jsonb_array_elements(i.items) AS item(value)
        JOIN products AS p ON p.product_id = (item.value ->> 'product_id')
        WHERE i.invoice_number = :invoice_number
        LIMIT 100
        """.strip()

        rows = cls._run_safe_sql(sql, {"invoice_number": invoice_number})
        if not rows:
            return {
                "status": "not_found",
                "answer": f"No invoice found with number {invoice_number}.",
                "data": [],
            }

        header = rows[0]
        answer = (
            f"**Invoice {header['invoice_number']}** ({header['invoice_date']})\n"
            f"- **Customer:** {header['customer_name']} (`{header['customer_id']}`, {header['customer_city']}) — {header['customer_email']}\n"
            f"- **Status:** `{header['invoice_status']}` | **Payment:** `{header['payment_status']}`\n"
            f"- **Line Items:** {len(rows)} | **Total Amount:** ₹{header['total_amount']}"
        )
        return {"status": "success", "answer": answer, "data": rows}

    @classmethod
    def _run_receivables_summary(cls) -> dict[str, Any]:
        status_sql = """
        SELECT
            i.payment_status,
            COUNT(i.id) AS invoice_count,
            COALESCE(SUM(i.total_amount), 0) AS total_amount
        FROM invoices AS i
        WHERE i.invoice_status = :invoice_status
        GROUP BY i.payment_status
        ORDER BY total_amount DESC
        LIMIT 100
        """.strip()

        open_sql = """
        SELECT
            i.invoice_number,
            i.customer_id,
            c.name AS customer_name,
            i.invoice_date,
            i.payment_status,
            i.total_amount,
            (CURRENT_DATE - i.invoice_date) AS days_since_issue
        FROM invoices AS i
        JOIN customers AS c ON c.customer_id = i.customer_id
        WHERE i.invoice_status = :invoice_status
          AND i.payment_status IN (:status_unpaid, :status_partial, :status_overdue)
        ORDER BY days_since_issue DESC
        LIMIT 100
        """.strip()

        status_rows = cls._run_safe_sql(status_sql, {"invoice_status": "issued"})
        if not status_rows:
            return {
                "status": "not_found",
                "answer": "No issued invoices found in the database.",
                "data": [],
            }

        open_rows = cls._run_safe_sql(
            open_sql,
            {
                "invoice_status": "issued",
                "status_unpaid": "unpaid",
                "status_partial": "partially_paid",
                "status_overdue": "overdue",
            },
        )

        by_status: dict[str, tuple[int, Decimal]] = {}
        total_billed = Decimal("0.00")
        for row in status_rows:
            amt = Decimal(str(row["total_amount"]))
            cnt = int(row["invoice_count"])
            by_status[row["payment_status"]] = (cnt, amt)
            total_billed += amt

        paid_amt = by_status.get("paid", (0, Decimal("0.00")))[1]
        open_amt = total_billed - paid_amt
        collection_pct = (paid_amt / total_billed * Decimal("100")) if total_billed > 0 else Decimal("0.00")

        bucket_0_15 = Decimal("0.00")
        bucket_16_30 = Decimal("0.00")
        bucket_31_plus = Decimal("0.00")
        for row in open_rows:
            days = int(row["days_since_issue"])
            amt = Decimal(str(row["total_amount"]))
            if days <= 15:
                bucket_0_15 += amt
            elif days <= 30:
                bucket_16_30 += amt
            else:
                bucket_31_plus += amt

        status_lines = [
            f"  - `{st}`: {cnt} invoice(s), ₹{amt:.2f}"
            for st, (cnt, amt) in by_status.items()
        ]
        answer = (
            f"**Receivables & Aging Summary (Issued Invoices)**\n"
            f"- **Total Billed:** ₹{total_billed:.2f} | **Collected (`paid`):** ₹{paid_amt:.2f} ({collection_pct:.1f}%)\n"
            f"- **Open Exposure (`unpaid` + `partially_paid` + `overdue`):** ₹{open_amt:.2f} across {len(open_rows)} invoice(s)\n"
            f"- **Breakdown by Payment Status:**\n" + "\n".join(status_lines) + "\n"
            f"- **Open Invoice Age (from `invoice_date`):** 0–15d: ₹{bucket_0_15:.2f} | 16–30d: ₹{bucket_16_30:.2f} | 31+d: ₹{bucket_31_plus:.2f}"
        )
        return {"status": "success", "answer": answer, "data": open_rows or status_rows}

    @classmethod
    def _run_invoice_audit(cls) -> dict[str, Any]:
        sql = """
        SELECT
            i.invoice_number,
            i.customer_id,
            c.name AS customer_name,
            i.invoice_date,
            i.invoice_status,
            i.payment_status,
            i.total_amount,
            p.product_id,
            p.name AS product_name,
            p.price AS catalog_price,
            CAST(item.value ->> 'quantity' AS INTEGER) AS quantity,
            CAST(item.value ->> 'unit_price' AS NUMERIC) AS billed_unit_price,
            CAST(item.value ->> 'line_total' AS NUMERIC) AS line_total
        FROM invoices AS i
        JOIN customers AS c ON c.customer_id = i.customer_id
        CROSS JOIN LATERAL jsonb_array_elements(i.items) AS item(value)
        JOIN products AS p ON p.product_id = (item.value ->> 'product_id')
        ORDER BY i.invoice_number ASC
        LIMIT 100
        """.strip()

        rows = cls._run_safe_sql(sql, {})
        if not rows:
            return {
                "status": "not_found",
                "answer": "No invoice line items found to audit.",
                "data": [],
            }

        line_math_errors: list[str] = []
        price_drifts: list[str] = []
        invoice_line_sums: dict[str, Decimal] = defaultdict(Decimal)
        invoice_meta: dict[str, dict[str, Any]] = {}
        customer_statuses: dict[str, set[str]] = defaultdict(set)
        customer_names: dict[str, str] = {}

        for row in rows:
            inv_num = row["invoice_number"]
            qty = int(row["quantity"])
            billed_price = Decimal(str(row["billed_unit_price"]))
            line_total = Decimal(str(row["line_total"]))
            catalog_price = Decimal(str(row["catalog_price"]))

            if Decimal(qty) * billed_price != line_total:
                line_math_errors.append(f"{inv_num} ({row['product_id']})")
            if billed_price != catalog_price:
                price_drifts.append(
                    f"{inv_num}/{row['product_id']} (billed ₹{billed_price:.2f} vs catalog ₹{catalog_price:.2f})"
                )

            invoice_line_sums[inv_num] += line_total
            invoice_meta[inv_num] = row
            if row["invoice_status"] == "issued":
                cust_id = row["customer_id"]
                customer_statuses[cust_id].add(row["payment_status"])
                customer_names[cust_id] = row["customer_name"]

        header_mismatches: list[str] = []
        void_invoices: list[str] = []
        void_total = Decimal("0.00")

        for inv_num, meta in invoice_meta.items():
            header_total = Decimal(str(meta["total_amount"]))
            if invoice_line_sums[inv_num] != header_total:
                header_mismatches.append(
                    f"{inv_num} (header ₹{header_total:.2f} vs items ₹{invoice_line_sums[inv_num]:.2f})"
                )
            if meta["invoice_status"] == "void":
                void_invoices.append(inv_num)
                void_total += header_total

        credit_risk_customers = [
            f"{cid} ({customer_names[cid]})"
            for cid, statuses in sorted(customer_statuses.items())
            if "overdue" in statuses and "unpaid" in statuses
        ]

        summary_rows = [
            {
                "check": "Line Item Math (qty * unit_price == line_total)",
                "status": "PASS" if not line_math_errors else "FAIL",
                "details": "All line items match" if not line_math_errors else ", ".join(line_math_errors),
            },
            {
                "check": "Header Total (total_amount == sum of line_total)",
                "status": "PASS" if not header_mismatches else "FAIL",
                "details": "All invoice headers match" if not header_mismatches else ", ".join(header_mismatches),
            },
            {
                "check": "Billed Price vs Catalog Price Drift",
                "status": "OK" if not price_drifts else "WARNING",
                "details": "All billed prices match current catalog" if not price_drifts else ", ".join(price_drifts),
            },
            {
                "check": "Voided Invoices Excluded from Revenue",
                "status": "INFO",
                "details": f"{len(void_invoices)} void invoice(s) ({', '.join(void_invoices) or 'none'}) totaling ₹{void_total:.2f}",
            },
            {
                "check": "Credit Risk (Overdue + New Unpaid Invoices)",
                "status": "OK" if not credit_risk_customers else "ALERT",
                "details": "None" if not credit_risk_customers else ", ".join(credit_risk_customers),
            },
        ]

        answer = (
            f"**Invoice Audit Report ({len(invoice_meta)} invoices checked)**\n"
            + "\n".join(f"- **{r['check']}:** `{r['status']}` — {r['details']}" for r in summary_rows)
        )
        return {"status": "success", "answer": answer, "data": summary_rows}

    @classmethod
    def _run_payment_reminder(cls, user_question: str) -> dict[str, Any]:
        cust_match = re.search(r"\b(CUST-\d+)\b", user_question, re.IGNORECASE)
        overdue_only = "overdue" in user_question.lower() and "unpaid" not in user_question.lower()

        params: dict[str, Any] = {"invoice_status": "issued"}
        status_placeholders: list[str] = []
        if overdue_only:
            params["status_overdue"] = "overdue"
            status_placeholders = [":status_overdue"]
        else:
            params["status_unpaid"] = "unpaid"
            params["status_partial"] = "partially_paid"
            params["status_overdue"] = "overdue"
            status_placeholders = [":status_unpaid", ":status_partial", ":status_overdue"]

        cust_filter = ""
        if cust_match:
            params["customer_id"] = cust_match.group(1).upper()
            cust_filter = "AND c.customer_id = :customer_id"

        sql = f"""
        SELECT
            c.customer_id,
            c.name AS customer_name,
            c.email AS customer_email,
            i.invoice_number,
            i.invoice_date,
            i.payment_status,
            i.total_amount
        FROM invoices AS i
        JOIN customers AS c ON c.customer_id = i.customer_id
        WHERE i.invoice_status = :invoice_status
          AND i.payment_status IN ({", ".join(status_placeholders)})
          {cust_filter}
        ORDER BY c.customer_id ASC, i.invoice_date ASC
        LIMIT 100
        """.strip()

        rows = cls._run_safe_sql(sql, params)
        if not rows:
            target = cust_match.group(1).upper() if cust_match else "any customer"
            return {
                "status": "not_found",
                "answer": f"No outstanding issued invoices found for {target} requiring a payment reminder.",
                "data": [],
            }

        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[row["customer_id"]].append(row)

        drafts: list[str] = []
        for cid, invs in grouped.items():
            cname = invs[0]["customer_name"]
            cemail = invs[0]["customer_email"]
            total_due = sum(Decimal(str(inv["total_amount"])) for inv in invs)
            inv_list = ", ".join(
                f"{inv['invoice_number']} ({inv['invoice_date']}, {inv['payment_status']}, ₹{inv['total_amount']})"
                for inv in invs
            )
            drafts.append(
                f"**To:** {cname} (`{cid}` <{cemail}>)\n"
                f"**Subject:** Payment Reminder — Open Invoices (Total: ₹{total_due:.2f})\n"
                f"Dear {cname}, this is a polite reminder regarding your open invoice(s): {inv_list}. "
                f"Total amount due: **₹{total_due:.2f}**. Please share payment confirmation at your earliest convenience."
            )

        answer = "\n\n---\n\n".join(drafts)
        return {"status": "success", "answer": answer, "data": rows}
