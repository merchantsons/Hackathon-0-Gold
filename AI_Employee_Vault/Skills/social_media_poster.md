# Skill: SocialMediaPosterSkill (Gold Tier)

## Purpose
Posts business content to Facebook, Instagram, and Twitter/X simultaneously
via the Social Media MCP Server. Monitors for business leads and routes them
through the Human-in-the-Loop approval workflow.

## Class
`SocialMediaPosterSkill` in `claude_agent.py`

## MCP Server
`social_media_mcp_server.py` — exposes posting tools via MCP

## Tools Available (via MCP)

| Tool | Description |
|------|-------------|
| `social_post_facebook` | Post to Facebook Page |
| `social_post_instagram` | Post image + caption to Instagram |
| `social_post_twitter` | Post tweet (max 280 chars) |
| `social_post_all` | Post to all platforms at once |
| `social_get_facebook_summary` | Page engagement stats |
| `social_get_instagram_summary` | Profile stats |
| `social_get_twitter_summary` | Account metrics |
| `social_get_cross_summary` | Combined all-platform analytics |

## Watcher
`watchers/social_media_watcher.py` — monitors mentions/comments and routes
high-priority interactions (keywords: invoice, pricing, demo, interested, etc.)
to `/Needs_Action/` as structured .md files.

## Usage in Agent

```python
# Post to all platforms (immediate — requires credentials)
result = SocialMediaPosterSkill.post_to_all("Our AI Employee is live! #AIEmployee")

# Generate + queue for approval (HITL workflow)
path = SocialMediaPosterSkill.generate_and_post_business_update(context="Q1 launch")

# Get cross-platform analytics
summary = SocialMediaPosterSkill.get_summary()

# Dispatch from Approved/ folder
ok = SocialMediaPosterSkill.dispatch_approved_post(Path("Approved/SOCIAL_ALL_*.md"))
```

## Approval Workflow
1. AI generates post → `Pending_Approval/SOCIAL_ALL_YYYYMMDD_HHMMSS.md`
2. Human reviews post text in Obsidian
3. Human moves file to `Approved/`
4. Orchestrator detects → calls `dispatch_approved_post()`
5. Posted to all platforms → logged → moved to `Done/`

## Output
- Social posts logged to `AI_Employee_Vault/Social_Media/post_YYYYMMDD_HHMMSS.md`
- Audit trail in `AI_Employee_Vault/Logs/social_media_audit.jsonl`

## Environment Variables Required
```
# Facebook / Instagram
FACEBOOK_PAGE_ID=
FACEBOOK_ACCESS_TOKEN=
INSTAGRAM_ACCOUNT_ID=

# Twitter / X
TWITTER_API_KEY=
TWITTER_API_SECRET=
TWITTER_ACCESS_TOKEN=
TWITTER_ACCESS_SECRET=
TWITTER_BEARER_TOKEN=
```

## DEV_MODE
Set `DEV_MODE=true` to simulate all posts without real credentials.

## Tier
Gold
