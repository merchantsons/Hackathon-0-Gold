# Skill: AuditLogRetentionManager (Gold Tier)

## Purpose
Enforces the 90-day audit log retention policy required by the hackathon spec
(Section 6.3). Automatically purges entries older than the retention period
from all .jsonl audit files and rotates verbose .log files.

## Class
`AuditLogRetentionManager` in `claude_agent.py`

## Files Managed

| File | Purpose |
|------|---------|
| `task_catalog.jsonl` | Task processing history |
| `email_audit.jsonl` | Email send audit |
| `linkedin_posts.jsonl` | LinkedIn post audit |
| `dispatch_audit.jsonl` | Orchestrator dispatch log |
| `odoo_audit.jsonl` | Odoo accounting operations |
| `social_media_audit.jsonl` | Social platform posts |
| `*.log` | Verbose logs (rotated to 10,000 lines) |

## Retention Policy
- JSONL audit files: entries older than `AUDIT_RETENTION_DAYS` (default: 90) are removed
- .log files: trimmed to last 10,000 lines when they exceed this threshold

## Usage

```python
# Enforce retention (live)
results = AuditLogRetentionManager.enforce_retention()

# Dry run (log what would be purged, no changes)
results = AuditLogRetentionManager.enforce_retention(dry_run=True)

# Via CLI
python claude_agent.py --enforce-retention
```

## Schedule
Runs every Sunday at 23:00 via Orchestrator.

## Environment Variables
```
AUDIT_RETENTION_DAYS=90    # Minimum 90 per hackathon spec
```

## Return Value
```python
{
    "files_checked":  int,
    "entries_purged": int,
    "entries_kept":   int,
}
```

## Tier
Gold
