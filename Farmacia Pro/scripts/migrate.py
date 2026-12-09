"""Executa as migrações Alembic até à versão mais recente.

Uso:
    python scripts/migrate.py            # upgrade head
    python scripts/migrate.py downgrade  # downgrade -1
"""
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "head"
    if target == "downgrade":
        args = ["alembic", "downgrade", "-1"]
    else:
        args = ["alembic", "upgrade", "head"]
    subprocess.run([sys.executable, "-m", *args], cwd=BASE, check=True)


if __name__ == "__main__":
    main()