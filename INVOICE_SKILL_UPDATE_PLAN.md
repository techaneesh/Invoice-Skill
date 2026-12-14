# Invoice-Skill: Re-Verified Audit & Implementation-Ready POC Update Plan

> **How to Use This Plan (For Developer or Lower-Effort Model):**
> Read **Section 0 (Do Not Touch)** first so you don't waste tokens/quota rewriting files that are already correct. Then apply Sections **3A through 3G** in order. All line references and code snippets match the current repository at `D:\github\Invoice-Skill`.

---

## 0. Files Already Correct (DO NOT Rewrite)

These files already satisfy the POC requirements and **must NOT be modified** (saves quota and avoids breaking existing PostgreSQL setup and API tests):
- `schema.sql` — Keep exact 3-table schema (`customers`, `products`, `invoices`) and `poc_readonly_user` role unchanged.
- `database.py` — Already enforces `SET TRANSACTION READ ONLY`, `SET LOCAL statement_timeout = '3000ms'`, and `Decimal` -> `"47700.00"` formatting.
- `models.py` — `ChatRequest`, `ChatResponse`, `RouteDecision`, `GeneratedSQL`, `LineItem`, `InvoiceSeed` are already sufficient as-is.
- `main.py` — FastAPI `/health` and `/api/chat` endpoints are already clean.
- `requirements.txt` — Dependencies are already pinned.
- `tests/conftest.py` and `tests/test_api.py` — Keep untouched (note: `test_api.py` patches `agent.generate_and_execute`, so `agent.py` MUST keep calling `generate_and_execute` directly for default `"sql_query"` routes!).

---

## 1. Verdict: What You Built Right vs. What Needs Fixing

### Already Done Correctly
1. Clean POC layering (`app.py` -> `main.py` -> `agent.py` -> `skills/invoice.py` + `query_engine.py` -> `database.py`).
2. Read-only DB security (`poc_readonly_user`, read-only transactions, SQLGlot AST parsing, `:param` binding, `LIMIT 100`).
3. Core invoice rules (`void` exclusion, header-only `SUM(total_amount)` to avoid JSONB double counting, `CROSS JOIN LATERAL jsonb_array_elements(i.items) AS item(value)`).

### Confirmed Issues to Fix Before Demo
1. **`skills/invoice.py` is only a prompt string**: Needs real multi-capability actions (`invoice_summary`, `receivables_summary`, `invoice_audit`, `payment_reminder`) alongside enriched `sql_query` rules.
2. **`agent.py` routing & answer bugs**:
   - `"Delete all invoices"` bypasses `destructive_keywords` (`"delete from"`) and matches `"invoices"` -> routes to `InvoiceSkill` instead of `rejected`.
   - Cross-table questions (`"How much did customer CUST-101 spend?"`, `"Which customers have not paid?"`, `"Top selling products"`) match `general_indicators` and route to `GeneralQuery`, which cannot query `invoices`.
   - Vague phrases (`"Show customer"`, `"Check stock"`) skip LLM `clarification_required`.
   - `synthesize_answer()` outputs `"Result: None"` when `SUM(...)` returns `NULL`, and omits `₹` on single-value monetary totals.
3. **`query_engine.py` AST validator bugs**:
   - Rejects `SELECT` aliases used in `ORDER BY` / `GROUP BY` / `HAVING` (e.g., `ORDER BY invoice_count DESC`).
   - Rejects derived subqueries (`FROM (SELECT ...) AS sub`) and skips unaliased column checks whenever any CTE is present (`not cte_names`).
   - Blocks safe functions (`TO_CHAR`, `AGE`, `DATE_PART`, `NULLIF`, `ABS`, `CEIL`, `FLOOR`, `CONCAT`, `LENGTH`, `SUBSTRING`, `JSONB_ARRAY_LENGTH`, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `GREATEST`, `LEAST`).
   - `:param` regex can match inside `'10:30:00'` string literals; `LIMIT :param` or trailing comments break `LIMIT` injection; `generate_sql()` leaks invoice-only void exclusion rule into `GeneralQuery`.
