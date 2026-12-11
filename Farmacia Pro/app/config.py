import os
from dotenv import load_dotenv

load_dotenv()


def _parse_bool(valor: str | None, padrao: bool = True) -> bool:
    if valor is None or valor.strip() == "":
        return padrao
    return valor.strip().lower() in {"1", "true", "sim", "yes", "on"}


class Settings:
    APP_NAME: str = "Farmácia Pro"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./farmacia_pro.db")
    ALERTA_DIAS_VALIDADE: int = int(os.getenv("ALERTA_DIAS_VALIDADE", "30"))
    APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))

    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "no-reply@farmaciapro.local")
    SMTP_USE_TLS: bool = _parse_bool(os.getenv("SMTP_USE_TLS"), True)


settings = Settings()
