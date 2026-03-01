# Skill: CrossDomainIntegrator (Gold Tier)

## Purpose
Unifies Personal and Business domain signals into a single status view.
Generates the weekly accounting audit that combines Odoo data + social media
analytics + email pipeline into one comprehensive executive report.

## Class
`CrossDomainIntegrator` in `claude_agent.py`

## Domain Breakdown

### Personal Domain
- Email triage (Gmail → Needs_Action/)
- Approval queue (Pending_Approval/)
- Done tasks tracking

### Business Domain
- Social media engagement (Facebook/Instagram/Twitter)
- Accounting (Odoo revenue, A/R, expenses)
- LinkedIn lead pipeline
- Social notifications (business inquiries)

## Usage in Agent

```python
# Get unified domain status
status = CrossDomainIntegrator.get_domain_status()

# Generate weekly accounting audit (combines Odoo + social + personal)
path = CrossDomainIntegrator.generate_weekly_accounting_audit()
```

## Output
`AI_Employee_Vault/Briefings/YYYY-MM-DD_Weekly_Accounting_Audit.md`

## Report Structure
1. Executive Summary (LLM-generated)
2. Accounting Dashboard (Odoo)
   - Revenue, collected, outstanding A/R
   - Net profit
   - Overdue invoices table
3. Social Media Performance
   - Facebook reach + likes
   - Instagram followers
   - Twitter followers
   - Combined reach
4. Cross-Domain Status
   - Emails pending
   - Approvals pending
   - Social posts pending

## Schedule
Runs every Sunday at 07:30 via Orchestrator.
Can be triggered manually:
```batch
python orchestrator.py --accounting-audit
python claude_agent.py --accounting-audit
```

## Tier
Gold
