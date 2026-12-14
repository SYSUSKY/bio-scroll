"""Read-only project snapshots shared by list, search, doctor, and reports."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from bio_scroll.core.frontmatter import parse_frontmatter
from bio_scroll.records.lifecycle import history_entries
from bio_scroll.records.transactions import TransactionIndex, build_transaction_index

PLAN_TYPES = {"experiment-plan", "plan"}
BODY_POLICIES = {"metadata", "text", "bytes"}


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _title_from_text(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip().split("——", 1)[-1].strip()
    return ""


@dataclass
class RecordSnapshot:
    """Lazily cached metadata and optional body for one live record."""

    snapshot: ProjectSnapshot
    path: Path
    fm: dict[str, str]
    relative_path: str
    _text: str | None = None
    _raw_bytes: bytes | None = None
    _title: str | None = None
    _history_entries: list[dict[str, str]] | None = None

    def __iter__(self):
        """Keep the old ``(path, front_matter)`` tuple call shape working."""
        yield self.path
        yield self.fm

    def text(self) -> str:
        if self._text is None:
            self._text = self.path.read_text(encoding="utf-8-sig")
            self.snapshot.text_reads += 1
        else:
            self.snapshot.cache_hits += 1
        return self._text

    def raw_bytes(self) -> bytes:
        if self._raw_bytes is None:
            self._raw_bytes = self.path.read_bytes()
            self.snapshot.bytes_reads += 1
        else:
            self.snapshot.cache_hits += 1
        return self._raw_bytes

    def title(self) -> str:
        if self._title is None:
            self._title = _title_from_text(self.text())
        return self._title

    def history_entries(self) -> list[dict[str, str]]:
        if self._history_entries is None:
            try:
                self._history_entries = list(history_entries(self.path))
            except (OSError, ValueError):
                self._history_entries = []
        return self._history_entries

    def history_count(self) -> int:
        return sum(
            entry.get("state", "committed") == "committed"
            for entry in self.history_entries()
        )


@dataclass
class ProjectSnapshot:
    """A single read-only discovery pass reused by one CLI command."""

    root: Path
    records: list[RecordSnapshot]
    files_scanned: int
    files_failed: int
    scan_complete: bool
    errors: list[dict[str, str]]
    text_reads: int = 0
    bytes_reads: int = 0
    cache_hits: int = 0
    transaction_index_builds: int = 0
    transaction_manifest_reads: int = 0
    history_dir_walks: int = 0

    _versions: dict[Path, dict[str, list[tuple[str, str]]]] = field(default_factory=dict, init=False, repr=False)
    _txn_indexes: dict[Path, TransactionIndex] = field(default_factory=dict, init=False, repr=False)

    @cached_property
    def records_by_id(self) -> dict[str, list[RecordSnapshot]]:
        """Retain every path for ambiguous IDs. Never silently pick a winner."""
        grouped: dict[str, list[RecordSnapshot]] = {}
        for record in self.records:
            rid = (record.fm.get("record_id") or "").strip()
            if rid:
                grouped.setdefault(rid, []).append(record)
        return grouped

    @cached_property
    def _by_path(self) -> dict[Path, RecordSnapshot]:
        return {record.path: record for record in self.records}

    def record_by_id(self, record_id: str) -> RecordSnapshot | None:
        matches = self.records_by_id.get(record_id, [])
        return matches[0] if len(matches) == 1 else None

    def record_by_path(self, path: Path) -> RecordSnapshot | None:
        return self._by_path.get(path.expanduser().resolve())

    def transaction_index(self, project: Path) -> TransactionIndex:
        """Build the transaction index once per project, scoped to this scan."""
        project = project.expanduser().resolve()
        index = self._txn_indexes.get(project)
        if index is None:
            index = build_transaction_index(project)
            self._txn_indexes[project] = index
            self.transaction_index_builds += 1
            self.transaction_manifest_reads += index.manifest_reads
            self.history_dir_walks += index.history_walks
        return index

    def transaction_versions(self, project: Path, relative: str) -> list[tuple[str, str]]:
        """Build the transaction lookup once per project, scoped to this scan."""
        if project not in self._versions:
            self._versions[project] = self.transaction_index(project).committed
        return self._versions[project].get(relative, [])

    def discovery_dict(self) -> dict[str, object]:
        """Return the historical discovery payload, with compatible record tuples."""
        return {
            "root": self.root,
            "records": self.records,
            "files_scanned": self.files_scanned,
            "files_failed": self.files_failed,
            "scan_complete": self.scan_complete,
            "errors": self.errors,
        }


def load_snapshot(
    directory: Path,
    *,
    body_policy: str = "metadata",
) -> ProjectSnapshot:
    """Discover records once and cache parsed metadata on demand."""
    if body_policy not in BODY_POLICIES:
        raise ValueError(f"Unknown body policy: {body_policy}")

    root = Path(directory).expanduser().resolve()
    records: list[RecordSnapshot] = []
    errors: list[dict[str, str]] = []
    files_scanned = 0
    raw_reads = 0

    for path in sorted(root.rglob("*.md")):
        path = path.resolve()
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        files_scanned += 1
        try:
            raw = path.read_bytes()
            raw_reads += 1
            text = raw.decode("utf-8-sig")
            fm, _ = parse_frontmatter(text)
        except (OSError, UnicodeError) as exc:
            errors.append(
                {
                    "code": "RECORD_FILE_UNREADABLE",
                    "location": _relative(root, path),
                    "message": str(exc),
                }
            )
            continue

        if str(fm.get("doc_type", "")).strip().lower() in PLAN_TYPES:
            continue
        if "record_id" in fm or "experiment_type" in fm:
            record = RecordSnapshot(
                snapshot=None,  # type: ignore[arg-type]
                path=path,
                fm=dict(fm),
                relative_path=_relative(root, path),
            )
            if body_policy == "metadata":
                record._title = _title_from_text(text)
            else:
                record._text = text
                if body_policy == "bytes":
                    record._raw_bytes = raw
            records.append(record)

    snapshot = ProjectSnapshot(
        root=root,
        records=records,
        files_scanned=files_scanned,
        files_failed=len(errors),
        scan_complete=not errors,
        errors=errors,
        bytes_reads=raw_reads,
    )
    for record in records:
        record.snapshot = snapshot
    return snapshot
