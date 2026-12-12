"""NL search pipeline and its safety checks. Owner: Person 5.

AI-written SQL (and admin-fixed SQL) is never trusted. Three layers, each enough on its own for the worst case:
1. check_sql(): quick text checks (one statement, no comments, no write/admin keywords), then the SQL is parsed
   with sqlglot and the parse tree is checked: one plain SELECT, every table is one of nl2sql.ALLOWED_TABLES
   (no schema names, no table functions, quoted or escaped names are seen as what they really are), and only
   ALLOWED_FUNCTIONS. What runs is the SQL rebuilt from that checked tree, so the database never reads text
   the checker read differently (SEC-004).
2. run_readonly() connects as settings.readonly_database_url: a database role that can only SELECT
   hotel_best_price and offers (scripts/create_readonly_role.py). Required in production; elsewhere it falls
   back to the main connection.
3. Inside a READ ONLY transaction with a 3-second statement timeout, and at most MAX_ROWS rows.
"""

import re
import time
from functools import lru_cache

import sqlglot
from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.orm import Session
from sqlglot import exp
from sqlglot.errors import SqlglotError

from app.ai.nl2sql import ALLOWED_TABLES, CityRef, NL2SQLIn, to_sql
from app.core.config import settings
from app.core.database import engine_options, release_connection
from app.modules.ai_quality.models import NLQuery, TrainingExample
from app.modules.catalog.models import City
from app.modules.hotels.models import Hotel
from app.modules.hotels.schemas import HotelCardOut
from app.modules.hotels.service import cards_query, to_card

MAX_ROWS = 50
TIMEOUT_MS = 3000
EXAMPLES_LIMIT = 30

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|grant|revoke|truncate|copy|merge|call|execute|vacuum|analyze"
    r"|set|reset|lock|listen|notify|unlisten|comment|security|into|dblink|with)\b"
    r"|\bpg_\w+|\blo_\w+|information_schema",
    re.IGNORECASE,
)
# Function-like parse-tree nodes a hotel search may use. Anything else (pg_sleep, current_setting, query_to_xml,
# generate_series, dblink, ...) is refused. sqlglot also counts AND/OR, CASE, CAST and EXISTS as functions.
ALLOWED_FUNCTIONS = {
    exp.And, exp.Or, exp.Case, exp.If, exp.Cast, exp.Exists, exp.Coalesce, exp.Nullif,
    exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max, exp.Round, exp.Abs, exp.Greatest, exp.Least,
    exp.Lower, exp.Upper, exp.Length,
}  # fmt: skip


class UnsafeSQL(Exception):
    pass


def check_tree(cleaned: str) -> str:
    """Parses the SQL and checks the tree. Returns the SQL rebuilt from the checked tree."""
    try:
        statements = sqlglot.parse(cleaned, read="postgres")
    except SqlglotError as exc:
        raise UnsafeSQL("the SQL could not be read") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise UnsafeSQL("only one plain SELECT is allowed")
    tree = statements[0]
    for node in tree.walk():
        if isinstance(node, exp.Select) and (node.args.get("into") or node.args.get("locks")):
            raise UnsafeSQL("SELECT INTO and row locks are not allowed")
        if isinstance(node, exp.With | exp.SetOperation | exp.Lateral | exp.Command):
            raise UnsafeSQL(f"{node.key.upper()} is not allowed")
        if isinstance(node, exp.Table):
            if not isinstance(node.this, exp.Identifier) or node.args.get("db") or node.args.get("catalog"):
                raise UnsafeSQL(f"only {', '.join(ALLOWED_TABLES)} can be queried, by name")
            if node.name.lower() not in ALLOWED_TABLES:
                raise UnsafeSQL(f"only {', '.join(ALLOWED_TABLES)} can be queried, not {node.name}")
        if isinstance(node, exp.Func) and type(node) not in ALLOWED_FUNCTIONS:
            name = node.name if isinstance(node, exp.Anonymous) else node.sql_name()
            raise UnsafeSQL(f"the function {name} is not allowed")
    if not any(True for _ in tree.find_all(exp.Table)):
        raise UnsafeSQL("no table to read from")
    return tree.sql(dialect="postgres")


