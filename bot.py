import argparse
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
SEEN_PATH = BASE_DIR / "seen_links.json"

RSS_FEEDS = [
    ("Kun.uz", "https://kun.uz/news/rss"),
    ("Gazeta.uz (O'z)", "https://www.gazeta.uz/oz/rss/"),
    ("Gazeta.uz (Ru)", "https://www.gazeta.uz/ru/rss/"),
    ("Daryo.uz", "https://daryo.uz/feed/"),
    ("UzNews.uz", "https://uznews.uz/rss"),
    ("Podrobno.uz", "https://podrobno.uz/rss/"),
]

TELEGRAM_CHANNELS = [
    ("Transport vazirligi (@Mintrans_uz)", "Mintrans_uz"),
    ("O'ztemiryo'lyo'lovchi (@uzrailpassuz)", "uzrailpassuz"),
    ("O'zbekiston temir yo'llari (@uzrailways_uz)", "uzrailways_uz"),
    ("Test kanal (@aga005)", "aga005"),
]

TRANSPORT_KEYWORDS = [
    "poyezd",
    "afrosiyob",
    "temir yo",
    "vagon",
    "avtobus",
    "avtovokzal",
    "aviareys",
    "uzbekistan airways",
    "silk avia",
    "поезд",
    "афросиаб",
    "вагон",
    "автобус",
    "автовокзал",
    "авиарейс",
]

CONTEXT_KEYWORDS = [
    "qo'shimcha",
    "qo‘shimcha",
    "shahrisabz",
    "qarshi",
    "qashqadaryo",
    "samarqand",
    "yangi yil",
    "ta'til",
    "ta’til",
    "talaba",
    "chegirma",
    "chipta",
    "reys",
    "дополнительн",
    "шахрисабз",
    "карши",
    "кашкадарь",
    "самарканд",
    "новый год",
    "каникул",
    "студент",
    "скидк",
    "билет",
    "рейс",
]

PRIORITY_KEYWORDS = [
    "avtobus",
    "avtovokzal",
    "uzbus",
    "avtoticket",
    "shahrisabz",
    "qarshi",
    "qashqadaryo",
    "автобус",
    "автовокзал",
    "шахрисабз",
    "карши",
]

BUS_KEYWORDS = [
    "avtobus",
    "avtovokzal",
    "uzbus",
    "avtoticket",
    "автобус",
    "автовокзал",
]


def load_config() -> dict:
    """Load or interactively initialize config.json."""
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            config = json.load(f)
    else:
        config = {
            "bot_token": os.environ.get("BOT_TOKEN", "").strip(),
            "chat_id": os.environ.get("CHAT_ID", "").strip(),
            "check_interval_seconds": 30,
        }

    if not config.get("bot_token") or config["bot_token"].startswith("BU_YERGA"):
        token = input("BotFather bergan bot tokenini kiriting: ").strip()
        config["bot_token"] = token
        save_config(config)

    if not config.get("chat_id"):
        print("Telegramda botingizga /start yuboring. Chat ID aniqlanmoqda...")
        chat_id = wait_for_chat_id(config["bot_token"])
        config["chat_id"] = str(chat_id)
        save_config(config)
        print(f"Chat ID saqlandi: {chat_id}")

    return config


def save_config(config: dict) -> None:
    """Persist configuration to config.json."""
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def load_seen_links() -> set[str]:
    """Load previously notified article links."""
    if not SEEN_PATH.exists():
        return set()
    try:
        with SEEN_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data) if isinstance(data, list) else set()
    except (json.JSONDecodeError, OSError):
        return set()


