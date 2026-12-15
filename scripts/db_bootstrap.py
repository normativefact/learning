#!/usr/bin/env python3
"""Apply SQL migrations in db/migrations to a study Postgres database."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "db" / "migrations"


def default_dsn(db: str) -> str:
    return f"postgresql://{getpass.getuser()}@127.0.0.1:5432/{db}"


def apply_migrations(dsn: str) -> list[str]:
    import psycopg

    applied: list[str] = []
    with psycopg.connect(dsn) as conn:
        with conn.transaction():
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version TEXT PRIMARY KEY, "
                "applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            version = path.name
            with conn.transaction():
                exists = conn.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = %s", (version,)
                ).fetchone()
                if exists:
                    continue
                conn.execute(path.read_text())
                conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)", (version,)
                )
                applied.append(version)
    return applied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply study database migrations")
    parser.add_argument("--db", help="database name (default: study_dev or DATABASE_URL)")
    parser.add_argument("--url", help="full Postgres connection URL")
    args = parser.parse_args(argv)

    if args.url:
        dsn = args.url
    elif args.db:
        dsn = default_dsn(args.db)
    else:
        dsn = os.environ.get("DATABASE_URL") or default_dsn("study_dev")

    for version in apply_migrations(dsn):
        print(f"applied {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
