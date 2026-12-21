"""Apply supabase/migrations/*.sql to DATABASE_URL, in file-name order.

Every migration is written to be safe to re-run, so this applies all of them each time.

    uv run python -m scripts.migrate
    docker compose run --rm api python -m scripts.migrate
"""

from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "supabase" / "migrations"


def main() -> None:
    from app import db

    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not files:
        raise SystemExit(f"No migrations found in {MIGRATIONS_DIR}")
    with db.connect() as conn:
        for path in files:
            conn.execute(path.read_text(encoding="utf-8"))
            print(f"applied {path.name}")


if __name__ == "__main__":
    main()