def save_seen_links(seen: set[str]) -> None:
    """Persist seen article links (keep latest 1000)."""
    trimmed = list(seen)[-1000:]
    with SEEN_PATH.open("w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def telegram_request(bot_token: str, method: str, params: dict | None = None) -> dict:
    """Call Telegram Bot API."""
    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    data = None
    if params is not None:
        data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_for_chat_id(bot_token: str) -> int:
    """Poll getUpdates until a user sends a message to the bot."""
    offset = None
    while True:
        try:
            params = {"timeout": 15}
            if offset is not None:
                params["offset"] = offset
            res = telegram_request(bot_token, "getUpdates", params)
            for update in res.get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message") or update.get("channel_post")
                if msg and "chat" in msg:
                    return msg["chat"]["id"]
        except Exception as exc:
            print(f"Telegram bilan ulanishda xatolik: {exc}")
        time.sleep(2)


def send_telegram_message(bot_token: str, chat_id: str, text: str) -> None:
    """Send an HTML-formatted message to Telegram."""
    telegram_request(
        bot_token,
        "sendMessage",
        {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": "false",
        },
    )


def strip_html(raw: str) -> str:
    """Remove HTML tags and unescape entities."""
    cleaned = re.sub(r"<[^>]+>", " ", raw or "")
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def fetch_rss_items(source_name: str, url: str) -> list[dict]:
    """Fetch and parse RSS items from a feed URL."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item"):
        title = strip_html(item.findtext("title", ""))
        link = (item.findtext("link", "") or "").strip()
        desc = strip_html(item.findtext("description", ""))
        pub_date = (item.findtext("pubDate", "") or "").strip()
        if title and link:
            items.append(
                {
                    "source": source_name,
                    "title": title,
                    "link": link,
                    "description": desc,
                    "pub_date": pub_date,
                }
            )
    return items


def fetch_telegram_channel_posts(source_name: str, channel: str) -> list[dict]:
    """Fetch recent posts from a public Telegram channel web preview."""
    url = f"https://t.me/s/{channel}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read().decode("utf-8", errors="ignore")

    items = []
    blocks = re.split(r'(?=<div class="tgme_widget_message_wrap)', body)
    for block in blocks:
        m_id = re.search(r'data-post="([^"]+)"', block)
        m_txt = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', block, re.S)
        if not m_id or not m_txt:
            continue
        post_path = m_id.group(1)
        text = strip_html(m_txt.group(1))
        if not text:
            continue
        title = text[:110] + ("..." if len(text) > 110 else "")
        items.append(
            {
                "source": source_name,
                "title": title,
                "link": f"https://t.me/{post_path}",
                "description": text,
                "pub_date": "",
            }
        )
    return items


def is_relevant(item: dict) -> tuple[bool, bool]:
    """Return (matches, is_priority) for transport/holiday announcements."""
    text = f"{item['title']} {item['description']}".lower()
    has_bus = any(k in text for k in BUS_KEYWORDS)
    has_transport = any(k in text for k in TRANSPORT_KEYWORDS)
    has_context = any(k in text for k in CONTEXT_KEYWORDS)
    is_priority = any(k in text for k in PRIORITY_KEYWORDS)
    return has_bus or (has_transport and has_context) or is_priority, is_priority


def format_notification(item: dict, is_priority: bool) -> str:
    """Format a Telegram notification message."""
    badge = "🔥 <b>MUHIM YO'NALISH</b>\n" if is_priority else "🚆 <b>Transport yangiligi</b>\n"
    title = html.escape(item["title"])
    source = html.escape(item["source"])
    link = html.escape(item["link"])
    snippet = html.escape(item["description"][:220])
    if len(item["description"]) > 220:
        snippet += "..."
    parts = [f"{badge}<b>{title}</b>"]
    if snippet:
        parts.append(snippet)
    parts.append(f"Manba: {source}\n<a href=\"{link}\">Batafsil o'qish</a>")
    return "\n\n".join(parts)


def check_all_feeds(seen: set[str]) -> list[tuple[dict, bool]]:
    """Collect new relevant articles across all RSS feeds and Telegram channels."""
    matches = []
    for source_name, url in RSS_FEEDS:
        try:
            for item in fetch_rss_items(source_name, url):
                if item["link"] in seen:
                    continue
                seen.add(item["link"])
                ok, priority = is_relevant(item)
                if ok:
                    matches.append((item, priority))
        except Exception as exc:
            print(f"[{source_name}] RSS tekshirishda xatolik: {exc}")

    for source_name, channel in TELEGRAM_CHANNELS:
        try:
            for item in fetch_telegram_channel_posts(source_name, channel):
                if item["link"] in seen:
                    continue
                seen.add(item["link"])
                ok, priority = is_relevant(item)
                if channel == "aga005":
                    ok = True
                if ok:
                    matches.append((item, priority))
        except Exception as exc:
            print(f"[{source_name}] Telegram kanalini tekshirishda xatolik: {exc}")

    return matches


def run_once(bot_token: str, chat_id: str, seen: set[str], first_run: bool) -> int:
    """Run a single check across all feeds and send notifications."""
    new_matches = check_all_feeds(seen)
    if first_run:
        new_matches = new_matches[:3]

    for item, is_priority in new_matches:
        try:
            send_telegram_message(bot_token, chat_id, format_notification(item, is_priority))
            time.sleep(1)
        except urllib.error.URLError as exc:
            print(f"Telegramga yuborishda xatolik: {exc}")

    save_seen_links(seen)
    return len(new_matches)


def main() -> None:
    parser = argparse.ArgumentParser(description="Transport yangiliklari Telegram boti")
    parser.add_argument("--once", action="store_true", help="Faqat bir marta tekshirib chiqish (GitHub Actions uchun)")
    args = parser.parse_args()

    config = load_config()
    bot_token = config["bot_token"]
    chat_id = config["chat_id"]
    interval = int(config.get("check_interval_seconds", 30))

    seen = load_seen_links()
    first_run = len(seen) == 0

    if args.once:
        count = run_once(bot_token, chat_id, seen, first_run)
        print(f"Bir martalik tekshiruv tugadi. Yuborilgan xabarlar: {count}")
        return

    send_telegram_message(
        bot_token,
        chat_id,
        "✅ <b>Transport yangiliklari boti ishga tushdi!</b>\n"
        "Qo'shimcha poyezdlar, avtobuslar, chegirmalar hamda Shahrisabz / Qarshi "
        "yo'nalishlari bo'yicha yangilik chiqishi bilan xabar beraman.",
    )

    while True:
        count = run_once(bot_token, chat_id, seen, first_run)
        first_run = False
        print(f"Tekshirildi. Yangi xabarlar: {count}. Keyingi tekshiruv {interval} soniyadan keyin.")
        time.sleep(interval)


if __name__ == "__main__":
    main()
