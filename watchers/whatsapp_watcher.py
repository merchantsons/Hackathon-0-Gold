"""
watchers/whatsapp_watcher.py — WhatsApp Business Watcher (Gold Tier)
====================================================================
Perception layer watcher for WhatsApp Business Cloud API.

Two operating modes:
  WEBHOOK mode (default, LIVE):
    Starts a lightweight HTTP server that receives real-time POST webhooks
    from Meta's WhatsApp Business Cloud API. Meta calls this server every
    time a message arrives on your WhatsApp Business number.

  FILE-DROP mode (--file-drop):
    Watches a local folder (whatsapp_inbox/) for .txt/.md files you drop in.
    Useful for local dev without a public URL or ngrok tunnel.

  DEV mode (--dev or DEV_MODE=true):
    Simulates realistic WhatsApp messages without any credentials.
    Cycles through a list of business-relevant scenarios.

What it monitors:
  • Inbound text messages on a WhatsApp Business number
  • Media messages (document, image, voice note — metadata only)
  • Reaction emojis on sent messages

Routing rules (configurable via WHATSAPP_KEYWORDS in .env):
  → Keywords like "invoice", "pricing", "demo", "urgent" → high priority
  → All other messages → normal priority

Usage:
    python watchers/whatsapp_watcher.py              # webhook server (live)
    python watchers/whatsapp_watcher.py --dev        # simulated messages
    python watchers/whatsapp_watcher.py --file-drop  # file-drop folder mode
    python watchers/whatsapp_watcher.py --once --dev # one check then exit
    python watchers/whatsapp_watcher.py --status     # show config

Environment variables:
    WHATSAPP_ACCESS_TOKEN    Meta access token (same as FACEBOOK_ACCESS_TOKEN or separate)
    WHATSAPP_PHONE_NUMBER_ID Phone Number ID from Meta Developer Portal
    WHATSAPP_VERIFY_TOKEN    Webhook verification token you set in Meta Portal
    WHATSAPP_WEBHOOK_PORT    Local port for webhook listener (default: 8080)
    WHATSAPP_KEYWORDS        Comma-separated trigger keywords
    WHATSAPP_CHECK_INTERVAL  Poll interval for file-drop mode (default: 30s)
    DEV_MODE=true            Simulate messages without credentials

Meta Webhook Setup (LIVE mode):
    1. Go to Meta Developer Portal → your app → WhatsApp → Configuration
    2. Set Callback URL: https://your-ngrok.io/webhook (or your server)
    3. Set Verify Token: same as WHATSAPP_VERIFY_TOKEN
    4. Subscribe to: messages
    5. Run this script — it handles the challenge/response handshake

Author: AI Employee Gold Tier — GIAIC Roll # 00037391
"""

import os
import sys
import json
import time
import signal
import logging
import hashlib
import argparse
import threading
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional

# Load parent-dir .env
_THIS_DIR = Path(__file__).parent
_ROOT_DIR = _THIS_DIR.parent if _THIS_DIR.name == "watchers" else _THIS_DIR
sys.path.insert(0, str(_ROOT_DIR))

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=_ROOT_DIR / ".env")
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

VAULT_ROOT      = _ROOT_DIR / "AI_Employee_Vault"
NEEDS_ACTION    = VAULT_ROOT / "Needs_Action"
LOGS_DIR        = VAULT_ROOT / "Logs"
WA_INBOX_DIR    = _ROOT_DIR / "whatsapp_inbox"     # file-drop folder

WA_ACCESS_TOKEN    = os.environ.get("WHATSAPP_ACCESS_TOKEN",    os.environ.get("FACEBOOK_ACCESS_TOKEN", ""))
WA_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
WA_VERIFY_TOKEN    = os.environ.get("WHATSAPP_VERIFY_TOKEN",    "ai_employee_verify_2026")
WA_WEBHOOK_PORT    = int(os.environ.get("WHATSAPP_WEBHOOK_PORT", "8080"))
WA_CHECK_INTERVAL  = int(os.environ.get("WHATSAPP_CHECK_INTERVAL", "30"))