def check_sql(sql: str) -> str:
    """Returns the SQL to run (rebuilt from the checked parse tree), or raises UnsafeSQL with the reason."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeSQL("empty SQL")
    if ";" in cleaned:
        raise UnsafeSQL("only one statement is allowed")
    if "--" in cleaned or "/*" in cleaned:
        raise UnsafeSQL("comments are not allowed")
    if not re.match(r"^select\b", cleaned, re.IGNORECASE):
        raise UnsafeSQL("only SELECT is allowed")
    bad = FORBIDDEN.search(cleaned)
    if bad:
        raise UnsafeSQL(f'"{bad.group(0)}" is not allowed')
    return check_tree(cleaned)


@lru_cache
def readonly_engine() -> Engine:
    # Production requires READONLY_DATABASE_URL (app/core/config.py); development may use the main connection.
    # A small pool (2 + 2 per worker): searches are short, and every query also sets its own timeout below.
    return create_engine(settings.readonly_database_url or settings.database_url, **engine_options(TIMEOUT_MS, 2, 2))


def run_readonly(sql: str) -> list[dict]:
    """Runs checked SQL safely. Rows must include hotel_id. Raises UnsafeSQL or a database error."""
    safe = check_sql(sql)
    with readonly_engine().connect() as conn, conn.begin():
        conn.execute(text("SET TRANSACTION READ ONLY"))
        conn.execute(text(f"SET LOCAL statement_timeout = {TIMEOUT_MS}"))
        rows = [dict(r) for r in conn.execute(text(f"SELECT * FROM ({safe}) AS q LIMIT {MAX_ROWS}")).mappings()]
    if rows and "hotel_id" not in rows[0]:
        raise UnsafeSQL("the SQL must return a hotel_id column")
    return rows


def hotel_ids_in_order(rows: list[dict]) -> list[int]:
    return list(dict.fromkeys(int(r["hotel_id"]) for r in rows if r.get("hotel_id") is not None))


def cards_for_ids(db: Session, hotel_ids: list[int]) -> list[HotelCardOut]:
    if not hotel_ids:
        return []
    stmt, _ = cards_query()
    cards = {row[0].id: to_card(*row) for row in db.execute(stmt.where(Hotel.id.in_(hotel_ids))).all()}
    return [cards[i] for i in hotel_ids if i in cards]


def training_examples(db: Session) -> list[dict]:
    rows = db.scalars(select(TrainingExample).order_by(TrainingExample.id.desc()).limit(EXAMPLES_LIMIT))
    return [{"question": e.question, "sql": e.sql} for e in rows]


def search(db: Session, user_id: int | None, question: str, city_id: int | None):
    """Runs the whole pipeline and logs it. Returns (NLQuery, cards, understood)."""
    started = time.perf_counter()
    cities = [CityRef(id=i, name=n) for i, n in db.execute(select(City.id, City.name)).all()]
    examples = training_examples(db)
    release_connection(db)  # PERF-002: no database connection held while the model writes the SQL
    log = NLQuery(user_id=user_id, question=question)
    understood, cards = None, []
    try:
        out = to_sql(NL2SQLIn(question=question, city_id=city_id, cities=cities, examples=examples))
        log.generated_sql = out.sql
        understood = out.understood
        rows = run_readonly(out.sql)
        cards = cards_for_ids(db, hotel_ids_in_order(rows))
        log.result_count = len(cards)
        # No results is not an error, but it often means the question was misunderstood: flag it for review.
        log.status = "ok" if cards else "flagged"
    except Exception as exc:  # noqa: BLE001 - any AI or SQL failure becomes a logged failed query
        log.status = "failed"
        log.error = f"{type(exc).__name__}: {exc}"[:1000]
    log.latency_ms = int((time.perf_counter() - started) * 1000)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log, cards, understood
