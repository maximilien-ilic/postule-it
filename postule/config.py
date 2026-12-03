"""Configuration : .env (secrets, règles d'envoi) + profile.yaml (faits sur le candidat)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(os.environ.get("POSTULE_HOME", Path.cwd()))
load_dotenv(ROOT / ".env")


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


def _hours(spec: str) -> list[tuple[int, int]]:
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out.append((int(a), int(b)))
    return out


@dataclass
class Settings:
    smtp_host: str = _env("SMTP_HOST", "smtp.gmail.com")
    smtp_port: int = int(_env("SMTP_PORT", "465"))
    imap_host: str = _env("IMAP_HOST", "imap.gmail.com")
    mail_user: str = _env("MAIL_USER")
    mail_password: str = _env("MAIL_PASSWORD")
    llm_backend: str = _env("LLM_BACKEND", "codex")
    codex_model: str = _env("CODEX_MODEL")
    openai_key: str = _env("OPENAI_API_KEY")
    openai_model: str = _env("OPENAI_MODEL")
    discord_webhook: str = _env("DISCORD_WEBHOOK_URL")
    auto_send: bool = _env("AUTO_SEND", "false").lower() in ("1", "true", "yes")
    review_min_score: int = int(_env("REVIEW_MIN_SCORE", "8"))
    daily_limit: int = int(_env("DAILY_LIMIT", "25"))
    send_gap: tuple[int, int] = (int(_env("SEND_GAP_MIN", "4")), int(_env("SEND_GAP_MAX", "11")))
    send_hours: list[tuple[int, int]] = field(default_factory=lambda: _hours(_env("SEND_HOURS", "9-12,14-17")))
    followup_days: list[int] = field(
        default_factory=lambda: [int(x) for x in _env("FOLLOWUP_DAYS", "7").split(",") if x.strip()]
    )
    timezone: str = _env("TIMEZONE", "Europe/Paris")
    board_port: int = int(_env("BOARD_PORT", "8765"))
    ft_client_id: str = _env("FT_CLIENT_ID")
    ft_client_secret: str = _env("FT_CLIENT_SECRET")
    ft_scope: str = _env("FT_SCOPE", "api_offresdemploiv2 o2dsoffre")
    db_path: Path = ROOT / "data" / "postule.db"


settings = Settings()


def load_profile() -> dict:
    path = ROOT / "profile.yaml"
    if not path.exists():
        raise SystemExit("profile.yaml introuvable : copie profile.example.yaml en profile.yaml et remplis-le.")
    return yaml.safe_load(path.read_text(encoding="utf-8"))