_DEFAULT_KEYWORDS = "invoice,pricing,demo,interested,quote,hire,project,urgent,asap,help,payment,order,refund,complaint"
WA_KEYWORDS = [
    kw.strip().lower()
    for kw in os.environ.get("WHATSAPP_KEYWORDS", _DEFAULT_KEYWORDS).split(",")
    if kw.strip()
]

DEV_MODE = os.environ.get("DEV_MODE", "false").lower() in ("true", "1", "yes")
DRY_RUN  = os.environ.get("DRY_RUN",  "false").lower() in ("true", "1", "yes")

GRAPH_API_URL   = "https://graph.facebook.com/v19.0"
WATCHER_VERSION = "1.0.0"

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────

NEEDS_ACTION.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
WA_INBOX_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOGS_DIR / "whatsapp_watcher.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("WhatsAppWatcher")

# ─────────────────────────────────────────────────────────────────────────────
# PROCESSED-IDS CACHE
# ─────────────────────────────────────────────────────────────────────────────

_PROCESSED_CACHE_FILE = LOGS_DIR / "whatsapp_processed.json"


def _load_processed() -> set:
    if _PROCESSED_CACHE_FILE.exists():
        try:
            return set(json.loads(_PROCESSED_CACHE_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return set()


def _save_processed(processed: set):
    ids = list(processed)[-2000:]
    try:
        _PROCESSED_CACHE_FILE.write_text(json.dumps(ids), encoding="utf-8")
    except Exception as exc:
        logger.warning(f"Cache save failed: {exc}")


_PROCESSED_IDS: set = _load_processed()

# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _detect_priority(text: str) -> str:
    t = text.lower()
    return "high" if any(kw in t for kw in WA_KEYWORDS) else "normal"


def _msg_id(raw_id: str) -> str:
    return hashlib.sha256(f"wa:{raw_id}".encode()).hexdigest()[:16]


def _http_post(url: str, data: dict, headers: dict = None) -> Optional[dict]:
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={**(headers or {}), "Content-Type": "application/json"},
        method="POST",
    )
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
# SIMULATED MESSAGES (DEV_MODE)
# ─────────────────────────────────────────────────────────────────────────────

_SIM_COUNTER = [0]

_SIMULATED_MESSAGES = [
    {
        "id":      "sim_wa_001",
        "from":    "+92 300 1234567",
        "name":    "Ahmed Khan",
        "type":    "text",
        "body":    "Hi! Can you please send me an invoice for the website project?",
        "timestamp": datetime.now().isoformat(),
    },
    {
        "id":      "sim_wa_002",
        "from":    "+92 321 9876543",
        "name":    "Sara Malik",
        "type":    "text",
        "body":    "Interested in your AI services. What is the pricing for the Gold plan?",
        "timestamp": (datetime.now() - timedelta(minutes=15)).isoformat(),
    },
    {
        "id":      "sim_wa_003",
        "from":    "+1 415 555 0192",
        "name":    "James Carter",
        "type":    "text",
        "body":    "Hey, quick question — can we schedule a demo this week?",
        "timestamp": (datetime.now() - timedelta(minutes=45)).isoformat(),
    },
    {
        "id":      "sim_wa_004",
        "from":    "+44 7911 123456",
        "name":    "Emma Wilson",
        "type":    "document",
        "body":    "[Document received: contract_draft.pdf]",
        "timestamp": (datetime.now() - timedelta(hours=1)).isoformat(),
    },
    {
        "id":      "sim_wa_005",
        "from":    "+92 333 1112222",
        "name":    "Usman Ali",
        "type":    "text",
        "body":    "Good morning! Just wanted to say the project looks amazing. Thanks!",
        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
    },
]


def _get_simulated_messages() -> list[dict]:
    """Return the next batch of simulated messages (cycles through list)."""
    idx = _SIM_COUNTER[0] % len(_SIMULATED_MESSAGES)
    msg = _SIMULATED_MESSAGES[idx].copy()
    msg["id"] = f"sim_wa_{_SIM_COUNTER[0]:03d}_{int(time.time())}"
    msg["timestamp"] = datetime.now().isoformat()
    _SIM_COUNTER[0] += 1
    return [msg]


# ─────────────────────────────────────────────────────────────────────────────
# FILE-DROP MODE
# ─────────────────────────────────────────────────────────────────────────────

def _read_file_drop_messages() -> list[dict]:
    """
    Reads .txt / .md files dropped into whatsapp_inbox/.
    File format (first 3 lines optional headers):
        From: <name or number>
        Phone: <phone number>
        <empty line>
        <message body>
    """
    messages = []
    for fpath in WA_INBOX_DIR.glob("*.txt"):
        uid = _msg_id(fpath.name)
        if uid in _PROCESSED_IDS:
            continue
        try:
            text = fpath.read_text(encoding="utf-8").strip()
            lines = text.splitlines()
            from_name, phone, body_start = "Unknown", "local_file", 0

            for i, line in enumerate(lines[:3]):
                if line.lower().startswith("from:"):
                    from_name = line.split(":", 1)[1].strip()
                    body_start = i + 1
                elif line.lower().startswith("phone:"):
                    phone = line.split(":", 1)[1].strip()
                    body_start = i + 1
                elif line == "":
                    body_start = i + 1
                    break

            body = "\n".join(lines[body_start:]).strip() or text
            messages.append({
                "id":        uid,
                "from":      phone,
                "name":      from_name,
                "type":      "text",
                "body":      body,
                "timestamp": datetime.fromtimestamp(fpath.stat().st_mtime).isoformat(),
                "source":    "file_drop",
                "source_file": fpath.name,
            })
        except Exception as exc:
            logger.warning(f"Could not read drop file {fpath.name}: {exc}")

    for fpath in WA_INBOX_DIR.glob("*.md"):
        uid = _msg_id(fpath.name)
        if uid in _PROCESSED_IDS:
            continue
        try:
            text = fpath.read_text(encoding="utf-8").strip()
            messages.append({
                "id":        uid,
                "from":      "file_drop",
                "name":      fpath.stem,
                "type":      "text",
                "body":      text,
                "timestamp": datetime.fromtimestamp(fpath.stat().st_mtime).isoformat(),
                "source":    "file_drop",
                "source_file": fpath.name,
            })
        except Exception as exc:
            logger.warning(f"Could not read drop file {fpath.name}: {exc}")

    return messages


# ─────────────────────────────────────────────────────────────────────────────
# CREATE ACTION FILE
# ─────────────────────────────────────────────────────────────────────────────

def create_action_file(msg: dict) -> Optional[Path]:
    """Create a .md file in /Needs_Action/ for the given WhatsApp message."""
    ts        = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = msg.get("name", "Unknown").replace(" ", "_").replace("/", "_")[:20]
    filename  = f"WHATSAPP_{ts}_{safe_name}.md"
    filepath  = NEEDS_ACTION / filename

    priority  = _detect_priority(msg.get("body", ""))
    msg_type  = msg.get("type", "text")
    source    = msg.get("source", "whatsapp_api")
    has_invoice_kw = any(kw in msg.get("body", "").lower() for kw in ("invoice", "receipt", "payment"))

    content = f"""---
type: whatsapp_message
platform: whatsapp
from_phone: {msg.get("from", "unknown")}
from_name: {msg.get("name", "Unknown")}
message_type: {msg_type}
received: {msg.get("timestamp", datetime.now().isoformat())}
priority: {priority}
source: {source}
status: pending
---

## WhatsApp Message from {msg.get("name", "Unknown")}

**From:** {msg.get("name", "Unknown")} ({msg.get("from", "unknown")})
**Platform:** WhatsApp Business
**Time:** {msg.get("timestamp", datetime.now().isoformat())}
**Priority:** {priority.upper()}
**Message Type:** {msg_type.upper()}

## Message
> {msg.get("body", "(no content)")}

## Suggested Actions
{"- [ ] Draft reply (urgent - high-value lead)" if priority == "high" else "- [ ] Draft reply"}
{"- [ ] Create invoice / quote and send via Email MCP" if has_invoice_kw else ""}
- [ ] Log interaction in CRM
- [ ] Follow up if no response within 24h
- [ ] Send reply via WhatsApp Business API
- [ ] Archive after processing

## Context
Keywords detected: {[kw for kw in WA_KEYWORDS if kw in msg.get("body", "").lower()]}
Source: {source}
{"File: " + msg["source_file"] if msg.get("source_file") else ""}

---
*Generated by WhatsAppWatcher v{WATCHER_VERSION} (Gold Tier)*
*{'[SIMULATED - DEV MODE]' if DEV_MODE else '[LIVE - WhatsApp Cloud API]'}*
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
# SEND REPLY (optional — mark message as read / send reply text)
# ─────────────────────────────────────────────────────────────────────────────

def mark_as_read(message_id: str) -> bool:
    """Mark a WhatsApp message as read via Cloud API."""
    if DEV_MODE or not (WA_ACCESS_TOKEN and WA_PHONE_NUMBER_ID):
        return True
    url  = f"{GRAPH_API_URL}/{WA_PHONE_NUMBER_ID}/messages"
    data = {"messaging_product": "whatsapp", "status": "read", "message_id": message_id}
    result = _http_post(url, data, headers={"Authorization": f"Bearer {WA_ACCESS_TOKEN}"})
    return bool(result)


# ─────────────────────────────────────────────────────────────────────────────
# WEBHOOK HTTP SERVER (LIVE mode)
# ─────────────────────────────────────────────────────────────────────────────

class _WebhookHandler(BaseHTTPRequestHandler):
    """
    Minimal HTTP handler for WhatsApp Cloud API webhooks.
    Handles:
      GET  /webhook  — Meta's verification challenge (hub.challenge)
      POST /webhook  — Incoming message events
    """

    def log_message(self, format, *args):  # silence default request logs
        pass

    def do_GET(self):
        """Meta webhook verification handshake."""
        parsed = urllib.parse.urlparse(self.path)
        params = dict(urllib.parse.parse_qsl(parsed.query))

        if parsed.path == "/webhook":
            mode      = params.get("hub.mode")
            token     = params.get("hub.verify_token")
            challenge = params.get("hub.challenge")

            if mode == "subscribe" and token == WA_VERIFY_TOKEN:
                logger.info("Webhook: Meta verification challenge accepted.")
                self.send_response(200)
                self.end_headers()
                self.wfile.write(challenge.encode("utf-8"))
            else:
                logger.warning(f"Webhook: verification failed. Token mismatch or wrong mode.")
                self.send_response(403)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        """Receive a WhatsApp message event from Meta."""
        length = int(self.headers.get("Content-Length", 0))
        body   = self.rfile.read(length)

        self.send_response(200)  # Always 200 immediately — Meta expects fast ack
        self.end_headers()
        self.wfile.write(b"OK")

        try:
            event = json.loads(body)
            _process_webhook_event(event)
        except Exception as exc:
            logger.error(f"Webhook POST error: {exc}", exc_info=True)


def _process_webhook_event(event: dict):
    """Parse a Meta WhatsApp webhook payload and create action files."""
    global _PROCESSED_IDS

    for entry in event.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            messages = value.get("messages", [])
            contacts = {c["wa_id"]: c.get("profile", {}).get("name", "Unknown")
                        for c in value.get("contacts", [])}

            for raw_msg in messages:
                raw_id = raw_msg.get("id", "")
                uid    = _msg_id(raw_id)
                if uid in _PROCESSED_IDS:
                    continue

                msg_type = raw_msg.get("type", "text")
                if msg_type == "text":
                    body = raw_msg.get("text", {}).get("body", "")
                elif msg_type in ("image", "document", "audio", "video", "sticker"):
                    body = f"[{msg_type.title()} received]"
                elif msg_type == "reaction":
                    body = f"[Reaction: {raw_msg.get('reaction', {}).get('emoji', '?')}]"
                else:
                    body = f"[{msg_type} message]"

                from_phone = raw_msg.get("from", "unknown")
                msg = {
                    "id":        uid,
                    "raw_id":    raw_id,
                    "from":      from_phone,
                    "name":      contacts.get(from_phone, "Unknown"),
                    "type":      msg_type,
                    "body":      body,
                    "timestamp": datetime.fromtimestamp(
                                     int(raw_msg.get("timestamp", time.time()))
                                 ).isoformat(),
                    "source":    "whatsapp_cloud_api",
                }

                fp = create_action_file(msg)
                if fp:
                    _PROCESSED_IDS.add(uid)
                    mark_as_read(raw_id)

    _save_processed(_PROCESSED_IDS)


def run_webhook_server():
    """Start the webhook HTTP server in the foreground."""
    server = HTTPServer(("0.0.0.0", WA_WEBHOOK_PORT), _WebhookHandler)
    logger.info(
        f"WhatsApp Webhook server listening on port {WA_WEBHOOK_PORT}\n"
        f"   Verify token : {WA_VERIFY_TOKEN}\n"
        f"   Callback URL : http://YOUR_PUBLIC_URL:{WA_WEBHOOK_PORT}/webhook\n"
        f"   (Use ngrok: ngrok http {WA_WEBHOOK_PORT})"
    )

    stop_event = threading.Event()

    def _signal_handler(signum, frame):
        logger.info("Shutdown signal — stopping webhook server…")
        stop_event.set()
        server.shutdown()

    signal.signal(signal.SIGINT, _signal_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _signal_handler)

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    logger.info("Webhook server started. Waiting for messages from Meta…")
    stop_event.wait()
    logger.info("WhatsApp Webhook server stopped.")


# ─────────────────────────────────────────────────────────────────────────────
# FILE-DROP LOOP
# ─────────────────────────────────────────────────────────────────────────────

def run_file_drop_loop():
    """Watch whatsapp_inbox/ folder for dropped message files."""
    logger.info(
        f"WhatsApp File-Drop Watcher | "
        f"folder={WA_INBOX_DIR} | interval={WA_CHECK_INTERVAL}s"
    )
    logger.info(f"Drop .txt or .md files into: {WA_INBOX_DIR}")

    cycle   = 0
    running = [True]

    def _shutdown(signum, frame):
        logger.info("Shutdown — stopping file-drop watcher…")
        running[0] = False

    signal.signal(signal.SIGINT, _shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _shutdown)

    while running[0]:
        global _PROCESSED_IDS
        cycle += 1
        try:
            messages = _read_file_drop_messages()
            for msg in messages:
                if msg["id"] not in _PROCESSED_IDS:
                    fp = create_action_file(msg)
                    if fp:
                        _PROCESSED_IDS.add(msg["id"])
            if messages:
                _save_processed(_PROCESSED_IDS)
                logger.info(f"[Cycle {cycle}] Processed {len(messages)} dropped file(s)")
        except Exception as exc:
            logger.error(f"[Cycle {cycle}] File-drop error: {exc}", exc_info=True)

        try:
            time.sleep(WA_CHECK_INTERVAL)
        except KeyboardInterrupt:
            break

    logger.info("File-drop watcher stopped.")


# ─────────────────────────────────────────────────────────────────────────────
# DEV / ONCE MODE
# ─────────────────────────────────────────────────────────────────────────────

def run_once_dev() -> int:
    """Simulate one batch of messages. Returns count of files created."""
    global _PROCESSED_IDS
    messages = _get_simulated_messages()
    count = 0
    for msg in messages:
        if msg["id"] not in _PROCESSED_IDS:
            fp = create_action_file(msg)
            if fp:
                _PROCESSED_IDS.add(msg["id"])
                count += 1
    _save_processed(_PROCESSED_IDS)
    return count


def run_dev_continuous():
    """Keep generating simulated messages at CHECK_INTERVAL until interrupted."""
    logger.info(
        f"WhatsApp Watcher DEV MODE | "
        f"interval={WA_CHECK_INTERVAL}s | keywords={WA_KEYWORDS}"
    )

    cycle   = 0
    running = [True]

    def _shutdown(signum, frame):
        running[0] = False

    signal.signal(signal.SIGINT, _shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _shutdown)

    while running[0]:
        cycle += 1
        logger.info(f"[Cycle {cycle}] Simulating WhatsApp messages…")
        try:
            count = run_once_dev()
            logger.info(f"[Cycle {cycle}] Created {count} action file(s)")
            if _SIM_COUNTER[0] >= len(_SIMULATED_MESSAGES):
                logger.info("All simulated messages delivered. Resetting counter.")
                _SIM_COUNTER[0] = 0
        except Exception as exc:
            logger.error(f"Dev loop error: {exc}", exc_info=True)

        try:
            time.sleep(WA_CHECK_INTERVAL)
        except KeyboardInterrupt:
            break

    logger.info("WhatsApp Watcher stopped.")


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=f"WhatsApp Business Watcher v{WATCHER_VERSION} (Gold Tier)")
    parser.add_argument("--dev",       action="store_true", help="Force DEV_MODE (simulated messages)")
    parser.add_argument("--once",      action="store_true", help="Run one check and exit")
    parser.add_argument("--file-drop", action="store_true", help="File-drop folder mode (no API needed)")
    parser.add_argument("--status",    action="store_true", help="Show configuration and exit")
    args = parser.parse_args()

    if args.dev:
        os.environ["DEV_MODE"] = "true"
        DEV_MODE = True

    if args.status:
        print(f"WhatsApp Watcher v{WATCHER_VERSION} (Gold Tier)")
        print(f"Mode           : {'DEV (simulated)' if DEV_MODE else 'LIVE'}")
        print(f"Webhook port   : {WA_WEBHOOK_PORT}")
        print(f"Verify token   : {WA_VERIFY_TOKEN}")
        print(f"Phone number ID: {'configured' if WA_PHONE_NUMBER_ID else 'not configured'}")
        print(f"Access token   : {'configured' if WA_ACCESS_TOKEN else 'not configured'}")
        print(f"Check interval : {WA_CHECK_INTERVAL}s")
        print(f"File-drop dir  : {WA_INBOX_DIR}")
        print(f"Keywords       : {WA_KEYWORDS}")
        sys.exit(0)

    elif args.once:
        if DEV_MODE:
            count = run_once_dev()
        else:
            msgs = _read_file_drop_messages()
            count = 0
            for m in msgs:
                if m["id"] not in _PROCESSED_IDS:
                    if create_action_file(m):
                        _PROCESSED_IDS.add(m["id"])
                        count += 1
            _save_processed(_PROCESSED_IDS)
        print(f"Found {count} new WhatsApp message(s)")
        sys.exit(0)

    elif getattr(args, "file_drop", False):
        run_file_drop_loop()

    elif DEV_MODE:
        run_dev_continuous()

    else:
        if not WA_PHONE_NUMBER_ID or not WA_ACCESS_TOKEN:
            logger.warning(
                "WHATSAPP_PHONE_NUMBER_ID or WHATSAPP_ACCESS_TOKEN not set.\n"
                "  → Run with --dev for simulated mode\n"
                "  → Run with --file-drop to use the local folder instead\n"
                "  → Set vars in .env and re-run for LIVE webhook mode"
            )
            logger.info("Falling back to file-drop mode.")
            run_file_drop_loop()
        else:
            run_webhook_server()
