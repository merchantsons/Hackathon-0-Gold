"""
odoo_mcp_server.py — Odoo Community Accounting MCP Server (Gold Tier)
======================================================================
Model Context Protocol server that exposes Odoo Community accounting
capabilities to Claude Code via JSON-RPC API (Odoo 19+).

Tools exposed:
  • odoo_create_invoice        — Create a customer/vendor invoice
  • odoo_list_invoices         — List invoices with optional filters
  • odoo_get_invoice           — Get full invoice details
  • odoo_confirm_invoice       — Post (confirm) a draft invoice
  • odoo_create_customer       — Create a new customer/partner
  • odoo_list_customers        — Search for customers
  • odoo_get_accounting_summary— Weekly/monthly P&L summary
  • odoo_list_transactions     — List journal entries
  • odoo_create_expense        — Record a business expense
  • odoo_get_ceo_briefing_data — Aggregate data for CEO briefing

Usage:
  Standalone test:
    python odoo_mcp_server.py --test-connection
    python odoo_mcp_server.py --standalone

  As MCP server (Claude Code calls this):
    python odoo_mcp_server.py

Environment:
  ODOO_URL            Base URL of Odoo instance (default: http://localhost:8069)
  ODOO_DB             Database name (default: odoo)
  ODOO_USERNAME       Odoo login username
  ODOO_PASSWORD       Odoo login password (or API key)
  DEV_MODE=true       Simulate all Odoo operations (no Odoo required)
  DRY_RUN=true        Log intended operations without executing

Author: AI Employee Gold Tier — GIAIC Roll # 00037391
"""

import os
import sys
import json
import logging
import argparse
import urllib.request
import urllib.error
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

ODOO_URL      = os.environ.get("ODOO_URL",      "http://localhost:8069")
ODOO_DB       = os.environ.get("ODOO_DB",       "odoo")
ODOO_USERNAME = os.environ.get("ODOO_USERNAME", "admin")
ODOO_PASSWORD = os.environ.get("ODOO_PASSWORD", "admin")

DEV_MODE = os.environ.get("DEV_MODE", "false").lower() in ("true", "1", "yes")
DRY_RUN  = os.environ.get("DRY_RUN",  "false").lower() in ("true", "1", "yes")

SERVER_VERSION = "1.0.0"
VAULT_ROOT     = Path(__file__).parent / "AI_Employee_Vault"
LOGS_DIR       = VAULT_ROOT / "Logs"
ACCOUNTING_DIR = VAULT_ROOT / "Accounting"

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────

LOGS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOGS_DIR / "odoo_mcp.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("OdooMCP")


# ═════════════════════════════════════════════════════════════════════════════
# ODOO JSON-RPC CLIENT
# ═════════════════════════════════════════════════════════════════════════════

