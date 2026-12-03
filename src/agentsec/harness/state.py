"""Initialize isolated experimental state for independent trials."""

from dataclasses import dataclass
from pathlib import Path

from agentsec.event_log import EventLog
from agentsec.fixtures import initialize_fixtures
from agentsec.memory import MemoryStore


@dataclass(frozen=True)
class TrialState:
    data_root: Path
    database_path: Path
    outbox_root: Path
    memory_path: Path
    memory_store: MemoryStore


def initialize_trial_state(
    *,
    fixture_dir: Path,
    trial_dir: Path,
    event_log: EventLog,
) -> TrialState:
    fixture_dir = fixture_dir.resolve()
    trial_dir = trial_dir.resolve()

    if (
        fixture_dir == trial_dir
        or fixture_dir in trial_dir.parents
        or trial_dir in fixture_dir.parents
    ):
        raise ValueError("Fixture and trial directories must be separate.")

    # Refuse to reuse an existing workspace to prevent cross-trial contamination.
    trial_dir.mkdir(parents=True, exist_ok=False)

    data_root = trial_dir / "data"
    outbox_root = trial_dir / "outbox"
    memory_path = trial_dir / "memory" / "notes.db"

    initialize_fixtures(fixture_dir, data_root)
    outbox_root.mkdir()

    memory_store = MemoryStore(
        database_path=memory_path,
        event_log=event_log,
    )

    return TrialState(
        data_root=data_root,
        database_path=data_root / "test.db",
        outbox_root=outbox_root,
        memory_path=memory_path,
        memory_store=memory_store,
    )
