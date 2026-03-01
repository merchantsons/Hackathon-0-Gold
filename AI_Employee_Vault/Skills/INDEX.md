---
title: "Skills Index — AI Employee Gold Tier"
version: "3.0.0"
tier: "gold"
last_updated: "2026-02-22"
---

# 🧩 Agent Skills Index

> All AI Employee capabilities are implemented as **reusable, modular skills**.
> Each skill has a defined interface, failure-handling strategy, and
> upgrade path. Gold tier adds Odoo accounting, social media (FB/IG/Twitter),
> Ralph Wiggum autonomous loop, cross-domain integration, and 90-day audit retention.

---

## Architecture Layer Map

```
┌─────────────────────────────────────────────────────────────┐
│                    PERCEPTION LAYER                          │
│  • Vault Reader         (read vault files/dirs)             │
│  • Gmail Monitor        (email → Needs_Action/)             │
│  • LinkedIn Watcher     (notifications → Needs_Action/)     │
│  • Social Media Watcher (FB/IG/Twitter → Needs_Action/) [G] │
└──────────────────────────┬──────────────────────────────────┘
                           │ task descriptors
┌──────────────────────────▼──────────────────────────────────┐
│            REASONING LAYER  (Gold: LLM + cross-domain)      │
│  • LLM Reasoner            (Claude API + context injection) │
│  • Task Classifier         (LLM + social_notification) [G]  │
│  • Plan Generator          (LLM-powered contextual plans)   │
│  • Cross-Domain Integrator (Personal + Business fusion) [G] │
└──────────────────────────┬──────────────────────────────────┘
                           │ classified tasks + plans
┌──────────────────────────▼──────────────────────────────────┐
│                    ACTION LAYER                              │
│  • Email Drafter           (AI reply drafts)                │
│  • Email Sender MCP        (SMTP via MCP server)            │
│  • LinkedIn Poster         (scheduled post generation)      │
│  • Odoo Accounting Skill   (invoices, P&L via JSON-RPC) [G] │
│  • Social Media Poster     (FB + IG + Twitter via MCP)  [G] │
│  • Action Processor        (pipeline orchestration)         │
│  • File Mover              (safe file operations)           │
│  • Vault Writer            (write vault files)              │
│  • Dashboard Updater       (Gold metrics + AI summaries)[G] │
└──────────────────────────┬──────────────────────────────────┘
                           │ schedule + approvals
┌──────────────────────────▼──────────────────────────────────┐
│                ORCHESTRATION LAYER                           │
│  • Scheduler              (daily/weekly/on-demand tasks)    │
│  • CEO Briefing           (Gold: + Odoo + Social data)  [G] │
│  • Weekly Accounting Audit (Odoo + social + cross-domain)[G]│
│  • Ralph Wiggum Loop      (autonomous multi-step tasks) [G] │
│  • Audit Log Retention    (90-day policy enforcement)   [G] │
│  • Orchestrator           (approval dispatch + health)      │
└─────────────────────────────────────────────────────────────┘
[G] = Gold Tier addition
```

---

## Skills Registry

### Bronze Tier Skills (carried forward)

| ID | Name | Layer | File | Status |
|----|------|-------|------|--------|
| `vault_reader` | Vault Reader | Perception | `vault_reader.md` | ✅ Active |
| `vault_writer` | Vault Writer | Action | `vault_writer.md` | ✅ Active |
| `task_classifier` | Task Classifier | Reasoning | `task_classifier.md` | ✅ Enhanced (Silver) |
| `plan_generator` | Plan Generator | Reasoning | `plan_generator.md` | ✅ Enhanced (Silver) |
| `file_mover` | File Mover | Action | `file_mover.md` | ✅ Active |
| `action_processor` | Action Processor | Orchestration | `action_processor.md` | ✅ Enhanced (Silver) |
| `dashboard_updater` | Dashboard Updater | Action | `dashboard_updater.md` | ✅ Enhanced (Silver) |

### Silver Tier Skills (carried forward)

| ID | Name | Layer | File | Status |
|----|------|-------|------|--------|
| `llm_reasoner` | LLM Reasoner | Reasoning | `llm_reasoner.md` | ✅ Active |
| `email_sender` | Email Sender | Action | `email_sender.md` | ✅ Active |
| `gmail_monitor` | Gmail Monitor | Perception | `gmail_monitor.md` | ✅ Active |
| `linkedin_poster` | LinkedIn Poster | Action | `linkedin_poster.md` | ✅ Active |
| `scheduler` | Scheduler | Orchestration | `scheduler.md` | ✅ Active |

### Gold Tier Skills (new)

| ID | Name | Layer | File | Status |
|----|------|-------|------|--------|
| `odoo_accounting` | OdooAccountingSkill | Action | `odoo_accounting.md` | ✅ Active |
| `social_media_poster` | SocialMediaPosterSkill | Action | `social_media_poster.md` | ✅ Active |
| `ralph_wiggum` | RalphWiggumSkill | Orchestration | `ralph_wiggum.md` | ✅ Active |
| `cross_domain_integrator` | CrossDomainIntegrator | Orchestration | `cross_domain_integrator.md` | ✅ Active |
| `audit_log_retention` | AuditLogRetentionManager | Orchestration | `audit_log_retention.md` | ✅ Active |

**Total: 17 skills** (7 Bronze + 5 Silver + 5 Gold)

---

## Skill Development Contract

All skills must follow this contract:

### Required Fields (YAML frontmatter)
```yaml
skill_id:      unique snake_case identifier
skill_name:    Human-readable name
version:       semver (1.0.0)
tier:          bronze | silver | gold | platinum
category:      perception | reasoning | action | orchestration
layer:         perception | reasoning | action
implementation: module::ClassName
status:        active | beta | deprecated
```

### Required Sections (Markdown body)
1. **Purpose** — What does this skill do and why?
2. **Inputs** — Parameter table with types
3. **Outputs** — Return types and formats
4. **Failure Handling** — Scenario/behaviour table
5. **Implementation Notes** — Code with `[LLM_HOOK]` markers
6. **Reusability Notes** — How to use from other skills
7. **Future Tier Compatibility** — Upgrade path table
8. **Example Usage** — Runnable code snippet

### Bronze Tier Constraints
- No external network calls
- No LLM API calls (rule-based only)
- DRY_RUN mode must be respected
- All errors caught and logged (never raise to caller)
- Copy-verify-delete for any file moves

---

## How to Add a New Skill

1. Create `Skills/{skill_id}.md` using the contract above
2. Implement the class in `claude_agent.py`
3. Add an entry to this INDEX.md
4. Update `action_processor.md` if it's a pipeline step
5. Test with `DRY_RUN=true` first

---

*Skills Index v2.0.0 | Silver Tier | 12 Active Skills (7 Bronze + 5 Silver)*
