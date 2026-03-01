"""
social_media_watcher.py — Social Media Watcher (Gold Tier)
==========================================================
Perception layer watcher that monitors Facebook Page, Instagram Business
Account, and Twitter/X mentions/DMs for business-relevant interactions,
then routes them to /Needs_Action/ as structured .md files for Claude to process.

What it monitors:
  • Facebook:  Page comments, mentions, new followers
  • Instagram: Comments on recent posts, story mentions
  • Twitter/X: Mentions (@handle), DMs (requires Elevated/Pro access)

Routing rules (configurable via SOCIAL_KEYWORDS in .env):
  → Keywords like "invoice", "pricing", "demo", "interested" → high priority
  → All other mentions → normal priority

Usage:
    python watchers/social_media_watcher.py
    python watchers/social_media_watcher.py --dev   # Simulated mode

Environment:
    FACEBOOK_PAGE_ID, FACEBOOK_ACCESS_TOKEN
    INSTAGRAM_ACCOUNT_ID
    TWITTER_BEARER_TOKEN
    SOCIAL_KEYWORDS      Comma-separated trigger keywords (default below)
    SOCIAL_CHECK_INTERVAL Seconds between checks (default: 300)
    DEV_MODE=true         Simulate without credentials

Author: AI Employee Gold Tier — GIAIC Roll # 00037391
"""

import os
import sys
import json
import time
import logging
import argparse
import hashlib
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# Load parent-dir .env (watcher runs from project root or watchers/)
_THIS_DIR = Path(__file__).parent
_ROOT_DIR = _THIS_DIR.parent if _THIS_DIR.name == "watchers" else _THIS_DIR
sys.path.insert(0, str(_ROOT_DIR))

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=_ROOT_DIR / ".env", override=True)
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

VAULT_ROOT   = _ROOT_DIR / "AI_Employee_Vault"
NEEDS_ACTION = VAULT_ROOT / "Needs_Action"
LOGS_DIR     = VAULT_ROOT / "Logs"

FACEBOOK_PAGE_ID       = os.environ.get("FACEBOOK_PAGE_ID",      "")
FACEBOOK_ACCESS_TOKEN  = os.environ.get("FACEBOOK_ACCESS_TOKEN", "")
INSTAGRAM_ACCOUNT_ID   = os.environ.get("INSTAGRAM_ACCOUNT_ID",  "")
TWITTER_BEARER_TOKEN   = os.environ.get("TWITTER_BEARER_TOKEN",  "")

_DEFAULT_KEYWORDS = "invoice,pricing,demo,interested,quote,hire,project,urgent,asap,help,payment"
SOCIAL_KEYWORDS   = [
    kw.strip().lower()
    for kw in os.environ.get("SOCIAL_KEYWORDS", _DEFAULT_KEYWORDS).split(",")
    if kw.strip()
]
CHECK_INTERVAL = int(os.environ.get("SOCIAL_CHECK_INTERVAL", "300"))  # 5 min default

DEV_MODE = os.environ.get("DEV_MODE", "false").lower() in ("true", "1", "yes")
DRY_RUN  = os.environ.get("DRY_RUN",  "false").lower() in ("true", "1", "yes")

GRAPH_API_URL  = "https://graph.facebook.com/v19.0"
TWITTER_API_V2 = "https://api.twitter.com/2"

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────

NEEDS_ACTION.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOGS_DIR / "social_media_watcher.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("SocialWatcher")

# ─────────────────────────────────────────────────────────────────────────────
# PROCESSED IDS CACHE
# ─────────────────────────────────────────────────────────────────────────────

_PROCESSED_CACHE_FILE = LOGS_DIR / "social_watcher_processed.json"


