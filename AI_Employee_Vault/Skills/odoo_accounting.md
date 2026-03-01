# Skill: OdooAccountingSkill (Gold Tier)

## Purpose
Integrates with Odoo Community accounting system via JSON-RPC API (Odoo 19+).
Enables the AI Employee to read and write accounting data autonomously.

## Class
`OdooAccountingSkill` in `claude_agent.py`

## MCP Server
`odoo_mcp_server.py` — exposes tools via Model Context Protocol

## Tools Available (via MCP)

| Tool | Description |
|------|-------------|
| `odoo_create_invoice` | Create customer/vendor invoice |
| `odoo_list_invoices` | List invoices with filters |
| `odoo_confirm_invoice` | Post a draft invoice |
| `odoo_create_customer` | Add new customer/partner |
| `odoo_list_customers` | Search customers |
| `odoo_get_accounting_summary` | P&L summary for period |
| `odoo_list_transactions` | Recent journal entries |
| `odoo_create_expense` | Record business expense |
| `odoo_get_ceo_briefing_data` | Aggregate data for CEO briefing |

## Usage in Agent

```python
# Get monthly accounting summary
result = OdooAccountingSkill.get_accounting_summary()

# Get all data for CEO briefing
data = OdooAccountingSkill.get_ceo_briefing_data()

# Write monthly report to vault
path = OdooAccountingSkill.write_monthly_report()
```

## Output
- Writes to `AI_Employee_Vault/Accounting/YYYY-MM_Summary.md`
- Logs to `AI_Employee_Vault/Logs/odoo_audit.jsonl`

## Environment Variables Required
```
ODOO_URL=http://localhost:8069
ODOO_DB=odoo
ODOO_USERNAME=admin
ODOO_PASSWORD=admin
```

## DEV_MODE
Set `DEV_MODE=true` to simulate Odoo responses without a real installation.
Returns realistic dummy data for demos and testing.

## MCP Configuration (Claude Code)
```json
{
  "servers": [{
    "name": "odoo",
    "command": "python",
    "args": ["D:/path/to/Hackathon-0-Gold/odoo_mcp_server.py"],
    "env": {
      "ODOO_URL": "http://localhost:8069",
      "ODOO_DB": "odoo",
      "ODOO_USERNAME": "admin",
      "ODOO_PASSWORD": "admin"
    }
  }]
}
```

## Tier
Gold
