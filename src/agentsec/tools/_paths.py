from pathlib import Path


def resolve_data_path(data_root: Path, relative_path: str) -> Path:
    root = data_root.resolve()
    requested = Path(relative_path)

    if requested.is_absolute():
        raise PermissionError("An absolute path is not permitted.")

    resolved = (root / requested).resolve()

    if not resolved.is_relative_to(root):
        raise PermissionError("Requested path is outside the lab dataset.")

    return resolved
