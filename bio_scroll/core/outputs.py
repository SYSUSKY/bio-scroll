"""Reserve new export destinations without ever truncating an existing file."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path


def check_outputs(paths: list[Path], protected: set[Path]) -> None:
    """Check the whole batch before creating the first output."""
    reserved = {p.resolve() for p in protected}
    for path in paths:
        resolved = path.resolve()
        if resolved in reserved:
            raise ValueError(f"OUTPUT_CONFLICT: reserved input or duplicate output: {path}")
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"OUTPUT_EXISTS: choose a new output path: {path}")
        reserved.add(resolved)


@contextmanager
def new_output(path: Path, *, binary: bool = False, encoding: str = "utf-8-sig"):
    """Use exclusive creation even if another writer races the preflight."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("xb") if binary else path.open("x", encoding=encoding, newline="")
    try:
        with handle:
            yield handle
    except BaseException:
        path.unlink(missing_ok=True)
        raise