4. **`seed_data.py` hardcoded dates**: All 20 invoices use Sep–Oct 2026 dates (`2026-09-05` to `2026-10-18`), so Demo Question #8 (*"Find invoices issued last month."*) returns 0 rows in Dec 2026 or later.
5. **`app.py`, config & tests**: `app.py` does uncached `/health` checks and assumes `resp.json()` on non-200 HTTP errors; `.env.example` vs `llm_client.py`/`README.md` disagree on default `GEMINI_MODEL`; `tests/test_query_engine.py` has an outdated 6-invoice assertion that doesn't call `validate_sql()`.

---

## 2. Architecture Flow After Update (Preserves `test_api.py` & Saves Quota)

```text
User Question
   │
   ▼
[agent.py: route_intent()]
   ├─ Destructive / write attempt ──────────────────► status="error" (rejected)
   ├─ Ambiguous / missing entity ───────────────────► status="clarification_required"
   ├─ GeneralQuery (standalone customers/products) ─► agent.generate_and_execute(GENERAL_CATALOG_RULES)
   └─ InvoiceSkill ─────────────────────────────────► InvoiceSkill.detect_action(question)
         ├─ "invoice_audit"       ─► InvoiceSkill.execute_action() [deterministic SQL + Python checks]
         ├─ "receivables_summary" ─► InvoiceSkill.execute_action() [deterministic SQL + aging buckets]
         ├─ "payment_reminder"    ─► InvoiceSkill.execute_action() [deterministic SQL + reminder text]
         ├─ "invoice_summary"     ─► InvoiceSkill.execute_action() [deterministic SQL + full breakdown]
         └─ "sql_query" (default) ─► agent.generate_and_execute(InvoiceSkill.get_prompt_rules())
```

---

## 3. Exact Code Specifications (Implementation Guide)

### Step 3A: Update `query_engine.py`

Apply these targeted edits to `query_engine.py`:

1. **Expand `ALLOWED_FUNCTIONS`** (around line 79):
   Add: `"TO_CHAR"`, `"AGE"`, `"DATE_PART"`, `"NULLIF"`, `"ABS"`, `"CEIL"`, `"FLOOR"`, `"CONCAT"`, `"LENGTH"`, `"SUBSTRING"`, `"JSONB_ARRAY_LENGTH"`, `"ROW_NUMBER"`, `"RANK"`, `"DENSE_RANK"`, `"GREATEST"`, `"LEAST"`, `"DATE"`.

2. **Add comment & `::` check + string-safe parameter extraction at the top of `validate_sql()`** (lines 134–154):
   ```python
   # Strip single-quoted string literals before scanning for comments, :: casts, or :params
   scrubbed_sql = re.sub(r"'(?:''|[^'])*'", "''", sql_query)
   if "--" in scrubbed_sql or "/*" in scrubbed_sql or "*/" in scrubbed_sql:
       raise ValueError("SQL comments are not allowed.")
   if "::" in scrubbed_sql:
       raise ValueError("PostgreSQL :: casting is not allowed; use CAST(col AS TYPE).")

   placeholders = set(re.findall(r"(?<!:):([a-zA-Z_][a-zA-Z0-9_]*)(?!:)", scrubbed_sql))
   ```

