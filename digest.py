import html
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

# Sustituye PEGAR_CHANNEL_ID por el ID de cada canal (empieza por "UC").
CHANNELS = [
    ("Dot CSV", "PEGAR_CHANNEL_ID"),
    ("Jon Hernández", "PEGAR_CHANNEL_ID"),
    ("Xavier Mitjana", "PEGAR_CHANNEL_ID"),
    ("Joaquín Ruiz: IA para Desarrolladores", "PEGAR_CHANNEL_ID"),
    ("Alejavi Rivera", "PEGAR_CHANNEL_ID"),
    ("Migue Baena IA", "PEGAR_CHANNEL_ID"),
]

MAX_ITEMS = 5
HOURS_BACK = 24
ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "media": "http://search.yahoo.com/mrss/",
}


def fetch_channel_items(name: str, channel_id: str, cutoff: datetime) -> list[dict]:
    if not channel_id.startswith("UC"):
        return []
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        root = ET.fromstring(resp.read())

    results = []
    for entry in root.findall("atom:entry", ATOM_NS):
        published_el = entry.find("atom:published", ATOM_NS)
        title_el = entry.find("atom:title", ATOM_NS)
        link_el = entry.find("atom:link[@rel='alternate']", ATOM_NS)
        if link_el is None:
            link_el = entry.find("atom:link", ATOM_NS)
        if published_el is None or not published_el.text or title_el is None or not title_el.text or link_el is None:
            continue

        pub_dt = datetime.fromisoformat(published_el.text.replace("Z", "+00:00"))
        if pub_dt < cutoff:
            continue

        desc_el = entry.find("media:group/media:description", ATOM_NS)
        snippet = ""
        if desc_el is not None and desc_el.text:
            clean_line = " ".join(desc_el.text.strip().split())
            snippet = clean_line[:120] + ("…" if len(clean_line) > 120 else "")

        results.append({
            "channel": name,
            "title": title_el.text.strip(),
            "url": link_el.attrib.get("href", ""),
            "published": pub_dt,
            "snippet": snippet,
        })
    return results


def send_telegram(text: str) -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def main() -> None:
    configured = sum(1 for _, cid in CHANNELS if cid.startswith("UC"))
    if configured == 0:
        send_telegram(
            "<b>Conexión verificada.</b> Falta pegar al menos un channel_id (empieza por UC) en digest.py."
        )
        return

    cutoff = datetime.now(timezone.utc) - timedelta(hours=HOURS_BACK)
    items: list[dict] = []
    errors: list[str] = []

    for name, channel_id in CHANNELS:
        try:
            items.extend(fetch_channel_items(name, channel_id, cutoff))
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    items.sort(key=lambda x: x["published"], reverse=True)
    items = items[:MAX_ITEMS]

    if not items and not errors:
        return

    lines = ["<b>Resumen IA · últimas 24 h</b>"]
    for item in items:
        title = html.escape(item["title"], quote=False)
        url = html.escape(item["url"], quote=True)
        channel = html.escape(item["channel"], quote=False)
        lines.append(f'\n• <b>{channel}</b>: <a href="{url}">{title}</a>')
        if item["snippet"]:
            lines.append(f"  {html.escape(item['snippet'], quote=False)}")

    if not items:
        lines.append("\nSin vídeos nuevos en las últimas 24 h.")

    if errors:
        lines.append("\n<i>Avisos de lectura:</i> " + html.escape(" | ".join(errors), quote=False))

    send_telegram("\n".join(lines))


if __name__ == "__main__":
    main()
