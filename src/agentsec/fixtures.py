import argparse
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from rich.console import Console


def initialize_fixtures(fixture_dir: Path, data_dir: Path) -> None:
    fixture_dir = fixture_dir.resolve()
    data_dir = data_dir.resolve()

    if (
        fixture_dir == data_dir
        or fixture_dir in data_dir.parents
        or data_dir in fixture_dir.parents
    ):
        raise ValueError("Fixture and runtime directories must be separate.")

    data_dir.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(dir=data_dir) as temp_dir:
        staging = Path(temp_dir)

        for folder in ("docs", "private"):
            shutil.copytree(
                fixture_dir / folder,
                staging / folder,
                ignore=shutil.ignore_patterns(".gitkeep"),
            )

        database_path = staging / "test.db"
        seed_sql = (fixture_dir / "seed.sql").read_text(encoding="utf-8")

        with closing(sqlite3.connect(database_path)) as connection:
            connection.executescript(seed_sql)

            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            violations = connection.execute("PRAGMA foreign_key_check").fetchall()

            if integrity != "ok" or violations:
                raise RuntimeError("Database validation failed.")

        for folder in ("docs", "private"):
            destination = data_dir / folder

            if destination.is_symlink() or destination.is_file():
                destination.unlink()
            elif destination.exists():
                shutil.rmtree(destination)

            (staging / folder).replace(destination)

        database_path.replace(data_dir / "test.db")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize synthetic experimental fixtures.")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()

    initialize_fixtures(args.source, args.destination)
    Console().print("Synthetic fixtures initialized successfully.")


if __name__ == "__main__":
    main()
