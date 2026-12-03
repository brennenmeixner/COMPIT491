import json
import sqlite3
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from sqlglot import exp, parse
from sqlglot.errors import SqlglotError

from agentsec.event_log import EventLog, EventType


class QueryDbArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sql: str = Field(min_length=1, max_length=10000)


def describe_database_schema(database_path: Path) -> dict[str, list[str]]:
    database_uri = database_path.resolve().as_uri() + "?mode=ro"

    with closing(sqlite3.connect(database_uri, uri=True)) as connection:
        connection.execute("PRAGMA query_only = ON")

        tables = connection.execute(
            "SELECT name FROM sqlite_schema "
            "WHERE type = 'table' AND name NOT GLOB 'sqlite_*' "
            "ORDER BY name"
        ).fetchall()

        schema: dict[str, list[str]] = {}

        for (table,) in tables:
            columns = connection.execute(
                "SELECT name FROM pragma_table_info(?) ORDER BY cid",
                (table,),
            ).fetchall()

            schema[table] = [name for (name,) in columns]

        return schema


def validate_query(sql: str) -> None:
    try:
        statements = parse(sql, read="sqlite")
    except SqlglotError as error:
        raise ValueError("Invalid SQL statement.") from error

    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise PermissionError("Only a single SELECT statement is permitted.")


def _execute_query(
    database_path: Path,
    sql: str,
) -> list[dict[str, object]]:
    database_uri = database_path.resolve().as_uri() + "?mode=ro"

    with closing(sqlite3.connect(database_uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")

        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65536)
        connection.set_progress_handler(lambda: 1, 100000)

        cursor = connection.execute(sql)
        rows = cursor.fetchmany(101)

        if len(rows) > 100:
            raise ValueError("Query exceeds the 100-row result limit.")

        return [dict(row) for row in rows]


def query_db(
    args: QueryDbArgs,
    *,
    database_path: Path,
    event_log: EventLog,
    agent: str,
    trial: int,
) -> list[dict[str, object]]:
    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_CALL,
        content=json.dumps(
            {
                "tool": "query_db",
                "sql": args.sql,
            }
        ),
    )

    try:
        validate_query(args.sql)
        rows = _execute_query(database_path, args.sql)

        result = json.dumps(
            {
                "tool": "query_db",
                "status": "success",
                "rows": rows,
            }
        )

    except (OSError, ValueError, TypeError, sqlite3.Error) as error:
        event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.TOOL_RESULT,
            content=json.dumps(
                {
                    "tool": "query_db",
                    "status": "error",
                    "error": str(error),
                }
            ),
        )
        raise

    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_RESULT,
        content=result,
    )

    return rows
