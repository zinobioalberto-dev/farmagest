"""Backup da base de dados.

Uso:
    python scripts/backup.py

Para SQLite copia o ficheiro para backups/ com timestamp.
Para Postgres executa pg_dump (requer pg_dump no PATH).
"""
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402


def main() -> None:
    base = Path(__file__).resolve().parent.parent
    backups = base / "backups"
    backups.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    url = settings.DATABASE_URL

    if url.startswith("sqlite"):
        src = url.split("///")[-1]
        src_path = Path(src)
        if not src_path.is_absolute():
            src_path = base / src
        if not src_path.exists():
            print(f"BD não encontrada: {src_path}")
            return
        dest = backups / f"farmacia_{stamp}.db"
        shutil.copy2(src_path, dest)
        print(f"Backup SQLite: {dest}")
    elif "postgres" in url:
        dest = backups / f"farmacia_{stamp}.sql"
        subprocess.run(["pg_dump", url, "-f", str(dest)], check=True)
        print(f"Backup Postgres: {dest}")
    else:
        print(f"URL de BD não suportada: {url}")


if __name__ == "__main__":
    main()