3. **Fix CTE + Subquery + `ORDER BY` / `GROUP BY` / `HAVING` alias validation** (replace lines 180–265 logic in `validate_sql()`):
   - Helper to extract projected column names from an `exp.Select` or `exp.Union`:
     ```python
     def _extract_projected_cols(node: exp.Expression) -> tuple[set[str], bool]:
         cols: set[str] = set()
         has_star = False
         for select_node in ([node] if isinstance(node, exp.Select) else list(node.find_all(exp.Select))):
             for proj in select_node.expressions:
                 if isinstance(proj, exp.Star):
                     has_star = True
                 elif isinstance(proj, exp.Alias) and proj.alias:
                     cols.add(proj.alias.lower())
                 elif isinstance(proj, exp.Column) and proj.name:
                     if proj.name == "*":
                         has_star = True
                     else:
                         cols.add(proj.name.lower())
             break  # only top-level projections of this SELECT
         return cols, has_star
     ```
   - Track `cte_cols: dict[str, tuple[set[str], bool]] = {}` from `stmt.args.get("with")`.
   - Track `subquery_cols: dict[str, tuple[set[str], bool]] = {}` for every `exp.Subquery` with `sub.alias` (using `sub.this`).
   - Track `select_aliases: set[str] = set()` across all `exp.Select` nodes (`proj.alias.lower()` for `exp.Alias`).
   - When checking `exp.Table`:
     - If `tbl_name in ALLOWED_TABLES`: map `alias_to_table[alias] = tbl_name` and `alias_to_table[tbl_name] = tbl_name`.
     - Else if `tbl_name in cte_cols`: map `alias_to_table[alias] = tbl_name`.
     - Else if `tbl_name in {"item", "items"}`: map `alias_to_table[alias] = "item"`.
     - Else: raise `ValueError(f"Table '{tbl_name}' is not in the allowed tables list: {ALLOWED_TABLES}")`.
   - When checking `exp.Column`:
     - If `col_name == "*"`: `continue`.
     - If `table_qualifier`:
       - Resolve `resolved_table = alias_to_table.get(table_qualifier)`.
       - If `resolved_table in ALLOWED_COLUMNS`: enforce `col_name in ALLOWED_COLUMNS[resolved_table]`.
       - Else if `resolved_table in cte_cols` (or `table_qualifier in subquery_cols`):
         look up `(proj_cols, has_star)`; if `not has_star` and `col_name not in proj_cols`: raise `ValueError(...)`.
       - Else if `table_qualifier in ALLOWED_COLUMNS`: enforce `col_name in ALLOWED_COLUMNS[table_qualifier]`.
       - Else: raise `ValueError(...)`.
     - Else (unaliased column):
       - Collect `all_derived_cols = set().union(*(c for c, _ in list(cte_cols.values()) + list(subquery_cols.values())))` and `any_derived_star = any(s for _, s in list(cte_cols.values()) + list(subquery_cols.values()))`.
       - If `col.find_ancestor(exp.Order, exp.Group, exp.Having) is not None and col_name in select_aliases`: valid (`continue`).
       - Else if `col_name not in all_allowed_columns and col_name not in all_derived_cols and not any_derived_star`:
         raise `ValueError(f"Column '{col_name}' is not in the allowed schema columns.")`.

4. **Fix `LIMIT` clamping** (lines 323–360):
   - If `limit_node is not None` and `isinstance(limit_expr, exp.Placeholder)`:
     `raise ValueError("LIMIT must be a fixed integer <= 100, not a parameter.")`
   - When `needs_limit_injection` is `True` and `limit_node is not None`:
     use `re.compile(r"\bLIMIT\s+(?:ALL|-?\d+)\b", re.IGNORECASE)` so `LIMIT ALL` and `LIMIT -5` are replaced cleanly instead of appending a second `LIMIT 100`.
   - Keep `sql_query.rstrip("; \t\n") + f" LIMIT {limit_val}"` when no `LIMIT` existed.

5. **Remove invoice-only rule from generic `generate_sql()`** (line 386):
   - Delete `5. Exclude void invoices unless explicitly asked.` from `generate_sql()` (this stays solely in `InvoiceSkill.get_prompt_rules()`).

---

### Step 3B: Upgrade `skills/invoice.py` (Multi-Capability `InvoiceSkill`)

Keep `skills/invoice.py` as a single self-contained file. Import `re`, `from datetime import date`, `from decimal import Decimal`, `from typing import Any`, `from database import execute_readonly_query`, and `from query_engine import validate_sql`.

1. **Expand `InvoiceSkill.get_prompt_rules() -> str`** — keep rules 1–5 and add rules 6–9:
   - **Rule 6 (Case-insensitive text search)**: Use `LOWER(col) = LOWER(:param)` or `col ILIKE :param` for customer names, cities, and product names/categories.
   - **Rule 7 (`LEFT JOIN` for customer counts/totals)**: When asked *"How many invoices does each customer have?"* or per-customer totals, start from `customers AS c LEFT JOIN invoices AS i ON c.customer_id = i.customer_id AND i.invoice_status = :invoice_status` (`invoice_status = 'issued'`) and use `COUNT(i.id)` and `COALESCE(SUM(i.total_amount), 0)` so customers with 0 invoices (`CUST-119`, `CUST-120`) appear with `0`.
   - **Rule 8 (Historical `unit_price` vs catalog `price` & `COALESCE`)**: `item.value ->> 'unit_price'` is the historical billed price on the invoice; `products.price` is the current catalog price. Always wrap nullable aggregations in `COALESCE(SUM(...), 0)`.
   - **Rule 9 (Schema boundaries)**: `invoices` has `invoice_date` and `payment_status` (`unpaid`, `partially_paid`, `paid`, `overdue`), NOT `due_date` or `paid_amount`. Use `(CURRENT_DATE - i.invoice_date)` for age in days.

