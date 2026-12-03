"""Notifications Discord via webhook."""
import httpx

from .config import settings

COLORS = {"info": 0x5865F2, "sent": 0x3BA55D, "reply": 0xFAA61A, "interview": 0x57F287,
          "rejection": 0xED4245, "action": 0xEB459E, "error": 0x99AAB5}


def discord(title: str, description: str = "", kind: str = "info", fields: dict | None = None,
            url: str | None = None) -> None:
    if not settings.discord_webhook:
        return
    embed = {"title": title[:256], "description": description[:4000], "color": COLORS.get(kind, 0x5865F2)}
    if url:
        embed["url"] = url
    if fields:
        embed["fields"] = [{"name": k[:256], "value": str(v)[:1024] or "-", "inline": True}
                           for k, v in fields.items()]
    try:
        httpx.post(settings.discord_webhook, json={"username": "postule-it", "embeds": [embed]}, timeout=10)
    except httpx.HTTPError:
        pass  # une notif ratée ne doit jamais bloquer un envoi


def board_url(target_id: int | None = None) -> str:
    base = f"http://localhost:{settings.board_port}/"
    return f"{base}#t{target_id}" if target_id else base