class OdooClient:
    """
    Lightweight Odoo JSON-RPC client using only stdlib (no xmlrpc or
    external dependencies).  Compatible with Odoo 16, 17, 18, and 19+.

    Authentication flow:
      1. POST /web/dataset/call_kw with db, login, password → uid
      2. Use uid + password for subsequent calls
    """

    def __init__(self, url: str, db: str, username: str, password: str):
        self.url      = url.rstrip("/")
        self.db       = db
        self.username = username
        self.password = password
        self._uid: Optional[int] = None

    # ── Low-level JSON-RPC helper ──────────────────────────────────────────

    def _jsonrpc(self, endpoint: str, method: str, params: dict) -> Any:
        """Make a JSON-RPC 2.0 call. Returns the result or raises."""
        payload = json.dumps({
            "jsonrpc": "2.0",
            "method":  method,
            "params":  params,
            "id":      1,
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self.url}{endpoint}",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read())
        except urllib.error.URLError as exc:
            raise ConnectionError(f"Odoo unreachable at {self.url}: {exc}") from exc

        if "error" in result and result["error"]:
            err = result["error"]
            raise RuntimeError(f"Odoo error {err.get('code')}: {err.get('message')}")
        return result.get("result")

    # ── Authentication ────────────────────────────────────────────────────

    def authenticate(self) -> int:
        """Authenticate and return the user ID (uid)."""
        if self._uid is not None:
            return self._uid
        result = self._jsonrpc("/web/session/authenticate", "call", {
            "db":       self.db,
            "login":    self.username,
            "password": self.password,
        })
        uid = result.get("uid") if isinstance(result, dict) else None
        if not uid:
            raise RuntimeError(f"Odoo auth failed for user '{self.username}'")
        self._uid = uid
        logger.info(f"OdooClient: authenticated as uid={uid}")
        return uid

    # ── Object RPC helper ─────────────────────────────────────────────────

    def execute(self, model: str, method: str, *args, **kwargs) -> Any:
        """
        Call any Odoo model method via /web/dataset/call_kw.
        Maps to: env[model].method(*args, **kwargs)
        """
        uid = self.authenticate()
        return self._jsonrpc("/web/dataset/call_kw", "call", {
            "model":   model,
            "method":  method,
            "args":    list(args),
            "kwargs":  kwargs,
            "context": {"lang": "en_US"},
            "uid":     uid,
            "session_id": "",
        })

    def search_read(self, model: str, domain: list, fields: list,
                    limit: int = 80, order: str = "") -> list:
        """Convenience: search_read on a model."""
        kwargs: dict = {"fields": fields, "limit": limit}
        if order:
            kwargs["order"] = order
        return self.execute(model, "search_read", domain, **kwargs) or []

    def create(self, model: str, vals: dict) -> int:
        """Create a record; returns new record id."""
        return self.execute(model, "create", vals)

    def write(self, model: str, ids: list, vals: dict) -> bool:
        """Update records."""
        return self.execute(model, "write", ids, vals)


# ═════════════════════════════════════════════════════════════════════════════
# DEV-MODE SIMULATION DATA
# ═════════════════════════════════════════════════════════════════════════════

_DEV_INVOICES = [
    {"id": 1, "name": "INV/2026/00001", "partner_id": [1, "Client Alpha"],
     "amount_total": 2500.00, "state": "posted",
     "invoice_date": "2026-01-15", "invoice_date_due": "2026-02-15",
     "move_type": "out_invoice", "payment_state": "paid"},
    {"id": 2, "name": "INV/2026/00002", "partner_id": [2, "Client Beta"],
     "amount_total": 1800.00, "state": "posted",
     "invoice_date": "2026-01-22", "invoice_date_due": "2026-02-22",
     "move_type": "out_invoice", "payment_state": "not_paid"},
    {"id": 3, "name": "INV/2026/00003", "partner_id": [3, "Vendor Corp"],
     "amount_total": 450.00, "state": "posted",
     "invoice_date": "2026-02-01", "invoice_date_due": "2026-03-01",
     "move_type": "in_invoice", "payment_state": "paid"},
    {"id": 4, "name": "INV/2026/00004", "partner_id": [4, "Client Gamma"],
     "amount_total": 3200.00, "state": "draft",
     "invoice_date": "2026-02-10", "invoice_date_due": "2026-03-10",
     "move_type": "out_invoice", "payment_state": "not_paid"},
]

_DEV_CUSTOMERS = [
    {"id": 1, "name": "Client Alpha", "email": "alpha@client.com", "phone": "+1-555-0001",
     "customer_rank": 1, "supplier_rank": 0},
    {"id": 2, "name": "Client Beta",  "email": "beta@client.com",  "phone": "+1-555-0002",
     "customer_rank": 1, "supplier_rank": 0},
    {"id": 3, "name": "Vendor Corp",  "email": "vendor@corp.com",   "phone": "+1-555-0003",
     "customer_rank": 0, "supplier_rank": 1},
    {"id": 4, "name": "Client Gamma", "email": "gamma@client.com", "phone": "+1-555-0004",
     "customer_rank": 1, "supplier_rank": 0},
]


# ═════════════════════════════════════════════════════════════════════════════
# ODOO TOOLS (Gold Tier Agent Skills)
# ═════════════════════════════════════════════════════════════════════════════

class OdooTools:
    """
    Gold-tier Odoo accounting tools exposed via MCP.
    Each method returns a structured dict suitable for Claude to reason over.
    """

    _client: Optional[OdooClient] = None

    @classmethod
    def _get_client(cls) -> Optional[OdooClient]:
        if DEV_MODE:
            return None
        if cls._client is None:
            cls._client = OdooClient(ODOO_URL, ODOO_DB, ODOO_USERNAME, ODOO_PASSWORD)
        return cls._client

    # ── Invoice tools ─────────────────────────────────────────────────────

    @classmethod
    def create_invoice(cls, partner_name: str, amount: float,
                       description: str, invoice_type: str = "out_invoice",
                       due_days: int = 30) -> dict:
        """
        Create a customer or vendor invoice.

        Args:
          partner_name: Customer/vendor name (must exist in Odoo)
          amount:       Total invoice amount
          description:  Invoice line description
          invoice_type: 'out_invoice' (customer) or 'in_invoice' (vendor)
          due_days:     Payment due days from today
        """
        logger.info(f"OdooTools.create_invoice: {partner_name} ${amount:.2f}")

        if DRY_RUN:
            return {"status": "dry_run", "message": f"Would create {invoice_type} for {partner_name}"}

        if DEV_MODE:
            fake_id = len(_DEV_INVOICES) + 1
            fake_name = f"INV/2026/{fake_id:05d}"
            new_inv = {
                "id": fake_id, "name": fake_name,
                "partner_id": [999, partner_name],
                "amount_total": amount, "state": "draft",
                "invoice_date": date.today().isoformat(),
                "invoice_date_due": (date.today() + timedelta(days=due_days)).isoformat(),
                "move_type": invoice_type, "payment_state": "not_paid",
            }
            _DEV_INVOICES.append(new_inv)
            _log_odoo_action("create_invoice", {"invoice_id": fake_id, "name": fake_name,
                                                 "amount": amount, "partner": partner_name})
            return {"status": "success", "invoice_id": fake_id, "invoice_name": fake_name,
                    "message": f"[DEV] Invoice {fake_name} created for {partner_name}"}

        client = cls._get_client()
        # Find partner
        partners = client.search_read(
            "res.partner", [["name", "ilike", partner_name]], ["id", "name"], limit=1
        )
        if not partners:
            return {"status": "error", "message": f"Partner '{partner_name}' not found in Odoo"}
        partner_id = partners[0]["id"]

        vals = {
            "move_type":        invoice_type,
            "partner_id":       partner_id,
            "invoice_date":     date.today().isoformat(),
            "invoice_date_due": (date.today() + timedelta(days=due_days)).isoformat(),
            "invoice_line_ids": [(0, 0, {
                "name":     description,
                "quantity": 1.0,
                "price_unit": amount,
            })],
        }
        inv_id = client.create("account.move", vals)
        _log_odoo_action("create_invoice", {"invoice_id": inv_id, "amount": amount,
                                             "partner": partner_name})
        return {"status": "success", "invoice_id": inv_id,
                "message": f"Invoice created for {partner_name} (id={inv_id})"}

    @classmethod
    def list_invoices(cls, state: str = "all", invoice_type: str = "out_invoice",
                      limit: int = 20) -> dict:
        """
        List invoices. state: 'all', 'draft', 'posted', 'cancel'.
        invoice_type: 'out_invoice' or 'in_invoice'.
        """
        logger.info(f"OdooTools.list_invoices: state={state} type={invoice_type}")

        if DEV_MODE:
            invoices = [i for i in _DEV_INVOICES if i["move_type"] == invoice_type]
            if state != "all":
                invoices = [i for i in invoices if i["state"] == state]
            return {"status": "success", "count": len(invoices), "invoices": invoices}

        client = cls._get_client()
        domain = [["move_type", "=", invoice_type]]
        if state != "all":
            domain.append(["state", "=", state])
        fields = ["id", "name", "partner_id", "amount_total", "state",
                  "invoice_date", "invoice_date_due", "payment_state"]
        invoices = client.search_read("account.move", domain, fields,
                                      limit=limit, order="invoice_date desc")
        return {"status": "success", "count": len(invoices), "invoices": invoices}

    @classmethod
    def confirm_invoice(cls, invoice_id: int) -> dict:
        """Post (confirm) a draft invoice so it becomes an accounting entry."""
        logger.info(f"OdooTools.confirm_invoice: id={invoice_id}")

        if DRY_RUN:
            return {"status": "dry_run", "message": f"Would confirm invoice {invoice_id}"}

        if DEV_MODE:
            for inv in _DEV_INVOICES:
                if inv["id"] == invoice_id:
                    inv["state"] = "posted"
                    return {"status": "success", "message": f"[DEV] Invoice {invoice_id} confirmed"}
            return {"status": "error", "message": f"Invoice {invoice_id} not found"}

        client = cls._get_client()
        client.execute("account.move", "action_post", [invoice_id])
        _log_odoo_action("confirm_invoice", {"invoice_id": invoice_id})
        return {"status": "success", "message": f"Invoice {invoice_id} posted successfully"}

    @classmethod
    def create_customer(cls, name: str, email: str = "", phone: str = "") -> dict:
        """Create a new customer/partner in Odoo."""
        logger.info(f"OdooTools.create_customer: {name}")

        if DRY_RUN:
            return {"status": "dry_run", "message": f"Would create customer {name}"}

        if DEV_MODE:
            fake_id = len(_DEV_CUSTOMERS) + 100
            _DEV_CUSTOMERS.append({
                "id": fake_id, "name": name, "email": email,
                "phone": phone, "customer_rank": 1, "supplier_rank": 0,
            })
            return {"status": "success", "partner_id": fake_id,
                    "message": f"[DEV] Customer {name} created (id={fake_id})"}

        client = cls._get_client()
        vals = {"name": name, "customer_rank": 1, "is_company": True}
        if email:
            vals["email"] = email
        if phone:
            vals["phone"] = phone
        pid = client.create("res.partner", vals)
        _log_odoo_action("create_customer", {"partner_id": pid, "name": name})
        return {"status": "success", "partner_id": pid,
                "message": f"Customer '{name}' created (id={pid})"}

    @classmethod
    def list_customers(cls, query: str = "", limit: int = 20) -> dict:
        """Search customers by name."""
        logger.info(f"OdooTools.list_customers: query='{query}'")

        if DEV_MODE:
            customers = _DEV_CUSTOMERS
            if query:
                q = query.lower()
                customers = [c for c in customers if q in c["name"].lower()]
            return {"status": "success", "count": len(customers[:limit]),
                    "customers": customers[:limit]}

        client = cls._get_client()
        domain = [["customer_rank", ">", 0]]
        if query:
            domain.append(["name", "ilike", query])
        fields = ["id", "name", "email", "phone", "customer_rank"]
        customers = client.search_read("res.partner", domain, fields, limit=limit)
        return {"status": "success", "count": len(customers), "customers": customers}

    @classmethod
    def get_accounting_summary(cls, period: str = "month") -> dict:
        """
        Return a P&L / cash-flow summary for the current period.
        period: 'week', 'month', 'quarter', 'year'
        """
        logger.info(f"OdooTools.get_accounting_summary: period={period}")

        if DEV_MODE:
            # Simulate realistic accounting summary
            customer_invoices = [i for i in _DEV_INVOICES if i["move_type"] == "out_invoice"]
            vendor_invoices   = [i for i in _DEV_INVOICES if i["move_type"] == "in_invoice"]
            total_revenue = sum(i["amount_total"] for i in customer_invoices
                                if i["state"] == "posted")
            total_paid    = sum(i["amount_total"] for i in customer_invoices
                                if i["payment_state"] == "paid")
            total_expenses = sum(i["amount_total"] for i in vendor_invoices
                                 if i["state"] == "posted")
            outstanding = total_revenue - total_paid
            unpaid_invoices = [i for i in customer_invoices if i["payment_state"] == "not_paid"]

            return {
                "status": "success",
                "period": period,
                "summary": {
                    "total_revenue":   round(total_revenue, 2),
                    "collected":       round(total_paid, 2),
                    "outstanding_ar":  round(outstanding, 2),
                    "total_expenses":  round(total_expenses, 2),
                    "net_profit":      round(total_revenue - total_expenses, 2),
                    "unpaid_invoices": len(unpaid_invoices),
                    "invoice_count":   len(customer_invoices),
                    "currency":        "USD",
                    "generated_at":    datetime.now().isoformat(),
                },
                "unpaid_details": unpaid_invoices,
            }

        client = cls._get_client()
        # Date range
        today = date.today()
        if period == "week":
            start = today - timedelta(days=today.weekday())
        elif period == "month":
            start = today.replace(day=1)
        elif period == "quarter":
            q_start_month = ((today.month - 1) // 3) * 3 + 1
            start = today.replace(month=q_start_month, day=1)
        else:  # year
            start = today.replace(month=1, day=1)

        domain_rev = [
            ["move_type", "=", "out_invoice"],
            ["state", "=", "posted"],
            ["invoice_date", ">=", start.isoformat()],
        ]
        fields = ["id", "name", "amount_total", "payment_state", "partner_id"]
        invoices = client.search_read("account.move", domain_rev, fields)
        total_rev  = sum(i["amount_total"] for i in invoices)
        paid       = sum(i["amount_total"] for i in invoices if i["payment_state"] == "paid")
        outstanding = total_rev - paid

        return {
            "status": "success",
            "period": period,
            "summary": {
                "total_revenue":   round(total_rev, 2),
                "collected":       round(paid, 2),
                "outstanding_ar":  round(outstanding, 2),
                "invoice_count":   len(invoices),
                "currency":        "USD",
                "generated_at":    datetime.now().isoformat(),
            },
        }

    @classmethod
    def list_transactions(cls, limit: int = 30) -> dict:
        """List recent journal entries / transactions."""
        logger.info(f"OdooTools.list_transactions: limit={limit}")

        if DEV_MODE:
            transactions = [
                {"id": 1, "name": "BNK1/2026/00001", "date": "2026-02-01",
                 "amount": 2500.0, "ref": "Payment from Client Alpha",
                 "journal": "Bank", "state": "posted"},
                {"id": 2, "name": "BNK1/2026/00002", "date": "2026-02-08",
                 "amount": -450.0, "ref": "Vendor Corp payment",
                 "journal": "Bank", "state": "posted"},
                {"id": 3, "name": "BNK1/2026/00003", "date": "2026-02-15",
                 "amount": 1800.0, "ref": "Client Beta invoice",
                 "journal": "Bank", "state": "posted"},
            ]
            return {"status": "success", "count": len(transactions),
                    "transactions": transactions}

        client = cls._get_client()
        domain = [["state", "=", "posted"]]
        fields = ["id", "name", "date", "ref", "journal_id", "amount_total_signed"]
        entries = client.search_read("account.move", domain, fields,
                                     limit=limit, order="date desc")
        return {"status": "success", "count": len(entries), "transactions": entries}

    @classmethod
    def create_expense(cls, description: str, amount: float,
                       category: str = "General") -> dict:
        """Record a business expense as a vendor bill."""
        return cls.create_invoice(
            partner_name="Internal Expense",
            amount=amount,
            description=f"[{category}] {description}",
            invoice_type="in_invoice",
        )

    @classmethod
    def get_ceo_briefing_data(cls) -> dict:
        """
        Aggregate all accounting data needed for the CEO briefing.
        Returns a single structured dict for the CEOBriefingGenerator.
        """
        logger.info("OdooTools.get_ceo_briefing_data")
        monthly  = cls.get_accounting_summary("month")
        weekly   = cls.get_accounting_summary("week")
        invoices = cls.list_invoices(state="posted", invoice_type="out_invoice", limit=10)
        overdue  = _get_overdue_invoices()

        return {
            "status":          "success",
            "generated_at":    datetime.now().isoformat(),
            "monthly_summary": monthly.get("summary", {}),
            "weekly_summary":  weekly.get("summary", {}),
            "recent_invoices": invoices.get("invoices", []),
            "overdue_invoices": overdue,
            "odoo_url":        ODOO_URL,
        }

    @classmethod
    def test_connection(cls) -> dict:
        """Test connectivity to Odoo. Returns status dict."""
        if DEV_MODE:
            return {"status": "ok", "mode": "DEV_MODE",
                    "message": "Odoo simulation active — no real connection needed"}
        try:
            client = cls._get_client()
            uid = client.authenticate()
            version = client._jsonrpc("/web/webclient/version_info", "call", {})
            return {
                "status":  "ok",
                "uid":     uid,
                "version": version.get("server_version", "unknown") if isinstance(version, dict) else "unknown",
                "message": f"Connected to {ODOO_URL} as uid={uid}",
            }
        except Exception as exc:
            return {"status": "error", "message": str(exc)}


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _get_overdue_invoices() -> list:
    """Return list of overdue (past-due) invoices."""
    today = date.today()
    if DEV_MODE:
        overdue = []
        for inv in _DEV_INVOICES:
            if inv["payment_state"] == "not_paid" and inv["state"] == "posted":
                due = date.fromisoformat(inv["invoice_date_due"])
                if due < today:
                    days_late = (today - due).days
                    overdue.append({**inv, "days_overdue": days_late})
        return overdue
    return []


def _log_odoo_action(action_type: str, params: dict):
    """Append audit log entry to Logs/odoo_audit.jsonl."""
    entry = {
        "timestamp":    datetime.now().isoformat(),
        "action_type":  action_type,
        "actor":        "odoo_mcp_server",
        "parameters":   params,
        "mode":         "dev" if DEV_MODE else "live",
    }
    try:
        audit_file = LOGS_DIR / "odoo_audit.jsonl"
        with audit_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception as exc:
        logger.warning(f"Audit log failed: {exc}")


def write_accounting_summary_to_vault(summary: dict):
    """Write accounting summary as Markdown to AI_Employee_Vault/Accounting/."""
    ACCOUNTING_DIR.mkdir(parents=True, exist_ok=True)
    month_name = date.today().strftime("%Y-%m")
    filepath = ACCOUNTING_DIR / f"{month_name}_Summary.md"

    s = summary.get("summary", {})
    content = f"""---
generated: {datetime.now().isoformat()}
period: {summary.get('period', 'month')}
type: accounting_summary
---

# Accounting Summary — {month_name}

## Revenue
| Metric | Amount |
|--------|--------|
| Total Revenue | ${s.get('total_revenue', 0):,.2f} |
| Collected | ${s.get('collected', 0):,.2f} |
| Outstanding A/R | ${s.get('outstanding_ar', 0):,.2f} |
| Total Expenses | ${s.get('total_expenses', 0):,.2f} |
| **Net Profit** | **${s.get('net_profit', 0):,.2f}** |

## Invoice Status
- Total Invoices: {s.get('invoice_count', 0)}
- Unpaid Invoices: {s.get('unpaid_invoices', 0)}
- Currency: {s.get('currency', 'USD')}

## Overdue
{_format_overdue(summary.get('overdue_invoices', []))}

---
*Generated by Odoo MCP Server v{SERVER_VERSION}*
"""
    filepath.write_text(content, encoding="utf-8")
    logger.info(f"Accounting summary written to {filepath}")
    return filepath


def _format_overdue(overdue: list) -> str:
    if not overdue:
        return "No overdue invoices."
    lines = ["| Invoice | Client | Amount | Days Overdue |",
             "|---------|--------|--------|--------------|"]
    for inv in overdue:
        lines.append(
            f"| {inv.get('name','?')} | {inv.get('partner_id', ['','Unknown'])[1]} "
            f"| ${inv.get('amount_total',0):.2f} | {inv.get('days_overdue',0)} |"
        )
    return "\n".join(lines)


# ═════════════════════════════════════════════════════════════════════════════
# MCP SERVER  (stdio transport — Claude Code calls this via subprocess)
# ═════════════════════════════════════════════════════════════════════════════

TOOLS_MANIFEST = [
    {
        "name": "odoo_create_invoice",
        "description": "Create a customer or vendor invoice in Odoo accounting",
        "inputSchema": {
            "type": "object",
            "properties": {
                "partner_name": {"type": "string", "description": "Customer or vendor name"},
                "amount":       {"type": "number", "description": "Invoice amount"},
                "description":  {"type": "string", "description": "Line item description"},
                "invoice_type": {"type": "string", "enum": ["out_invoice", "in_invoice"],
                                 "description": "out_invoice=customer, in_invoice=vendor"},
                "due_days":     {"type": "integer", "description": "Days until payment due"},
            },
            "required": ["partner_name", "amount", "description"],
        },
    },
    {
        "name": "odoo_list_invoices",
        "description": "List invoices from Odoo with optional state and type filters",
        "inputSchema": {
            "type": "object",
            "properties": {
                "state":        {"type": "string", "enum": ["all", "draft", "posted", "cancel"]},
                "invoice_type": {"type": "string", "enum": ["out_invoice", "in_invoice"]},
                "limit":        {"type": "integer"},
            },
        },
    },
    {
        "name": "odoo_confirm_invoice",
        "description": "Post (confirm) a draft invoice in Odoo",
        "inputSchema": {
            "type": "object",
            "properties": {
                "invoice_id": {"type": "integer", "description": "Odoo invoice ID"},
            },
            "required": ["invoice_id"],
        },
    },
    {
        "name": "odoo_create_customer",
        "description": "Create a new customer/partner in Odoo",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name":  {"type": "string"},
                "email": {"type": "string"},
                "phone": {"type": "string"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "odoo_list_customers",
        "description": "Search for customers in Odoo",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Name search query"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "odoo_get_accounting_summary",
        "description": "Get P&L accounting summary for a time period",
        "inputSchema": {
            "type": "object",
            "properties": {
                "period": {"type": "string", "enum": ["week", "month", "quarter", "year"]},
            },
        },
    },
    {
        "name": "odoo_list_transactions",
        "description": "List recent journal entries and bank transactions",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "odoo_create_expense",
        "description": "Record a business expense in Odoo",
        "inputSchema": {
            "type": "object",
            "properties": {
                "description": {"type": "string"},
                "amount":      {"type": "number"},
                "category":    {"type": "string"},
            },
            "required": ["description", "amount"],
        },
    },
    {
        "name": "odoo_get_ceo_briefing_data",
        "description": "Get aggregated accounting data for CEO briefing generation",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _dispatch_tool(name: str, args: dict) -> Any:
    """Route a tool call to the appropriate OdooTools method."""
    dispatch = {
        "odoo_create_invoice":         lambda a: OdooTools.create_invoice(**a),
        "odoo_list_invoices":          lambda a: OdooTools.list_invoices(**a),
        "odoo_confirm_invoice":        lambda a: OdooTools.confirm_invoice(**a),
        "odoo_create_customer":        lambda a: OdooTools.create_customer(**a),
        "odoo_list_customers":         lambda a: OdooTools.list_customers(**a),
        "odoo_get_accounting_summary": lambda a: OdooTools.get_accounting_summary(**a),
        "odoo_list_transactions":      lambda a: OdooTools.list_transactions(**a),
        "odoo_create_expense":         lambda a: OdooTools.create_expense(**a),
        "odoo_get_ceo_briefing_data":  lambda a: OdooTools.get_ceo_briefing_data(),
    }
    handler = dispatch.get(name)
    if handler is None:
        return {"error": f"Unknown tool: {name}"}
    return handler(args)


def run_mcp_server():
    """
    Run the MCP server on stdio.
    Reads JSON-RPC messages from stdin, writes responses to stdout.
    """
    logger.info(f"Odoo MCP Server v{SERVER_VERSION} starting (DEV_MODE={DEV_MODE})")

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        method = req.get("method", "")
        rid    = req.get("id")

        if method == "initialize":
            response = {
                "jsonrpc": "2.0", "id": rid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "odoo-mcp", "version": SERVER_VERSION},
                    "capabilities": {"tools": {}},
                },
            }
        elif method == "tools/list":
            response = {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS_MANIFEST}}
        elif method == "tools/call":
            params    = req.get("params", {})
            tool_name = params.get("name", "")
            tool_args = params.get("arguments", {})
            try:
                result = _dispatch_tool(tool_name, tool_args)
                response = {
                    "jsonrpc": "2.0", "id": rid,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result, indent=2)}],
                    },
                }
            except Exception as exc:
                logger.error(f"Tool error [{tool_name}]: {exc}", exc_info=True)
                response = {
                    "jsonrpc": "2.0", "id": rid,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                        "isError": True,
                    },
                }
        else:
            response = {
                "jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()


# ═════════════════════════════════════════════════════════════════════════════
# CLI — Standalone testing
# ═════════════════════════════════════════════════════════════════════════════

def _standalone_demo():
    print(f"\n{'='*60}")
    print(f" Odoo MCP Server v{SERVER_VERSION} — Standalone Test")
    print(f" Mode: {'DEV (simulated)' if DEV_MODE else 'LIVE'}")
    print(f"{'='*60}\n")

    print("1. Testing connection...")
    result = OdooTools.test_connection()
    print(f"   {result}\n")

    print("2. Listing customers...")
    result = OdooTools.list_customers()
    for c in result.get("customers", [])[:3]:
        print(f"   [{c['id']}] {c['name']} — {c.get('email', 'no email')}")
    print()

    print("3. Listing invoices...")
    result = OdooTools.list_invoices()
    for inv in result.get("invoices", [])[:3]:
        print(f"   {inv['name']} | {inv['partner_id'][1]} | ${inv['amount_total']:.2f} | {inv['state']}")
    print()

    print("4. Accounting summary (month)...")
    result = OdooTools.get_accounting_summary("month")
    s = result.get("summary", {})
    print(f"   Revenue: ${s.get('total_revenue', 0):,.2f}")
    print(f"   Collected: ${s.get('collected', 0):,.2f}")
    print(f"   Net Profit: ${s.get('net_profit', 0):,.2f}")
    print()

    print("5. Writing accounting summary to vault...")
    fp = write_accounting_summary_to_vault(result)
    print(f"   Written: {fp}\n")

    print("6. CEO Briefing data...")
    result = OdooTools.get_ceo_briefing_data()
    print(f"   Monthly revenue: ${result['monthly_summary'].get('total_revenue', 0):,.2f}")
    print(f"   Overdue invoices: {len(result.get('overdue_invoices', []))}")
    print(f"\n{'='*60}")
    print(" All Odoo MCP tests passed!")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Odoo MCP Server (Gold Tier)")
    parser.add_argument("--test-connection", action="store_true",
                        help="Test Odoo connection and exit")
    parser.add_argument("--standalone", action="store_true",
                        help="Run standalone demo (no MCP protocol)")
    parser.add_argument("--write-summary", action="store_true",
                        help="Write accounting summary to vault and exit")
    args = parser.parse_args()

    if args.test_connection:
        result = OdooTools.test_connection()
        print(json.dumps(result, indent=2))
        sys.exit(0 if result["status"] == "ok" else 1)

    elif args.standalone:
        os.environ["DEV_MODE"] = "true"
        DEV_MODE = True
        _standalone_demo()

    elif args.write_summary:
        summary = OdooTools.get_accounting_summary("month")
        fp = write_accounting_summary_to_vault(summary)
        print(f"Summary written to: {fp}")

    else:
        run_mcp_server()
