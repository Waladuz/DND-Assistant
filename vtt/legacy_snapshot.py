import base64
import hashlib
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID


class ImportFailure(Exception):
    pass


@dataclass
class SourceRow:
    ordinal: int
    rowid: int | None
    values: dict
    target: UUID | None = None
    issues: dict[str, str] = field(default_factory=dict)

    @property
    def disposition(self) -> str:
        if self.target is not None:
            return "active"
        return "exception" if "error" in self.issues.values() else "staged"


@dataclass
class Snapshot:
    sha256: str
    manifest: dict
    tables: dict[str, list[SourceRow]]


def quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def fingerprint(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def has_sidecars(path: Path) -> bool:
    return any(Path(f"{path}{ext}").exists() for ext in ("-wal", "-journal", "-shm"))


def pg_text(value: str) -> bool:
    return "\0" not in value and not any("\ud800" <= char <= "\udfff" for char in value)


def legacy_media_path(root: Path, folder: str, reference, extension: str) -> Path | None:
    if not isinstance(reference, str) or not pg_text(reference) or not reference.strip() or any(
        separator in reference for separator in ("/", "\\", ":")
    ):
        return None
    try:
        directory = (root / folder).resolve()
        path = (directory / (reference + extension)).resolve()
        if directory.is_relative_to(root) and path.is_relative_to(directory) and path.is_file():
            return path
    except (OSError, RuntimeError, ValueError):
        return None
    return None


def encode_cell(value):
    if isinstance(value, bytes):
        return {"encoding": "base64-blob", "value": base64.b64encode(value).decode("ascii")}
    if isinstance(value, float):
        return {"encoding": "real-hex", "value": value.hex()}
    if isinstance(value, str) and not pg_text(value):
        encoded = value.encode("utf-8", errors="surrogateescape")
        return {"encoding": "base64-text", "value": base64.b64encode(encoded).decode("ascii")}
    return value


def read_snapshot(path: Path) -> Snapshot:
    path = path.resolve(strict=True)
    if not path.is_file() or has_sidecars(path):
        raise ImportFailure("Erwartet wird eine abgeschlossene SQLite-Kopie ohne WAL- oder Journaldateien.")
    with path.open("rb") as source:
        header = source.read(20)
    if header.startswith(b"SQLite format 3\0") and 2 in header[18:20]:
        raise ImportFailure("Die Importkopie muss ohne WAL-Modus erstellt werden.")
    before = fingerprint(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as connection:
        connection.text_factory = lambda value: value.decode("utf-8", errors="surrogateescape")
        connection.execute("PRAGMA query_only=ON")
        connection.execute("PRAGMA trusted_schema=OFF")
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ImportFailure("SQLite meldet Inkonsistenzen. Der Snapshot wurde nicht übernommen.")
        tables = {}
        catalog = {}
        for _, name, kind, _, without_rowid, _ in connection.execute("PRAGMA main.table_list").fetchall():
            if name.startswith("sqlite_"):
                continue
            if kind == "view":
                continue
            if kind != "table":
                raise ImportFailure("Virtuelle Tabellen werden von diesem SQLite-Import nicht unterstützt.")
            reference = quote_identifier(name)
            columns = connection.execute(f"PRAGMA main.table_xinfo({reference})").fetchall()
            column_names = [info[1] for info in columns]
            rowid = next(
                (candidate for candidate in ("_rowid_", "rowid", "oid")
                 if candidate not in {column.lower() for column in column_names}), None,
            ) if not without_rowid else None
            values = ", ".join(quote_identifier(column) for column in column_names)
            if rowid:
                statement = f"SELECT {rowid}, {values} FROM {reference} ORDER BY {rowid}"
            else:
                ordering = sorted((info[5], info[1]) for info in columns if info[5])
                fields = [column for _, column in ordering] or column_names
                order_by = ", ".join(quote_identifier(column) for column in fields)
                statement = f"SELECT NULL, {values} FROM {reference} ORDER BY {order_by}"
            source_rows = [
                SourceRow(ordinal, row[0], dict(zip(column_names, row[1:], strict=True)))
                for ordinal, row in enumerate(connection.execute(statement), 1)
            ]
            tables[name] = source_rows
            catalog[name] = {"columns": columns, "rows": len(source_rows)}
        manifest = {
            "tables": catalog,
            "schema": connection.execute(
                "SELECT type, name, tbl_name, sql FROM sqlite_schema "
                "WHERE substr(name, 1, 7) <> 'sqlite_' ORDER BY type, name",
            ).fetchall(),
            "userVersion": connection.execute("PRAGMA user_version").fetchone()[0],
        }
    if has_sidecars(path) or fingerprint(path) != before:
        raise ImportFailure("Die SQLite-Kopie hat sich während des Lesens verändert.")
    return Snapshot(before, manifest, tables)
