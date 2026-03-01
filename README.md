# 🤖 Personal AI Employee — Gold Tier: Autonomous Employee

> **Hackathon:** Personal AI Employee — Building Autonomous FTEs in 2026 </br>
> **Tier:** Gold (Autonomous Employee) </br>
> **Architecture:** Perception → Reasoning → Action → Orchestration </br>
> **Status:** Production-ready </br>
# BY (MERCHANTSONS) GIAIC ROLL # 00037391</br>

---

## Table of Contents

1. [What This Is](#what-this-is)
2. [Gold Tier Features](#gold-tier-features)
3. [Architecture Overview](#architecture-overview)
4. [Project Structure](#project-structure)
5. [MCP Servers (Gold)](#mcp-servers-gold)
6. [Quick Start (DEV_MODE)](#quick-start-devmode)
7. [Full Setup Guide](#full-setup-guide)
8. [Running the System](#running-the-system)
9. [Ralph Wiggum Autonomous Loop](#ralph-wiggum-autonomous-loop)
10. [Odoo Accounting Integration](#odoo-accounting-integration)
11. [Social Media Integration](#social-media-integration)
12. [Weekly Business & Accounting Audit](#weekly-business--accounting-audit)
13. [Cross-Domain Integration](#cross-domain-integration)
14. [Human-in-the-Loop Workflow](#human-in-the-loop-workflow)
15. [Error Recovery & Graceful Degradation](#error-recovery--graceful-degradation)
16. [Comprehensive Audit Logging](#comprehensive-audit-logging)
17. [Agent Skills Reference (17 Skills)](#agent-skills-reference)
18. [MCP Configuration](#mcp-configuration)
19. [Security Architecture](#security-architecture)
20. [Troubleshooting](#troubleshooting)
21. [Architecture Lessons Learned](#architecture-lessons-learned)

---

## What This Is

A **local-first, privacy-preserving Personal AI Employee** at the **Gold Tier** that:

- **Monitors Gmail** for important emails → structured tasks → AI drafts → HITL approval
- **Monitors LinkedIn** for leads/opportunities → routes to action queue
- **Monitors Facebook, Instagram, Twitter/X** for business interactions → routes high-priority leads
- **Integrates Odoo Community** accounting via JSON-RPC — creates invoices, reads P&L, tracks A/R
- **Posts to all social platforms** (Facebook + Instagram + Twitter) simultaneously with HITL
- **Generates weekly accounting audits** combining Odoo data + social analytics + email pipeline
- **Runs tasks autonomously** via the Ralph Wiggum loop (stop hook pattern) until complete
- **Enforces 90-day audit log retention** automatically every Sunday
- **Recovers from errors** with exponential backoff retry on all external operations
- **Runs on Windows** with Task Scheduler for always-on operation

**Reasoning engine:** Claude Code (Claude API). All data stays local. Human approval required for every external action.

---

## Gold Tier Features

### ✅ All Silver Requirements (carried forward)
- Obsidian vault with Dashboard.md and Company_Handbook.md
- Gmail Watcher + LinkedIn Watcher + File System Watcher
- Claude reasoning loop creating Plan.md files
- Email MCP Server (SMTP)
- Human-in-the-Loop approval workflow
- CEO Briefing generation
- Windows Task Scheduler

### ✅ Gold Additions (New in This Tier)

| Feature | Implementation | Status |
|---------|---------------|--------|
| **Odoo Accounting MCP** | `odoo_mcp_server.py` | ✅ Complete |
| **Facebook Integration** | `social_media_mcp_server.py` | ✅ Complete |
| **Instagram Integration** | `social_media_mcp_server.py` | ✅ Complete |
| **Twitter/X Integration** | `social_media_mcp_server.py` | ✅ Complete |
| **Social Media Watcher** | `watchers/social_media_watcher.py` | ✅ Complete |
| **Ralph Wiggum Loop** | `ralph_wiggum_hook.py` | ✅ Complete |
| **Weekly Accounting Audit** | `CrossDomainIntegrator` | ✅ Complete |
| **Gold CEO Briefing** | `GoldCEOBriefingGenerator` | ✅ Complete |
| **Cross-Domain Integration** | `CrossDomainIntegrator` | ✅ Complete |
| **Error Recovery (retry)** | `with_retry` decorator | ✅ Complete |
| **Graceful Degradation** | DEV_MODE + fallbacks | ✅ Complete |
| **90-day Audit Retention** | `AuditLogRetentionManager` | ✅ Complete |
| **Multiple MCP Servers** | Email + Odoo + Social | ✅ Complete (3 servers) |
| **17 Agent Skills** | All in `AI_Employee_Vault/Skills/` | ✅ Complete |

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────┐
│                         EXTERNAL SOURCES                             │
├──────────────┬──────────────┬──────────────┬──────────────────────── ┤
│    Gmail     │  LinkedIn     │  Facebook    │  Instagram  │ Twitter/X │
└──────┬───────┴──────┬────────┴──────┬───────┴──────┬──────┴─────┬────┘
       │              │               │              │            │
       ▼              ▼               ▼              ▼            ▼
┌──────────────────────────────────────────────────────────────────────┐
│                        PERCEPTION LAYER                              │
│  gmail_watcher.py    linkedin_watcher.py    social_media_watcher.py  │
│  (OAuth2 / DEV)      (API / Playwright)     (Graph API / Twitter v2) │
│                       file_system_watcher.py                         │
└──────────────────────────────┬───────────────────────────────────────┘
                               │ .md action files
                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│                      OBSIDIAN VAULT (Local)                          │
│  /Needs_Action/  /Plans/  /Done/  /Logs/  /Briefings/               │
│  /Accounting/    /Social_Media/                                      │
│  Dashboard.md    Company_Handbook.md   Business_Goals.md             │
│  /Pending_Approval/  /Approved/  /Rejected/                          │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│              REASONING LAYER (Claude Code — Gold Tier)               │
│  claude_agent.py                                                     │
│  LLMReasoner → GoldTaskClassifier → PlanGenerator                   │
│  EmailDrafter → LinkedInContentGenerator → GoldCEOBriefingGenerator │
│  OdooAccountingSkill → SocialMediaPosterSkill                        │
│  RalphWiggumSkill → CrossDomainIntegrator                            │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
              ┌────────────────┴────────────────┐
              ▼                                 ▼
┌──────────────────────┐         ┌──────────────────────────────────┐
│  HUMAN-IN-THE-LOOP   │         │         ACTION LAYER             │
│  Review in Obsidian  │──────▶  │  ┌──────────┐ ┌─────────────┐   │
│  Move to /Approved/  │         │  │ Email MCP │ │ Odoo MCP    │   │
└──────────────────────┘         │  │ (Silver)  │ │ (Gold-NEW)  │   │
                                 │  └──────────┘ └─────────────┘   │
                                 │  ┌──────────────────────────┐    │
                                 │  │ Social Media MCP (Gold)  │    │
                                 │  │ Facebook + Instagram + X │    │
                                 │  └──────────────────────────┘    │
                                 └──────────────────────────────────┘
                               ▲
                               │ schedule + approval dispatch
┌──────────────────────────────┴───────────────────────────────────────┐
│                      ORCHESTRATION LAYER                             │
│  orchestrator.py (Gold Tier)                                         │
│  • Watches /Approved/ → dispatches (email/linkedin/social/odoo)      │
│  • Daily 8:00 AM: Dashboard update                                   │
│  • Monday 7:00 AM: Gold CEO Briefing (+ Odoo + Social data)          │
│  • Daily 9:00 AM: LinkedIn post generation                           │
│  • Daily 10:00 AM: Social media post (all platforms)                 │
│  • Sunday 7:30 AM: Weekly accounting audit (Odoo)                    │
│  • Sunday 11:00 PM: Audit log retention enforcement                  │
│  ralph_wiggum_hook.py (Autonomous Loop)                              │
│  • Stop hook: blocks Claude exit until task in /Done                 │
│  • Max 10 iterations per task                                        │
│  • Escalation to /Needs_Action if max reached                        │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
Hackathon-0-Gold/
│
├── watchers/
│   ├── file_system_watcher.py    ← Perception: filesystem Inbox/ monitor
│   ├── gmail_watcher.py          ← Perception: Gmail email monitor
│   ├── linkedin_watcher.py       ← Perception + Action: LinkedIn monitor
│   └── social_media_watcher.py  ← Perception: FB/IG/Twitter [NEW Gold]
│
├── claude_agent.py               ← Reasoning: Gold-tier LLM agent (17 skills)
├── email_mcp_server.py           ← Action MCP: SMTP email
├── odoo_mcp_server.py            ← Action MCP: Odoo accounting [NEW Gold]
├── social_media_mcp_server.py    ← Action MCP: FB/IG/Twitter [NEW Gold]
├── ralph_wiggum_hook.py          ← Orchestration: autonomous loop [NEW Gold]
├── orchestrator.py               ← Orchestration: Gold-tier scheduler
│
├── requirements.txt              ← Python dependencies (Gold)
├── .env                          ← Environment variables (Gold)
├── mcp_config.json               ← Claude Code MCP config template [NEW Gold]
│
├── setup.bat                     ← One-time setup
├── setup_task_scheduler.bat      ← Windows Task Scheduler config
│
├── run_watcher.bat               ← File system watcher
├── run_gmail_watcher.bat         ← Gmail watcher
├── run_linkedin_watcher.bat      ← LinkedIn watcher
├── run_social_watcher.bat        ← Social media watcher [NEW Gold]
├── run_odoo_mcp.bat              ← Odoo MCP server [NEW Gold]
├── run_social_mcp.bat            ← Social Media MCP server [NEW Gold]
├── run_ralph.bat                 ← Ralph Wiggum loop [NEW Gold]
├── run_agent.bat                 ← Claude agent (manual)
├── run_orchestrator.bat          ← Master orchestrator
│
└── AI_Employee_Vault/
    │
    ├── Dashboard.md              ← Live system dashboard
    ├── Company_Handbook.md       ← Rules of engagement
    ├── Business_Goals.md         ← Q1 targets + strategy
    │
    ├── Inbox/                    ← Drop files here
    ├── Needs_Action/             ← Watcher routes files here
    ├── Done/                     ← Completed tasks
    │
    ├── Plans/                    ← Claude-generated execution plans
    ├── Pending_Approval/         ← Items awaiting human review
    ├── Approved/                 ← Human-approved items
    ├── Rejected/                 ← Rejected items
    │
    ├── Briefings/                ← Weekly CEO Briefings (Gold: + Odoo)
    ├── Accounting/               ← Odoo reports [NEW Gold]
    ├── Social_Media/             ← Cross-platform post logs [NEW Gold]
    │
    ├── Logs/
    │   ├── activity.log
    │   ├── agent.log
    │   ├── orchestrator.log
    │   ├── gmail_watcher.log
    │   ├── linkedin_watcher.log
    │   ├── social_media_watcher.log  ← [NEW Gold]
    │   ├── odoo_mcp.log              ← [NEW Gold]
    │   ├── social_media_mcp.log      ← [NEW Gold]
    │   ├── ralph_wiggum.log          ← [NEW Gold]
    │   ├── task_catalog.jsonl
    │   ├── email_audit.jsonl
    │   ├── dispatch_audit.jsonl
    │   ├── odoo_audit.jsonl          ← [NEW Gold]
    │   └── social_media_audit.jsonl  ← [NEW Gold]
    │
    └── Skills/
        ├── INDEX.md                  ← 17 skills registry (Gold)
        ├── vault_reader.md
        ├── vault_writer.md
        ├── task_classifier.md
        ├── plan_generator.md
        ├── file_mover.md
        ├── action_processor.md
        ├── dashboard_updater.md
        ├── llm_reasoner.md
        ├── email_sender.md
        ├── gmail_monitor.md
        ├── linkedin_poster.md
        ├── scheduler.md
        ├── odoo_accounting.md        ← [NEW Gold]
        ├── social_media_poster.md    ← [NEW Gold]
        ├── ralph_wiggum.md           ← [NEW Gold]
        ├── cross_domain_integrator.md← [NEW Gold]
        └── audit_log_retention.md    ← [NEW Gold]
```

---

## MCP Servers (Gold)

Gold tier runs **3 MCP servers** — a key differentiator from Silver:

| Server | File | Tools | Purpose |
|--------|------|-------|---------|
| Email MCP | `email_mcp_server.py` | send_email, draft_email | SMTP email sending |
| **Odoo MCP** | `odoo_mcp_server.py` | odoo_create_invoice, odoo_list_invoices, odoo_get_accounting_summary, +6 more | Odoo Community accounting |
| **Social Media MCP** | `social_media_mcp_server.py` | social_post_all, social_post_facebook, social_post_instagram, social_post_twitter, social_get_cross_summary, +3 more | Facebook/Instagram/Twitter |

---

## Quick Start (DEV_MODE)

**Zero configuration — no API keys needed!**

```batch
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set DEV_MODE in .env
# Edit .env: DEV_MODE=true

# 3. Test all Gold-tier components
python odoo_mcp_server.py --standalone
python social_media_mcp_server.py --standalone
python ralph_wiggum_hook.py --demo

# 4. Start watchers (4 terminals)
run_gmail_watcher.bat --dev
run_linkedin_watcher.bat --dev
run_social_watcher.bat --dev
run_watcher.bat

# 5. Start orchestrator
run_orchestrator.bat

# 6. Test accounting audit
python claude_agent.py --accounting-audit

# 7. Test social post
python claude_agent.py --social-post "Testing Gold tier social posting! #AIEmployee"

# 8. View in Obsidian: open AI_Employee_Vault/
```

---

## Full Setup Guide

### Step 1 — Install Dependencies

```batch
pip install -r requirements.txt
playwright install chromium
```

### Step 2 — Configure Environment

```batch
copy .env.example .env
```

Edit `.env` with your credentials (see full `.env` file for all variables).

### Step 3 — Set Up Gmail API (Silver — required)

1. Google Cloud Console → Enable Gmail API
2. Create OAuth 2.0 credentials (Desktop App)
3. Download as `credentials.json`
4. First run → browser OAuth flow

### Step 4 — Set Up Odoo Community (Gold)

**Option A: Docker (fastest)**
```batch
docker run -d -p 8069:8069 -e POSTGRES_DB=odoo odoo:19
```

**Option B: Native install**
```
https://www.odoo.com/documentation/19.0/administration/install.html
```

After install:
1. Create database named `odoo`
2. Set `ODOO_URL`, `ODOO_DB`, `ODOO_USERNAME`, `ODOO_PASSWORD` in `.env`
3. Test: `python odoo_mcp_server.py --test-connection`

**No Odoo? Use DEV_MODE:**
```
ODOO_URL=http://localhost:8069  # ignored in DEV_MODE
DEV_MODE=true
```

### Step 5 — Set Up Facebook/Instagram (Gold)

1. Meta Developer Portal → [developers.facebook.com](https://developers.facebook.com)
2. Create App → Add Facebook Login + Pages products
3. Get Page Access Token (long-lived)
4. Link Instagram Business Account to Facebook Page
5. Get Instagram Account ID (Business Account numeric ID)
6. Set in `.env`:
   ```
   FACEBOOK_PAGE_ID=your_page_id
   FACEBOOK_ACCESS_TOKEN=your_page_access_token
   INSTAGRAM_ACCOUNT_ID=your_ig_account_id
   ```

### Step 6 — Set Up Twitter/X (Gold)

1. Twitter Developer Portal → [developer.twitter.com](https://developer.twitter.com)
2. Create Project & App (Free tier: read-only; Basic tier: write)
3. Generate API Keys + Access Tokens
4. Set in `.env`:
   ```
   TWITTER_API_KEY=
   TWITTER_API_SECRET=
   TWITTER_ACCESS_TOKEN=
   TWITTER_ACCESS_SECRET=
   TWITTER_BEARER_TOKEN=
   ```

### Step 7 — Configure Claude Code MCP Servers

Copy `mcp_config.json` content to `~/.claude/mcp.json` (update paths):

```json
{
  "servers": [
    {"name": "email",        "command": "python", "args": ["path/to/email_mcp_server.py"]},
    {"name": "odoo",         "command": "python", "args": ["path/to/odoo_mcp_server.py"]},
    {"name": "social-media", "command": "python", "args": ["path/to/social_media_mcp_server.py"]}
  ]
}
```

### Step 8 — Windows Task Scheduler

```batch
# Run as Administrator
setup_task_scheduler.bat
```

---

## Running the System

### Recommended: 5-Terminal Gold Setup

**Terminal 1 — File System Watcher**
```batch
run_watcher.bat
```

**Terminal 2 — Gmail + LinkedIn Watchers**
```batch
run_gmail_watcher.bat
run_linkedin_watcher.bat
```

**Terminal 3 — Social Media Watcher (Gold)**
```batch
run_social_watcher.bat     # Live mode
run_social_watcher.bat --dev  # Simulated
```

**Terminal 4 — Master Orchestrator (Gold)**
```batch
run_orchestrator.bat
```

### Gold-Tier Manual Commands

```batch
# Odoo accounting
python odoo_mcp_server.py --standalone          # Demo all Odoo tools
python odoo_mcp_server.py --test-connection     # Test Odoo connectivity
python claude_agent.py --odoo-summary           # Write monthly summary to vault
python claude_agent.py --accounting-audit        # Full weekly audit

# Social media
python social_media_mcp_server.py --standalone  # Demo all social tools
python claude_agent.py --social-post "TEXT"     # Post to all platforms
python orchestrator.py --social-post "TEXT"     # Same via orchestrator

# Ralph Wiggum loop
python ralph_wiggum_hook.py --demo              # Demo autonomous loop
python ralph_wiggum_hook.py --list-tasks        # Show active tasks
python claude_agent.py --accounting-audit       # Run with Ralph Wiggum

# Cross-domain
python claude_agent.py --cross-domain-status    # Personal + Business overview

# Audit retention
python claude_agent.py --enforce-retention      # Purge logs > 90 days

# Gold CEO Briefing
python claude_agent.py --briefing               # Gold briefing with Odoo data
python orchestrator.py --briefing               # Same via orchestrator
```

---

## Ralph Wiggum Autonomous Loop

The **Ralph Wiggum** pattern is the Gold tier's key autonomy feature.
It allows the AI Employee to work on multi-step tasks without human intervention.

### How It Works

```
1. Task created with prompt (e.g., "Process all emails and create invoices")
2. Claude Code runs one iteration
3. Stop hook checks: Is task in /Done?
   YES → allow exit ✅
   NO  → block exit, re-inject enriched prompt with previous output context
4. Loop continues until: (a) task complete, (b) max iterations, or (c) error
5. If max iterations: escalation file created in /Needs_Action/ for human review
```

### Completion Strategies

| Strategy | How | When to Use |
|----------|-----|-------------|
| File-based | Task file appears in `/Done/` | Default; most reliable |
| Promise-based | Claude outputs `<promise>TASK_COMPLETE</promise>` | Simple tasks |
| Both | Either signal works | Gold tier default |

### Claude Code Stop Hook Configuration

Add to `.claude/settings.json`:
```json
{
  "hooks": {
    "Stop": [{
      "command": "python D:/path/to/ralph_wiggum_hook.py --hook-mode"
    }]
  }
}
```

---

## Odoo Accounting Integration

The **Odoo MCP Server** connects to Odoo Community via JSON-RPC (no external library needed).

### Supported Operations

```python
# Via Claude Code (MCP)
odoo_create_invoice(partner_name="Client A", amount=2500, description="January services")
odoo_list_invoices(state="posted", invoice_type="out_invoice")
odoo_confirm_invoice(invoice_id=42)
odoo_get_accounting_summary(period="month")
odoo_get_ceo_briefing_data()

# Via Python (direct)
from odoo_mcp_server import OdooTools
summary = OdooTools.get_accounting_summary("month")
data = OdooTools.get_ceo_briefing_data()
```

### End-to-End Invoice Flow (Gold)

```
WhatsApp/Email: "Can you send me the invoice?"
    ↓ Watcher detects
Needs_Action/WHATSAPP_client_a.md created
    ↓ Claude processes
Plans/PLAN_invoice_client_a.md created
    ↓ Odoo MCP
Invoice created in Odoo (draft)
    ↓ HITL
Pending_Approval/EMAIL_invoice_client_a.md
    ↓ Human approves
Email MCP sends invoice + Odoo confirms
    ↓ Logging
odoo_audit.jsonl + email_audit.jsonl updated
    ↓ Done
All files → Done/
```

---

## Social Media Integration

### Platforms & Methods

| Platform | API | Fallback | Notes |
|----------|-----|---------|-------|
| Facebook | Graph API v19 | DEV_MODE | Requires Page Access Token |
| Instagram | Graph API v19 | DEV_MODE | Requires FB Business + linked IG |
| Twitter/X | API v2 OAuth1 | DEV_MODE | Requires Basic tier ($100/mo) for write |

### Posting Flow (HITL)

```
1. AI generates post from Business_Goals.md
2. Draft → Pending_Approval/SOCIAL_ALL_YYYYMMDD.md
3. Human reviews + edits post text
4. Human moves to Approved/
5. Orchestrator detects → dispatches to all 3 platforms
6. Results logged to Social_Media/ + social_media_audit.jsonl
7. File moved to Done/
```

### Social Media Watcher

Monitors for business-relevant interactions:
- Facebook: page comments, mentions
- Instagram: comments on recent posts
- Twitter/X: @mentions

Keywords triggering high-priority routing:
`invoice, pricing, demo, interested, quote, hire, project, urgent, asap, help, payment`

---

## Weekly Business & Accounting Audit

Every Sunday at 7:30 AM, the orchestrator generates a comprehensive audit:

```
AI_Employee_Vault/Briefings/YYYY-MM-DD_Weekly_Accounting_Audit.md
```

**Contents:**
1. LLM-generated Executive Summary
2. Accounting Dashboard (from Odoo)
   - Revenue, collected, outstanding A/R, net profit
   - Overdue invoices table
3. Social Media Performance (cross-platform)
4. Cross-Domain Status (Personal + Business)

**Manual trigger:**
```batch
python claude_agent.py --accounting-audit
python orchestrator.py --accounting-audit
```

---

## Cross-Domain Integration

Gold tier unifies **Personal** and **Business** domains:

```python
status = CrossDomainIntegrator.get_domain_status()
# Returns:
{
  "personal": {
    "emails_pending":    5,     ← Gmail inbox
    "approvals_pending": 2,     ← Items awaiting review
  },
  "business": {
    "social_posts_pending": 1,  ← Drafted social posts
    "accounting_reports":   3,  ← Odoo summaries in vault
    "social_notifications": 4,  ← FB/IG/Twitter leads
  },
  "total_pending_items": 12,
}
```

---

## Human-in-the-Loop Workflow

Every sensitive action requires approval. Gold adds social media:

```
AI generates draft/plan
    ↓
File written to Pending_Approval/
    ↓
You review in Obsidian
    ↓
    ├── Approve → move file to Approved/
    ├── Reject  → move file to Rejected/
    └── Modify  → edit the file, then move to Approved/
         ↓
Orchestrator detects Approved/ file
    ↓
Dispatches action:
    • email*.md     → Email MCP (SMTP)
    • linkedin*.md  → LinkedIn API / Playwright
    • social_all*.md → Social Media MCP (Gold: FB + IG + Twitter)
    • payment*.md   → NEVER auto-dispatched (always manual)
    ↓
Audit log entry written
    ↓
File moved to Done/
```

---

## Error Recovery & Graceful Degradation

### Retry Decorator (Gold)

All external API calls use exponential backoff:

```python
@with_retry(max_attempts=3, base_delay=1.0, max_delay=60.0)
def send_email(...):
    ...
```

| Attempt | Delay |
|---------|-------|
| 1 | immediate |
| 2 | 1 second |
| 3 | 2 seconds |

### Graceful Degradation Table

| Component Failure | System Response |
|-------------------|----------------|
| Odoo unavailable | Write DEV_MODE simulation; log error; continue |
| Facebook API down | Instagram + Twitter still work; log FB failure |
| Twitter API rate limited | Queue post; retry next cycle |
| Gmail API timeout | Retry 3x; queue locally; alert if still failing |
| Claude API unavailable | Rule-based fallback mode activates |
| Vault locked/full | Write to temp folder; sync when available |
| Watcher crashes | Watchdog detects stale log; auto-restart available |

### DEV_MODE Fallback Chain

```
Real API call
    ↓ (if fails OR DEV_MODE=true)
Simulated response with realistic data
    ↓
Logged with "mode": "dev" tag
    ↓
Normal workflow continues
```

---

## Comprehensive Audit Logging

Every action is logged. Gold tier adds Odoo and social media logs.

### Audit Files

| File | Events Logged |
|------|--------------|
| `task_catalog.jsonl` | All task processing |
| `email_audit.jsonl` | Email sends + drafts |
| `linkedin_posts.jsonl` | LinkedIn post audit |
| `dispatch_audit.jsonl` | Orchestrator dispatch |
| `odoo_audit.jsonl` | Odoo operations [Gold] |
| `social_media_audit.jsonl` | FB/IG/Twitter posts [Gold] |

### Log Entry Format

```json
{
  "timestamp":     "2026-02-22T10:30:00Z",
  "action_type":   "odoo_create_invoice",
  "actor":         "odoo_mcp_server",
  "parameters":    {"invoice_id": 42, "amount": 2500.00, "partner": "Client A"},
  "mode":          "live",
  "approval_status": "auto",
  "result":        "success"
}
```

### 90-Day Retention Policy

Enforced every Sunday at 23:00:

```batch
python claude_agent.py --enforce-retention
```

- Removes JSONL entries older than 90 days
- Trims `.log` files to last 10,000 lines
- Summary report after each enforcement run

---

## Agent Skills Reference

**17 Total Skills** — Bronze (7) + Silver (5) + Gold (5)

| Skill | Class | Tier | Purpose |
|-------|-------|------|---------|
| LLM Reasoner | `LLMReasoner` | Silver | Claude API reasoning |
| Vault Reader | `VaultReader` | Bronze | Read vault files/dirs |
| Vault Writer | `VaultWriter` | Bronze | Write vault files |
| Task Classifier | `GoldTaskClassifier` | Gold | LLM + social_notification |
| Plan Generator | `PlanGenerator` | Silver | LLM plan creation |
| Email Drafter | `EmailDrafter` | Silver | AI email drafts |
| Email Sender | `EmailSender` (MCP) | Silver | SMTP dispatch |
| LinkedIn Generator | `LinkedInContentGenerator` | Silver | LinkedIn posts |
| File Mover | `FileMover` | Bronze | Safe copy-verify-delete |
| Action Processor | `ActionProcessor` | Silver | Full pipeline |
| Dashboard Updater | `DashboardUpdater` | Silver | Metrics dashboard |
| CEO Briefing | `GoldCEOBriefingGenerator` | Gold | + Odoo + Social |
| Scheduler | `OrchestratorState` | Silver | Time-based triggers |
| **Odoo Accounting** | `OdooAccountingSkill` | **Gold** | JSON-RPC Odoo |
| **Social Media Poster** | `SocialMediaPosterSkill` | **Gold** | FB + IG + Twitter |
| **Ralph Wiggum** | `RalphWiggumSkill` | **Gold** | Autonomous loop |
| **Cross-Domain Integrator** | `CrossDomainIntegrator` | **Gold** | Personal + Business |
| **Audit Retention** | `AuditLogRetentionManager` | **Gold** | 90-day policy |

Full documentation: `AI_Employee_Vault/Skills/`

---

## MCP Configuration

Add to `~/.claude/mcp.json` (see `mcp_config.json` for template):

```json
{
  "servers": [
    {
      "name": "email",
      "command": "python",
      "args": ["D:/path/to/email_mcp_server.py"]
    },
    {
      "name": "odoo",
      "command": "python",
      "args": ["D:/path/to/odoo_mcp_server.py"],
      "env": {"DEV_MODE": "true"}
    },
    {
      "name": "social-media",
      "command": "python",
      "args": ["D:/path/to/social_media_mcp_server.py"],
      "env": {"DEV_MODE": "true"}
    }
  ]
}
```

Claude Code can then directly call:
- `send_email`, `draft_email` (Email MCP)
- `odoo_create_invoice`, `odoo_get_accounting_summary`, ... (Odoo MCP)
- `social_post_all`, `social_get_cross_summary`, ... (Social MCP)

---

## Security Architecture

### Credential Management

- All secrets in `.env` (never committed to Git)
- Gmail OAuth token: `gmail_token.json` (`.gitignore`)
- LinkedIn session: `linkedin_session/` (`.gitignore`)
- Odoo password: `.env` only (never in vault)
- Social media tokens: `.env` only

### Permission Boundaries

| Action | Auto-Approve | Always Require Human |
|--------|-------------|---------------------|
| Email reply | Never | Always |
| LinkedIn post | Never | Always |
| Facebook/Instagram/Twitter | Never | Always |
| Odoo draft invoice | Never | Always |
| Odoo confirm invoice | Never | Always |
| Payment | Never | Always (never auto-dispatched) |
| File create in vault | Yes | — |
| File delete | Never | Always |

### Rate Limits

- Email: max 10 sends/hour
- LinkedIn: max 1 post/day
- Facebook: max 5 posts/day
- Instagram: max 3 posts/day
- Twitter: max 10 tweets/day
- Odoo invoice creation: max 20/day

---

## Troubleshooting

### Odoo connection failed
```batch
python odoo_mcp_server.py --test-connection
# Or use DEV_MODE: set DEV_MODE=true in .env
```

### Social media posts not working
```batch
python social_media_mcp_server.py --test-connection
# Use DEV_MODE for demos: set DEV_MODE=true in .env
```

### Ralph Wiggum loop stuck
```batch
python ralph_wiggum_hook.py --list-tasks
# Check AI_Employee_Vault/Logs/ralph_wiggum.log
# Delete stale state: AI_Employee_Vault/Logs/rw_state_*.json
```

### Accounting audit fails
```batch
# With DEV_MODE=true — works without Odoo
python claude_agent.py --accounting-audit
# Check AI_Employee_Vault/Logs/odoo_mcp.log
```

### Social watcher not detecting keywords
```
# Check SOCIAL_KEYWORDS in .env
# Default: invoice,pricing,demo,interested,quote,hire,project,urgent,asap,help,payment
# Run once to test: python watchers/social_media_watcher.py --once --dev
```

---

## Architecture Lessons Learned

### What Worked Well

1. **DEV_MODE throughout** — Every component has a simulation mode. This was essential for iterative development without real API credentials. The fallback chain (real API → DEV_MODE → error logged) prevented development blockers.

2. **File-based state is extremely robust** — Using markdown files as the communication layer between components (Needs_Action → Plans → Pending_Approval → Approved → Done) means the system is fully inspectable, debuggable, and recoverable by humans at any point.

3. **MCP server pattern scales beautifully** — Adding Odoo and Social Media as separate MCP servers (vs. adding to claude_agent.py) kept each concern isolated. Claude Code can call them independently, and they each have their own DEV_MODE.

4. **Ralph Wiggum loop solves the "lazy agent" problem** — Without this pattern, Claude Code processes one round of tasks and waits for input. The stop hook re-injection keeps it working until genuinely done.

5. **JSON-RPC for Odoo with stdlib only** — No `odoo-client` library needed. Python's `urllib` handles all JSON-RPC calls, keeping dependencies minimal.

### What Was Challenging

1. **Twitter write access costs money** — Twitter/X API v2 requires at least Basic tier ($100/month) for write access. DEV_MODE mitigates this for demos.

2. **Instagram requires a business account** — Personal Instagram accounts can't use the Graph API for posting. Requires Facebook Business Manager setup.

3. **Odoo Community setup is non-trivial** — Requires PostgreSQL + Odoo server. Docker simplifies this considerably.

4. **The Ralph Wiggum hook mode** — Claude Code's stop hook integration requires specific exit code handling (exit code 2 blocks exit). The implementation uses subprocess + prompt injection as the programmatic equivalent.

5. **Cross-platform social post character limits** — Twitter's 280-char limit vs. Instagram's 2200 vs. Facebook's 63,206. The system truncates intelligently but rich content requires platform-specific drafts.

### Production Recommendations

1. Use **PM2** or **Windows Task Scheduler** for always-on watchers
2. Set up **Odoo on Docker** for easy Odoo Community deployment
3. Use **long-lived Facebook Page Access Tokens** (60-day validity → refresh before expiry)
4. Monitor `AI_Employee_Vault/Logs/` daily for errors
5. Review `Briefings/` weekly and `Accounting/` monthly
6. Run `--enforce-retention` monthly if not using Task Scheduler

---

## Schedule Summary

| Task | Schedule | How |
|------|----------|-----|
| Dashboard update | Daily 8:00 AM | Orchestrator |
| LinkedIn post draft | Daily 9:00 AM | Orchestrator |
| Social post (all platforms) | Daily 10:00 AM | Orchestrator [Gold] |
| Gold CEO Briefing | Monday 7:00 AM | Orchestrator [Gold] |
| Weekly Accounting Audit | Sunday 7:30 AM | Orchestrator [Gold] |
| Audit Log Retention | Sunday 11:00 PM | Orchestrator [Gold] |
| Approval dispatch | Every 30 seconds | Orchestrator (continuous) |

---

## Safety Checklist

Before deploying live:
- [ ] Tested with `DEV_MODE=true` — full Gold demo flow works
- [ ] Tested with `DRY_RUN=true` — no unintended writes
- [ ] `.env` configured with all required keys
- [ ] `credentials.json` and `gmail_token.json` in `.gitignore`
- [ ] `Company_Handbook.md` personalised with your rules
- [ ] `Business_Goals.md` updated with your actual goals
- [ ] Email SMTP tested: `python email_mcp_server.py --test-connection --standalone`
- [ ] Odoo connection tested: `python odoo_mcp_server.py --test-connection`
- [ ] Social media tested: `python social_media_mcp_server.py --standalone`
- [ ] At least one full HITL cycle tested (approve an email draft)
- [ ] At least one accounting audit generated: `python claude_agent.py --accounting-audit`
- [ ] Dashboard.md rendering correctly in Obsidian

---

*AI Employee — Gold Tier | Personal AI Employee Hackathon 2026*
*Architecture: Perception → Reasoning → Action → Orchestration*
*Local-first | Privacy-preserving | Human-in-the-loop | Autonomous*
*BY (MERCHANTSONS) GIAIC ROLL # 00037391*