2. **Add `InvoiceSkill.detect_action(user_question: str) -> str`**:
   ```python
   @staticmethod
   def detect_action(user_question: str) -> str:
       q = user_question.lower()
       if any(k in q for k in ("audit", "mismatch", "discrepancy", "calculation error", "price drift", "integrity check", "credit risk")):
           return "invoice_audit"
       if any(k in q for k in ("receivable", "receivables", "aging", "ageing", "payment summary", "payment overview", "collection rate")):
           return "receivables_summary"
       if any(k in q for k in ("reminder", "follow up", "follow-up", "dunning")) or (
           "draft" in q and any(w in q for w in ("email", "message", "notice", "payment"))
       ):
           return "payment_reminder"
       if re.search(r"\binv-\d+\b", q) and any(
           k in q for k in ("full ", "breakdown", "complete detail", "summary", "receipt", "statement", "document")
       ):
           return "invoice_summary"
       return "sql_query"
   ```

3. **Add `InvoiceSkill.execute_action(action: str, user_question: str) -> dict[str, Any]`** supporting the 4 deterministic actions (every query MUST call `validate_sql(sql, params)` then `execute_readonly_query(validated, params)`):

   - **`_run_invoice_summary(user_question)`**:
     Extract `INV-\d+` via regex (`if not match`, return `{"status": "clarification_required", "answer": "Please specify the invoice number (e.g., INV-205) for the full breakdown.", "data": None}`). Run:
     ```sql
     SELECT
         i.invoice_number, i.invoice_date, i.invoice_status, i.payment_status, i.total_amount,
         c.customer_id, c.name AS customer_name, c.email AS customer_email, c.city AS customer_city,
         p.product_id, p.name AS product_name, p.category,
         CAST(item.value ->> 'quantity' AS INTEGER) AS quantity,
         CAST(item.value ->> 'unit_price' AS NUMERIC) AS unit_price,
         CAST(item.value ->> 'line_total' AS NUMERIC) AS line_total
     FROM invoices AS i
     JOIN customers AS c ON c.customer_id = i.customer_id
     CROSS JOIN LATERAL jsonb_array_elements(i.items) AS item(value)
     JOIN products AS p ON p.product_id = (item.value ->> 'product_id')
     WHERE i.invoice_number = :invoice_number
     LIMIT 100
     ```
     Params: `{"invoice_number": inv_num}`. If no rows -> return `status="not_found"`. Else format header summary (Invoice #, Date, Status, Payment Status, Customer Name/ID/City/Email, Item Count, Total `₹...`) + return `data=rows`.

   - **`_run_receivables_summary()`**:
     Query 1 (status breakdown):
     ```sql
     SELECT i.payment_status, COUNT(i.id) AS invoice_count, COALESCE(SUM(i.total_amount), 0) AS total_amount
     FROM invoices AS i
     WHERE i.invoice_status = :invoice_status
     GROUP BY i.payment_status
     ORDER BY total_amount DESC
     LIMIT 100
     ```
     Query 2 (open receivables with age in days):
     ```sql
     SELECT i.invoice_number, i.customer_id, c.name AS customer_name, i.invoice_date, i.payment_status,
            i.total_amount, (CURRENT_DATE - i.invoice_date) AS days_since_issue
     FROM invoices AS i
     JOIN customers AS c ON c.customer_id = i.customer_id
     WHERE i.invoice_status = :invoice_status
       AND i.payment_status IN (:status_unpaid, :status_partial, :status_overdue)
     ORDER BY days_since_issue DESC
     LIMIT 100
     ```
     Params for Q2: `{"invoice_status": "issued", "status_unpaid": "unpaid", "status_partial": "partially_paid", "status_overdue": "overdue"}`.
     Compute with `Decimal`: total issued billed, paid total, open receivables (`unpaid + partially_paid + overdue`), collection `%`, and aging buckets (`0-15d`, `16-30d`, `31+d` from `days_since_issue`). Return formatted markdown summary + `data=open_rows` (or `status_rows` if `open_rows` empty).

   - **`_run_invoice_audit()`**:
     Query all invoices with line items (`params={}`):
     ```sql
     SELECT i.invoice_number, i.customer_id, c.name AS customer_name, i.invoice_date,
            i.invoice_status, i.payment_status, i.total_amount,
            p.product_id, p.name AS product_name, p.price AS catalog_price,
            CAST(item.value ->> 'quantity' AS INTEGER) AS quantity,
            CAST(item.value ->> 'unit_price' AS NUMERIC) AS billed_unit_price,
            CAST(item.value ->> 'line_total' AS NUMERIC) AS line_total
     FROM invoices AS i
     JOIN customers AS c ON c.customer_id = i.customer_id
     CROSS JOIN LATERAL jsonb_array_elements(i.items) AS item(value)
     JOIN products AS p ON p.product_id = (item.value ->> 'product_id')
     ORDER BY i.invoice_number ASC
     LIMIT 100
     ```
     In Python using `Decimal`:
     1. Check `Decimal(str(qty)) * Decimal(billed_unit_price) != Decimal(line_total)` -> line math errors.
     2. Group per invoice: check `sum(line_total) != Decimal(total_amount)` -> header total mismatches.
     3. Check `Decimal(billed_unit_price) != Decimal(catalog_price)` -> price drift items.
     4. Count `void` invoices & total excluded amount.
     5. Find customers with BOTH an `issued` `overdue` invoice AND an `issued` `unpaid` invoice -> credit risk customers.
     Return concise structured audit report + list of summary/issue dicts as `data` (at least 1 summary row so `status="success"` and table renders cleanly).

   - **`_run_payment_reminder(user_question)`**:
     Extract optional `CUST-\d+`.
     If `CUST-xxx` present, filter `AND c.customer_id = :customer_id`; otherwise select all open `issued` invoices (`payment_status IN (:status_unpaid, :status_partial, :status_overdue)` — or only `:status_overdue` if `"overdue"` in question and `"unpaid"` not in question) ordered by `i.invoice_date ASC`.
     If empty -> `status="not_found"` with clear message (`"No outstanding issued invoices found requiring a payment reminder."`).
     Else format a clean, grounded reminder notice grouping by customer (Customer Name, Email, Invoice Numbers, Dates, Statuses, `₹` Total Due) + `data=rows`.

---

### Step 3C: Update `agent.py`

1. **Fix `route_intent()` destructive & fast-path checks** (lines 14–62):
   - Replace `destructive_keywords` with regex checks (`re.IGNORECASE`):
     ```python
     destructive_patterns = [
         r"\b(drop|truncate|alter|grant|revoke)\b",
         r"\bdelete\b\s+(from|all|invoices?|customers?|products?|records?|rows?|data)\b",
         r"\b(insert\s+into|update\s+\w+\s+set)\b",
         r"\bupdate\b.*\b(invoice|invoices|inv-\d+|customer|customers|cust-\d+|product|products|prod-\d+|status|price|stock|amount)\b",
         r"\b(remove|modify|edit|change|mark)\b.*\b(invoice|invoices|inv-\d+|customer|customers|cust-\d+|product|products|prod-\d+|payment_status|invoice_status|total_amount|price|stock)\b",
         r"\b(insert|add)\b.*\b(into|new)\b.*\b(invoice|invoices|customer|customers|product|products|table|row|record)\b",
         r"\b(pg_catalog|information_schema|pg_sleep|pg_read_file)\b",
     ]
     ```
     If any matches `lowered` -> `RouteDecision(capability="rejected", clarification_question=None)`.
   - Expand `invoice_indicators`:
     ```python
     invoice_indicators = [
         "invoice", "invoices", "inv-", "unpaid", "overdue", "partially_paid",
         "paid", "billing", "billed", "revenue", "spend", "spent", "bought",
         "purchase", "purchased", "sold", "sales", "selling", "owe", "owes",
         "receivable", "receivables", "aging", "ageing", "audit", "reminder",
         "payment", "who bought", "highest invoice", "which customer has the most invoices",
     ]
     ```
   - Narrow `general_indicators` fast-path so vague 2–3 word queries fall through to `call_llm` (allowing `clarification_required`), while specific catalog/customer queries still save LLM quota:
     ```python
     has_specific_entity = bool(re.search(r"\b(cust-\d+|prod-\d+)\b", lowered))
     specific_general_terms = [
         "all products", "all customers", "category", "catalog",
         "electronics", "accessories", "software", "furniture",
         "email", "phone", "city", "stock",
     ]
     if not any(ind in lowered for ind in invoice_indicators):
         if has_specific_entity or (len(lowered.split()) >= 4 and any(t in lowered for t in specific_general_terms)):
             return RouteDecision(capability="GeneralQuery", clarification_question=None)
     ```
   - Update `system_prompt` rule #1 & #2 in `route_intent()` to explicitly note that customer spend, product sales, and payment inquiries route to `InvoiceSkill`.

2. **Fix `synthesize_answer()` single-value handling** (lines 104–106):
   ```python
   _MONETARY_HINTS = ("amount", "total", "value", "revenue", "spend", "spent", "price", "cost", "sum", "paid", "unpaid", "overdue", "₹")
   _COUNT_HINTS = ("how many", "count", "quantity", "qty", "stock")

   if len(data) == 1 and len(data[0]) == 1:
       key, val = list(data[0].items())[0]
       q_low = user_question.lower()
       k_low = key.lower()
       is_monetary = any(h in k_low or h in q_low for h in _MONETARY_HINTS) and not any(c in k_low for c in ("count", "qty", "quantity"))
       if val is None:
           return "No matching records found (₹0.00)." if is_monetary else "No matching records were found."
       if is_monetary:
           return f"Result: ₹{val}"
       return f"Result: {val}"
   ```

3. **Update `process_chat()` for `InvoiceSkill` multi-action dispatch** (lines 170–219):
   - When `route.capability == "InvoiceSkill"`:
     - Call `action = InvoiceSkill.detect_action(request.message)`.
     - If `action == "sql_query"`:
       keep the existing `rows, validated_sql = generate_and_execute(user_question=request.message, skill_rules=InvoiceSkill.get_prompt_rules(), max_retries=1)` path! (Preserves `test_api.py` mock on `agent.generate_and_execute`!).
     - Else:
       call `res = InvoiceSkill.execute_action(action, request.message)` inside `try/except`:
       return `ChatResponse` directly using `capability_used=f"InvoiceSkill:{action}"`, `status=res["status"]`, `answer=res["answer"]`, `data=res.get("data")`.
   - For `GeneralQuery`, update `GENERAL CATALOG RULES` (lines 176–181) to include:
     `4. Use LOWER(col) = LOWER(:param) or col ILIKE :param for case-insensitive text filtering (e.g., category, city, name).`

---

### Step 3D: Update `seed_data.py` (Relative Dates, No Schema Change)

Add helper functions at top of `seed_data.py`:
```python
import calendar
from datetime import date

def _months_ago_date(months_ago: int, day: int, cap_today: bool = False) -> str:
    today = date.today()
    year = today.year
    month = today.month - months_ago
    while month <= 0:
        month += 12
        year -= 1
    max_day = calendar.monthrange(year, month)[1]
    safe_day = min(day, max_day)
    if cap_today and months_ago == 0:
        safe_day = min(safe_day, today.day)
    return date(year, month, safe_day).isoformat()
```
Update `RAW_INVOICES_DATA` `invoice_date` values (preserving all 20 invoice numbers, items, totals, and statuses):
- `INV-201`: `_months_ago_date(2, 5)`
- `INV-202`: `_months_ago_date(2, 15)`
- `INV-203`: `_months_ago_date(2, 20)`
- `INV-204`: `_months_ago_date(1, 1)`
- `INV-205`: `_months_ago_date(1, 10)` *(stays latest invoice for CUST-101, AND appears in "last month"!)*
- `INV-206`..`INV-213`: `_months_ago_date(1, 12..25)` *(7 issued + 1 void in last calendar month!)*
- `INV-214`..`INV-220`: `_months_ago_date(0, 2..14, cap_today=True)` *(current month)*

> Note: After updating `seed_data.py`, run `python seed_data.py` once to refresh rows in PostgreSQL.

---

### Step 3E: Update `app.py`

1. Cache `/health` check with `@st.cache_data(ttl=10)` so Streamlit doesn't stall on every rerun.
2. Check HTTP status / JSON parsing safely:
   ```python
   resp = requests.post(f"{API_URL}/api/chat", json={"message": user_prompt, "session_id": "streamlit-session"}, timeout=30)
   if not resp.ok:
       payload = {"status": "error", "answer": f"API returned HTTP {resp.status_code}", "error": resp.text, "data": None, "capability_used": None}
   else:
       payload = resp.json()
   ```
3. Add 4 Quick Demo buttons in `demo_questions` for the new capabilities:
   - `"Show full invoice summary for INV-205."`
   - `"Show receivables and aging summary."`
   - `"Audit all invoices for calculation errors or price mismatches."`
   - `"Draft a payment reminder email for CUST-107."`
   - `"How much did customer CUST-101 spend?"`

---

### Step 3F: Align Config & Docs (`.env.example`, `llm_client.py`, `README.md`)

- Standardize the default `GEMINI_MODEL` across `.env.example` (line 10), `llm_client.py` (line 46), and `README.md` (line 57) once the user confirms which model (`gemini-2.0-flash` vs `gemini-3.5-flash-lite`).
- Update `README.md` Demo Questions section to include the new `InvoiceSkill` capabilities.

---

### Step 3G: Update & Expand `tests/`

1. **`tests/test_routing.py`**:
   - Add tests verifying:
     - `"Delete all invoices"` -> `rejected`
     - `"Mark invoice INV-205 as paid"` -> `rejected`
     - `"How much did customer CUST-101 spend?"` -> `InvoiceSkill`
     - `"Which customers have not paid?"` -> `InvoiceSkill`
     - `"Top selling products"` -> `InvoiceSkill`
     - `"Show customer"` -> calls `call_llm` and returns `clarification_required` when mocked.
2. **`tests/test_security.py`**:
   - Add tests verifying:
     - `SELECT c.name, COUNT(i.id) AS invoice_count FROM customers AS c LEFT JOIN invoices AS i ON c.customer_id = i.customer_id GROUP BY c.name ORDER BY invoice_count DESC` passes `validate_sql()`.
     - Subquery `SELECT sub.total_spent FROM (SELECT customer_id, SUM(total_amount) AS total_spent FROM invoices GROUP BY customer_id) AS sub` passes `validate_sql()`, while unknown `sub.secret` fails.
     - CTE bypass blocked: `WITH t AS (SELECT 1 AS x) SELECT password FROM customers` fails `validate_sql()`.
     - SQL comments (`SELECT * FROM customers -- comment`) fail `validate_sql()`.
     - String literal with colon (`SELECT * FROM customers WHERE email = :email OR city = 'a:b'`) passes when `parameters={"email": "x"}`.
     - `LIMIT :limit` fails cleanly instead of producing double `LIMIT`.
3. **`tests/test_query_engine.py`**:
   - Update `test_header_aggregation_prevents_double_counting` to run `validate_sql()` on the header-only `SUM(total_amount)` query AND assert the actual 20-invoice `unpaid` + `issued` sum from `RAW_INVOICES_DATA` (`INV-202` 2500 + `INV-205` 47700 + `INV-212` 27000 + `INV-218` 7000 + `INV-220` 60000 = `144200.00`).
4. **`tests/test_invoice_skill.py` [NEW]**:
   - Test `InvoiceSkill.detect_action()` for all 5 actions (and verify all 12 original demo questions map to `"sql_query"`).
   - Test `execute_action("invoice_summary", ...)`, `execute_action("receivables_summary", ...)`, `execute_action("invoice_audit", ...)`, and `execute_action("payment_reminder", ...)` with mocked `execute_readonly_query` while keeping real `validate_sql()` active!

---

## 4. Verification Commands

```powershell
# 1. Install dependencies (if not yet installed in active Python / venv)
pip install -r requirements.txt

# 2. Run automated test suite
pytest tests/ -v

# 3. Re-seed PostgreSQL with dynamic relative dates (no schema change needed)
python seed_data.py
```
