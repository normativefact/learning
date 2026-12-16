#!/usr/bin/env python3
"""Apply SQL migrations in db/migrations to a study Postgres database."""

from __future__ import annotations

import argparse
import getpass
import hashlib
import os
import sys
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "db" / "migrations"


def default_dsn(db: str) -> str:
    return f"postgresql://{getpass.getuser()}@127.0.0.1:5432/{db}"


def apply_migrations(dsn: str, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    import psycopg

    applied: list[str] = []
    with psycopg.connect(dsn) as conn:
        with conn.transaction():
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version TEXT PRIMARY KEY, "
                "sha256 TEXT NOT NULL, "
                "applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
        for path in sorted(migrations_dir.glob("*.sql")):
            version = path.name
            sql_text = path.read_text(encoding="utf-8")
            digest = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()
            with conn.transaction():
                row = conn.execute(
                    "SELECT sha256 FROM schema_migrations WHERE version = %s",
                    (version,),
                ).fetchone()
                if row:
                    if row[0] != digest:
                        raise RuntimeError(
                            f"migration {version} checksum mismatch: "
                            f"applied {row[0][:12]} != on-disk {digest[:12]}"
                        )
                    continue
                conn.execute(sql_text)
                conn.execute(
                    "INSERT INTO schema_migrations (version, sha256) VALUES (%s, %s)",
                    (version, digest),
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
