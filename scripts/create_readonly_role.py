"""Create or update the database user that AI-written hotel-search SQL runs as (SEC-004).

    READONLY_ROLE_PASSWORD=... python -m scripts.create_readonly_role [--role egyptora_ai_readonly]

Then set READONLY_DATABASE_URL=postgresql+psycopg://<role>:<password>@<host>:<port>/<database> (required in
production). The command connects with DATABASE_URL, which must be allowed to create roles: the database owner
in the Docker setup, the master user on RDS.

The role can sign in and SELECT hotel_best_price and offers, nothing else. Its transactions are read-only and
each statement stops after 3 seconds. It is safe to run again (it resets the password and the grants), and it
must be run again after a migration that recreates hotel_best_price, because a recreated view loses its grants.
"""

import argparse
import os
import sys

from psycopg import sql
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.ai.nl2sql import ALLOWED_TABLES
from app.core.database import engine

DEFAULT_ROLE = "egyptora_ai_readonly"
MIN_PASSWORD_LENGTH = 16
STATEMENT_TIMEOUT = "3s"


class RoleRefused(Exception):
    """The role can't be created as asked; the message says why."""


def apply_readonly_role(conn: Connection, role: str, password: str) -> None:
    """Creates or resets the role on the connection's database. The caller commits."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise RoleRefused(f"the password must be at least {MIN_PASSWORD_LENGTH} characters")
    driver = conn.connection.driver_connection

    def run(statement: sql.Composable) -> None:
        conn.exec_driver_sql(statement.as_string(driver))

    who = sql.Identifier(role)
    existing = conn.execute(
        text("SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls FROM pg_roles WHERE rolname = :role"),
        {"role": role},
    ).first()
    if existing and existing[0]:
        raise RoleRefused(
            f"{role} already exists with extra powers (superuser, create role/database); pick another name"
        )
    verb = "ALTER" if existing else "CREATE"
    run(sql.SQL(verb + " ROLE {} WITH LOGIN NOINHERIT PASSWORD {}").format(who, sql.Literal(password)))
    run(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(who))
    run(sql.SQL("ALTER ROLE {} SET statement_timeout = {}").format(who, sql.Literal(STATEMENT_TIMEOUT)))
    # start from nothing, then grant exactly what hotel search needs
    run(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(who))
    run(sql.SQL("REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {}").format(who))
    database = conn.scalar(text("SELECT current_database()"))
    run(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(database), who))
    run(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(who))
    run(sql.SQL("GRANT SELECT ON {} TO {}").format(sql.SQL(", ").join(sql.Identifier(t) for t in ALLOWED_TABLES), who))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.create_readonly_role", description=__doc__.split("\n")[0])
    parser.add_argument("--role", default=DEFAULT_ROLE, help=f"role name (default {DEFAULT_ROLE})")
    role = parser.parse_args(argv).role
    password = os.environ.get("READONLY_ROLE_PASSWORD", "")
    try:
        with engine.connect() as conn:
            apply_readonly_role(conn, role, password)
            conn.commit()
    except RoleRefused as exc:
        sys.exit(f"role not changed: {exc}")
    print(f"role ready: {role} can read {', '.join(ALLOWED_TABLES)} only; now set READONLY_DATABASE_URL")


if __name__ == "__main__":
    main()
