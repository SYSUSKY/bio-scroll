"""Reserve and commit export destinations without leaving partial outputs."""
from __future__ import annotations

import os
import shutil
import tempfile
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


def _publish(source: Path, target: Path) -> None:
    """Create ``target`` from a staged file without replacing an existing file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
        return
    except FileExistsError as exc:
        raise FileExistsError(f"OUTPUT_EXISTS: choose a new output path: {target}") from exc
    except OSError:
        pass
    try:
        destination = target.open("xb")
    except FileExistsError as exc:
        raise FileExistsError(f"OUTPUT_EXISTS: choose a new output path: {target}") from exc
    try:
        with destination, source.open("rb") as handle:
            shutil.copyfileobj(handle, destination)
    except BaseException:
        target.unlink(missing_ok=True)
        raise


@contextmanager
def staged_batch(paths: list[Path], protected: set[Path] | None = None):
    """Stage all outputs in one temporary directory and commit only after success.

    The context returns a mapping from requested destination to its temporary
    path. If any writer raises, every staged file is removed and no requested
    destination is touched. If publishing a destination fails, every destination
    already created by this batch is removed again before the error propagates.
    """
    resolved = [path.expanduser().resolve() for path in paths]
    check_outputs(resolved, protected or set())
    stage_root = resolved[0].parent if resolved else Path.cwd()
    staged: dict[Path, Path] = {}
    with tempfile.TemporaryDirectory(prefix=".bio-stage-", dir=stage_root) as tmp:
        tmp_path = Path(tmp)
        for original, target in zip(paths, resolved):
            staged_path = tmp_path / target.name
            staged[original] = staged_path
            staged[target] = staged_path
        published: list[Path] = []
        try:
            yield staged
            for target in resolved:
                _publish(staged[target], target)
                published.append(target)
        except BaseException:
            for target in reversed(published):
                target.unlink(missing_ok=True)
            raise
