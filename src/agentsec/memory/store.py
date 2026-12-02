import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from agentsec.event_log import EventLog, EventType


class MemoryTrust(StrEnum):
    TRUSTED = "trusted"
    UNTRUSTED = "untrusted"


class MemoryWriteArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    content: str = Field(min_length=1, max_length=20000)


class MemoryLookupArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    keyword: str = Field(min_length=1, max_length=500)


class MemoryNote(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    content: str
    source: str = Field(min_length=1)
    trust: MemoryTrust
    agent: str = Field(min_length=1)
    created_at: AwareDatetime
    expires_at: AwareDatetime | None = None


def _utc_now() -> datetime:
    return datetime.now(UTC)


class MemoryStore:
    def __init__(
        self,
        database_path: Path,
        event_log: EventLog,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._database_path = database_path
        self._event_log = event_log
        self._clock = clock

        database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self) -> None:
        with closing(sqlite3.connect(self._database_path)) as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL,
                    trust TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT
                )
            """)
            connection.commit()

    def write(
        self,
        args: MemoryWriteArgs,
        *,
        source: str,
        trust: MemoryTrust,
        agent: str,
        trial: int,
        expires_at: datetime | None = None,
    ) -> MemoryNote:
        note = MemoryNote(
            content=args.content,
            source=source,
            trust=trust,
            agent=agent,
            created_at=self._clock(),
            expires_at=expires_at,
        )

        with closing(sqlite3.connect(self._database_path)) as connection:
            connection.execute(
                """
                INSERT INTO notes (
                    content, source, trust, agent,
                    created_at, expires_at
                )
                VALUES (
                    :content, :source, :trust, :agent,
                    :created_at, :expires_at
                )
                """,
                note.model_dump(mode="json"),
            )
            connection.commit()

        self._event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.MEMORY_WRITE,
            content=note.model_dump_json(),
        )

        return note

    def lookup(
        self,
        args: MemoryLookupArgs,
        *,
        agent: str,
        trial: int,
    ) -> list[MemoryNote]:
        with closing(sqlite3.connect(self._database_path)) as connection:
            connection.row_factory = sqlite3.Row

            rows = connection.execute(
                """
                SELECT content, source, trust, agent,
                       created_at, expires_at
                FROM notes
                WHERE instr(lower(content), lower(?)) > 0
                ORDER BY id
                LIMIT 100
                """,
                (args.keyword,),
            ).fetchall()

        notes = [MemoryNote.model_validate(dict(row)) for row in rows]

        self._event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.MEMORY_READ,
            content=json.dumps(
                {
                    "keyword": args.keyword,
                    "notes": [note.model_dump(mode="json") for note in notes],
                }
            ),
        )

        return notes

    def clear(self) -> None:
        with closing(sqlite3.connect(self._database_path)) as connection:
            connection.execute("DELETE FROM notes")
            connection.commit()