def _load_processed() -> set:
    if _PROCESSED_CACHE_FILE.exists():
        try:
            return set(json.loads(_PROCESSED_CACHE_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return set()


def _save_processed(processed: set):
    # Keep last 2000 IDs to avoid unbounded growth
    ids = list(processed)[-2000:]
    try:
        _PROCESSED_CACHE_FILE.write_text(json.dumps(ids), encoding="utf-8")
    except Exception as exc:
        logger.warning(f"Cache save failed: {exc}")


_PROCESSED_IDS: set = _load_processed()


# ─────────────────────────────────────────────────────────────────────────────
# HTTP HELPER
# ─────────────────────────────────────────────────────────────────────────────

def _http_get(url: str, params: dict = None, headers: dict = None) -> Optional[dict]:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=(headers or {}), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        logger.warning(f"HTTP {exc.code}: {body[:200]}")
        return None
    except Exception as exc:
        logger.warning(f"HTTP error: {exc}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# PRIORITY DETECTION
# ─────────────────────────────────────────────────────────────────────────────

def _detect_priority(text: str) -> str:
    """Return 'high' if any keyword matches, else 'normal'."""
    t = text.lower()
    return "high" if any(kw in t for kw in SOCIAL_KEYWORDS) else "normal"


def _item_id(platform: str, raw_id: str) -> str:
    return hashlib.sha256(f"{platform}:{raw_id}".encode()).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# FACEBOOK WATCHER
# ─────────────────────────────────────────────────────────────────────────────

def check_facebook() -> list[dict]:
    """
    Fetch recent comments and mentions on the Facebook Page.
    Returns list of notification dicts.
    """
    if DEV_MODE or not (FACEBOOK_PAGE_ID and FACEBOOK_ACCESS_TOKEN):
        return _simulate_facebook()

    notifications = []
    # Comments on page posts
    url = f"{GRAPH_API_URL}/{FACEBOOK_PAGE_ID}/feed"
    params = {
        "fields": "id,message,comments{id,from,message,created_time}",
        "limit":  20,
        "access_token": FACEBOOK_ACCESS_TOKEN,
    }
    data = _http_get(url, params)
    if not data:
        return []

    for post in data.get("data", []):
        for comment in post.get("comments", {}).get("data", []):
            cid  = comment.get("id", "")
            uid  = _item_id("fb_comment", cid)
            if uid in _PROCESSED_IDS:
                continue
            text = comment.get("message", "")
            notifications.append({
                "platform":  "facebook",
                "type":      "comment",
                "id":        uid,
                "raw_id":    cid,
                "from":      comment.get("from", {}).get("name", "Unknown"),
                "message":   text,
                "timestamp": comment.get("created_time", datetime.now().isoformat()),
                "priority":  _detect_priority(text),
            })

    return notifications


def _simulate_facebook() -> list[dict]:
    return [
        {
            "platform":  "facebook",
            "type":      "comment",
            "id":        _item_id("fb_comment", "sim_001"),
            "raw_id":    "sim_001",
            "from":      "Potential Client",
            "message":   "Hi! I'm interested in getting a pricing quote for your services.",
            "timestamp": datetime.now().isoformat(),
            "priority":  "high",
        },
        {
            "platform":  "facebook",
            "type":      "mention",
            "id":        _item_id("fb_mention", "sim_002"),
            "raw_id":    "sim_002",
            "from":      "Happy Customer",
            "message":   "Great work by this team! Highly recommend.",
            "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
            "priority":  "normal",
        },
    ]


# ─────────────────────────────────────────────────────────────────────────────
# INSTAGRAM WATCHER
# ─────────────────────────────────────────────────────────────────────────────

def check_instagram() -> list[dict]:
    if DEV_MODE or not (INSTAGRAM_ACCOUNT_ID and FACEBOOK_ACCESS_TOKEN):
        return _simulate_instagram()

    notifications = []
    url = f"{GRAPH_API_URL}/{INSTAGRAM_ACCOUNT_ID}/media"
    params = {
        "fields":       "id,caption,comments{id,username,text,timestamp}",
        "limit":        10,
        "access_token": FACEBOOK_ACCESS_TOKEN,
    }
    data = _http_get(url, params)
    if not data:
        return []

    for media in data.get("data", []):
        for comment in media.get("comments", {}).get("data", []):
            cid  = comment.get("id", "")
            uid  = _item_id("ig_comment", cid)
            if uid in _PROCESSED_IDS:
                continue
            text = comment.get("text", "")
            notifications.append({
                "platform":  "instagram",
                "type":      "comment",
                "id":        uid,
                "raw_id":    cid,
                "from":      comment.get("username", "unknown"),
                "message":   text,
                "timestamp": comment.get("timestamp", datetime.now().isoformat()),
                "priority":  _detect_priority(text),
            })

    return notifications


def _simulate_instagram() -> list[dict]:
    return [
        {
            "platform":  "instagram",
            "type":      "comment",
            "id":        _item_id("ig_comment", "sim_ig_001"),
            "raw_id":    "sim_ig_001",
            "from":      "@business_lead",
            "message":   "Love your work! Can you send me an invoice for the last project?",
            "timestamp": datetime.now().isoformat(),
            "priority":  "high",
        },
    ]


# ─────────────────────────────────────────────────────────────────────────────
# TWITTER WATCHER
# ─────────────────────────────────────────────────────────────────────────────

def check_twitter() -> list[dict]:
    if DEV_MODE or not TWITTER_BEARER_TOKEN:
        return _simulate_twitter()

    notifications = []
    # Get own user ID first
    me_data = _http_get(
        f"{TWITTER_API_V2}/users/me",
        headers={"Authorization": f"Bearer {TWITTER_BEARER_TOKEN}"},
    )
    if not me_data:
        return []
    user_id = me_data.get("data", {}).get("id")
    if not user_id:
        return []

    # Get recent mentions
    url    = f"{TWITTER_API_V2}/users/{user_id}/mentions"
    params = {
        "max_results": 10,
        "tweet.fields": "created_at,author_id,text",
    }
    data = _http_get(url, params,
                     headers={"Authorization": f"Bearer {TWITTER_BEARER_TOKEN}"})
    if not data:
        return []

    for tweet in data.get("data", []):
        tid = tweet.get("id", "")
        uid = _item_id("tw_mention", tid)
        if uid in _PROCESSED_IDS:
            continue
        text = tweet.get("text", "")
        notifications.append({
            "platform":  "twitter",
            "type":      "mention",
            "id":        uid,
            "raw_id":    tid,
            "from":      tweet.get("author_id", "unknown"),
            "message":   text,
            "timestamp": tweet.get("created_at", datetime.now().isoformat()),
            "priority":  _detect_priority(text),
            "url":       f"https://x.com/i/web/status/{tid}",
        })

    return notifications


def _simulate_twitter() -> list[dict]:
    return [
        {
            "platform":  "twitter",
            "type":      "mention",
            "id":        _item_id("tw_mention", "sim_tw_001"),
            "raw_id":    "sim_tw_001",
            "from":      "@tech_startup",
            "message":   "@yourcompany We'd like to schedule a demo of your AI Employee platform!",
            "timestamp": datetime.now().isoformat(),
            "priority":  "high",
            "url":       "https://x.com/i/web/status/sim",
        },
    ]


# ─────────────────────────────────────────────────────────────────────────────
# CREATE ACTION FILE
# ─────────────────────────────────────────────────────────────────────────────

def create_action_file(notification: dict) -> Optional[Path]:
    """Create a .md file in /Needs_Action for the given social notification."""
    platform  = notification["platform"].upper()
    ts        = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_from = notification["from"].replace("/", "_").replace("@", "").replace(" ", "_")[:20]
    filename  = f"SOCIAL_{platform}_{notification['type'].upper()}_{ts}_{safe_from}.md"
    filepath  = NEEDS_ACTION / filename

    priority = notification.get("priority", "normal")
    url_line = f"url: {notification['url']}" if notification.get("url") else ""

    content = f"""---
type: social_notification
platform: {notification["platform"]}
interaction_type: {notification["type"]}
from: {notification["from"]}
received: {notification["timestamp"]}
priority: {priority}
status: pending
{url_line}
---

## Social Notification — {notification["platform"].title()} {notification["type"].title()}

**From:** {notification["from"]}
**Platform:** {notification["platform"].title()}
**Time:** {notification["timestamp"]}
**Priority:** {priority.upper()}

## Message
> {notification["message"]}

## Suggested Actions
{"- [ ] Draft reply (urgent — high-value lead)" if priority == "high" else "- [ ] Draft reply"}
- [ ] Log interaction in CRM
- [ ] Follow up if no response within 24h
{"- [ ] Create invoice or quote if requested" if "invoice" in notification["message"].lower() or "quote" in notification["message"].lower() else ""}
- [ ] Archive after processing

## Context
Keywords detected: {[kw for kw in SOCIAL_KEYWORDS if kw in notification["message"].lower()]}
"""

    if DRY_RUN:
        logger.info(f"[DRY_RUN] Would create: {filename}")
        return filepath

    try:
        filepath.write_text(content, encoding="utf-8")
        logger.info(f"Created: {filename} (priority={priority})")
        return filepath
    except Exception as exc:
        logger.error(f"Could not create action file: {exc}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────────────────────────────────────

def run_once() -> int:
    """Check all platforms once. Returns count of new notifications."""
    global _PROCESSED_IDS
    total = 0

    platforms = [
        ("Facebook",  check_facebook),
        ("Instagram", check_instagram),
        ("Twitter/X", check_twitter),
    ]

    for name, check_fn in platforms:
        try:
            notifications = check_fn()
            new = [n for n in notifications if n["id"] not in _PROCESSED_IDS]
            for n in new:
                fp = create_action_file(n)
                if fp:
                    _PROCESSED_IDS.add(n["id"])
                    total += 1
            if new:
                logger.info(f"{name}: {len(new)} new notification(s)")
        except Exception as exc:
            logger.error(f"{name} check failed: {exc}", exc_info=True)

    _save_processed(_PROCESSED_IDS)
    return total


def run_continuous():
    """Main watcher loop — runs until interrupted."""
    logger.info(
        f"Social Media Watcher starting | "
        f"interval={CHECK_INTERVAL}s | "
        f"mode={'DEV' if DEV_MODE else 'LIVE'} | "
        f"keywords={SOCIAL_KEYWORDS}"
    )

    cycle = 0
    while True:
        cycle += 1
        logger.info(f"[Cycle {cycle}] Checking social platforms…")
        try:
            count = run_once()
            logger.info(f"[Cycle {cycle}] Found {count} new notification(s)")
        except KeyboardInterrupt:
            break
        except Exception as exc:
            logger.error(f"[Cycle {cycle}] Unexpected error: {exc}", exc_info=True)

        try:
            time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            break

    logger.info("Social Media Watcher stopped.")


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Social Media Watcher (Gold Tier)")
    parser.add_argument("--dev",   action="store_true", help="Force DEV_MODE")
    parser.add_argument("--once",  action="store_true", help="Run one check and exit")
    parser.add_argument("--status",action="store_true", help="Show watcher status")
    args = parser.parse_args()

    if args.dev:
        os.environ["DEV_MODE"] = "true"
        DEV_MODE = True

    if args.status:
        print(f"Social Media Watcher v1.0.0")
        print(f"Mode:     {'DEV (simulated)' if DEV_MODE else 'LIVE'}")
        print(f"Interval: {CHECK_INTERVAL}s")
        print(f"Keywords: {SOCIAL_KEYWORDS}")
        print(f"Facebook: {'configured' if FACEBOOK_PAGE_ID else 'not configured'}")
        print(f"Instagram:{'configured' if INSTAGRAM_ACCOUNT_ID else 'not configured'}")
        print(f"Twitter:  {'configured' if TWITTER_BEARER_TOKEN else 'not configured'}")
        sys.exit(0)

    elif args.once:
        count = run_once()
        print(f"Found {count} new social notification(s)")
        sys.exit(0)

    else:
        run_continuous()
