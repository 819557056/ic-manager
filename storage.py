from __future__ import annotations

"""Small SQLite persistence layer used by the web workbench.

The application is intentionally dependency free.  This module keeps the
database access narrow and defensive so the existing JSON files remain valid
as migration inputs and as a manual recovery copy.
"""

import json
import base64
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

SCHEMA_VERSION = 2
TASK_LEASE_SECONDS = 300

# Task states are persisted and exposed through the API, so keep the state
# machine in one place instead of relying on each caller to enforce it.
_TASK_TERMINAL_STATES = {"success", "failed", "needs_action"}
_TASK_ALLOWED_TRANSITIONS = {
    "queued": {"queued", "running", "failed", "needs_action"},
    "running": {"running", "success", "failed", "needs_action", "retry_wait"},
    "retry_wait": {"retry_wait", "running", "failed", "needs_action"},
    "success": {"success"},
    "failed": {"failed"},
    "needs_action": {"needs_action"},
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _lease_expiry(now: str) -> str:
    current = datetime.fromisoformat(now.replace("Z", "+00:00"))
    return (current + timedelta(seconds=TASK_LEASE_SECONDS)).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def normalize_account_id(account_id: Any) -> str:
    """Return the stable storage key used for an account."""
    value = str(account_id or "").strip()
    return value or "default"


class SQLiteStore:
    """Thread-safe, short-lived SQLite connections around the app schema."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @classmethod
    def for_state_dir(cls, state_dir: str | Path, explicit_path: str | Path | None = None) -> "SQLiteStore":
        if explicit_path:
            return cls(explicit_path)
        state = Path(state_dir)
        # A conventional ``state`` directory belongs beside ``data``.  When a
        # deployment passes ``/data/state`` the database stays in ``/data``.
        root = state.parent if state.name.lower() == "state" else state
        database_dir = root if root.name.lower() == "data" else root / "data"
        return cls(database_dir / "hme.sqlite3")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        try:
            connection.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass
        return connection

    @contextmanager
    def _connection(self):
        """Open, commit/rollback, and always close one SQLite connection."""
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._lock, self._connection() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER NOT NULL,
                    applied_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id TEXT PRIMARY KEY,
                    account_name TEXT,
                    host TEXT,
                    dsid TEXT,
                    region TEXT,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS aliases (
                    anonymous_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    hme TEXT,
                    label TEXT,
                    note TEXT,
                    forward_to_email TEXT,
                    is_active INTEGER,
                    origin TEXT,
                    create_timestamp TEXT,
                    last_received_at TEXT,
                    last_synced_at TEXT,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(account_id, anonymous_id),
                    FOREIGN KEY(account_id) REFERENCES accounts(account_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS session_status (
                    account_id TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(account_id) REFERENCES accounts(account_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS auto_refresh_configs (
                    account_id TEXT PRIMARY KEY,
                    config_json TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(account_id) REFERENCES accounts(account_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    account_id TEXT,
                    task_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    idempotency_key TEXT,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    error_code TEXT,
                    error_message TEXT,
                    next_action_at TEXT,
                    started_at TEXT,
                    finished_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL DEFAULT '{}',
                    result_json TEXT,
                    claim_token TEXT,
                    lease_expires_at TEXT,
                    FOREIGN KEY(account_id) REFERENCES accounts(account_id) ON DELETE SET NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_idempotency
                    ON tasks(account_id, task_type, idempotency_key)
                    WHERE idempotency_key IS NOT NULL;
                CREATE INDEX IF NOT EXISTS idx_tasks_status_created ON tasks(status, created_at);
                CREATE TABLE IF NOT EXISTS task_items (
                    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    item_key TEXT,
                    status TEXT NOT NULL,
                    error_code TEXT,
                    error_message TEXT,
                    result_json TEXT,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS mail_cache (
                    cache_key TEXT PRIMARY KEY,
                    account_id TEXT,
                    folder_guid TEXT,
                    cursor TEXT,
                    payload_json TEXT NOT NULL,
                    expires_at TEXT,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(account_id) REFERENCES accounts(account_id) ON DELETE SET NULL
                );
                """
            )
            task_info = db.execute("PRAGMA table_info(tasks)").fetchall()
            task_columns = {str(row[1]) for row in task_info}
            if "claim_token" not in task_columns:
                db.execute("ALTER TABLE tasks ADD COLUMN claim_token TEXT")
            if "lease_expires_at" not in task_columns:
                db.execute("ALTER TABLE tasks ADD COLUMN lease_expires_at TEXT")
            # Older builds used ``anonymous_id`` as the sole primary key.  Keep
            # existing data while upgrading to the account-scoped key so two
            # accounts may legitimately contain the same Apple alias id.
            alias_info = db.execute("PRAGMA table_info(aliases)").fetchall()
            alias_columns = {str(row[1]) for row in alias_info}
            pk_columns = [str(row[1]) for row in alias_info if int(row[5] or 0) > 0]
            if pk_columns != ["account_id", "anonymous_id"]:
                db.execute("ALTER TABLE aliases RENAME TO aliases_legacy")
                # Index names from the legacy table can otherwise prevent the
                # indexes below from being created on the replacement table.
                for index_row in db.execute("PRAGMA index_list('aliases_legacy')").fetchall():
                    index_name = str(index_row[1])
                    if not index_name.startswith("sqlite_autoindex_"):
                        db.execute(f' DROP INDEX IF EXISTS "{index_name.replace(chr(34), chr(34) * 2)}"')
                db.execute(
                    """CREATE TABLE aliases (
                        anonymous_id TEXT NOT NULL,
                        account_id TEXT NOT NULL,
                        hme TEXT,
                        label TEXT,
                        note TEXT,
                        forward_to_email TEXT,
                        is_active INTEGER,
                        origin TEXT,
                        create_timestamp TEXT,
                        last_received_at TEXT,
                        last_synced_at TEXT,
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY(account_id, anonymous_id),
                        FOREIGN KEY(account_id) REFERENCES accounts(account_id) ON DELETE CASCADE
                    )"""
                )
                legacy_rows = db.execute("SELECT * FROM aliases_legacy").fetchall()
                for legacy in legacy_rows:
                    legacy_keys = set(legacy.keys())

                    def legacy_value(*names: str, default: Any = None) -> Any:
                        for name in names:
                            if name in legacy_keys:
                                return legacy[name]
                        return default

                    legacy_account = normalize_account_id(legacy_value("account_id", "accountId", default="default"))
                    legacy_created = legacy_value("created_at", "createdAt", default=utc_now()) or utc_now()
                    legacy_updated = legacy_value("updated_at", "updatedAt", default=legacy_created) or legacy_created
                    legacy_anonymous_id = str(
                        legacy_value("anonymous_id", "anonymousId", "id", "hme", default="") or ""
                    ).strip()
                    if not legacy_anonymous_id:
                        continue
                    legacy_hme = legacy_value("hme", "email", "address", default=None)
                    legacy_payload = legacy_value("payload_json", "payload", default=None)
                    if isinstance(legacy_payload, str):
                        try:
                            json.loads(legacy_payload)
                        except json.JSONDecodeError:
                            legacy_payload = None
                    if not legacy_payload:
                        payload = {
                            key: legacy_value(key)
                            for key in (
                                "anonymousId", "anonymous_id", "hme", "label", "note",
                                "forwardToEmail", "forward_to_email", "isActive", "is_active",
                                "origin", "createTimestamp", "createdAt", "lastReceivedAt",
                                "last_received_at", "lastSyncedAt", "last_synced_at",
                            )
                            if key in legacy_keys and legacy_value(key) is not None
                        }
                        legacy_payload = _json(payload)
                    elif not isinstance(legacy_payload, str):
                        legacy_payload = _json(legacy_payload)
                    db.execute(
                        """INSERT OR REPLACE INTO accounts(account_id, account_name, created_at, updated_at)
                           VALUES (?, ?, ?, ?)""",
                        (legacy_account, legacy_account, legacy_created, legacy_updated),
                    )
                    db.execute(
                        """INSERT OR REPLACE INTO aliases(
                            anonymous_id, account_id, hme, label, note, forward_to_email,
                            is_active, origin, create_timestamp, last_received_at, last_synced_at,
                            payload_json, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            legacy_anonymous_id,
                            legacy_account,
                            legacy_hme,
                            legacy_value("label", "name"),
                            legacy_value("note"),
                            legacy_value("forward_to_email", "forwardToEmail"),
                            1 if legacy_value("is_active", "isActive", default=True) else 0,
                            legacy_value("origin"),
                            legacy_value("create_timestamp", "createTimestamp", "created_at", "createdAt"),
                            legacy_value("last_received_at", "lastReceivedAt"),
                            legacy_value("last_synced_at", "lastSyncedAt"),
                            legacy_payload,
                            legacy_created,
                            legacy_updated,
                        ),
                    )
                db.execute("DROP TABLE aliases_legacy")

            # Create these only after any legacy table has been replaced. This
            # keeps startup compatible with old schemas that had no account_id.
            db.execute("CREATE INDEX IF NOT EXISTS idx_aliases_account_active ON aliases(account_id, is_active)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_aliases_hme ON aliases(hme)")

            row = db.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1").fetchone()
            if row is None:
                db.execute("INSERT INTO schema_version(version, applied_at) VALUES (?, ?)", (SCHEMA_VERSION, utc_now()))
            elif int(row["version"]) < SCHEMA_VERSION:
                db.execute("INSERT INTO schema_version(version, applied_at) VALUES (?, ?)", (SCHEMA_VERSION, utc_now()))

    def ensure_account(self, account_id: str, metadata: Mapping[str, Any] | None = None) -> str:
        account_id = normalize_account_id(account_id)
        metadata = dict(metadata or {})
        now = utc_now()
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO accounts(account_id, account_name, host, dsid, region, metadata_json, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(account_id) DO UPDATE SET account_name=excluded.account_name,
                   host=excluded.host, dsid=excluded.dsid, region=excluded.region,
                   metadata_json=excluded.metadata_json, updated_at=excluded.updated_at""",
                (
                    account_id,
                    metadata.get("account_name") or metadata.get("accountName") or account_id,
                    metadata.get("host"),
                    metadata.get("dsid"),
                    metadata.get("region"),
                    _json(metadata),
                    now,
                    now,
                ),
            )
        return account_id

    def save_aliases(self, aliases: Iterable[Mapping[str, Any]], account_id: str = "default") -> int:
        account_id = self.ensure_account(account_id)
        now = utc_now()
        count = 0
        with self._lock, self._connection() as db:
            for alias in aliases:
                item = dict(alias)
                anonymous_id = str(item.get("anonymousId") or item.get("anonymous_id") or item.get("hme") or "")
                if not anonymous_id:
                    continue
                existing = db.execute(
                    "SELECT is_active FROM aliases WHERE account_id = ? AND anonymous_id = ?",
                    (account_id, anonymous_id),
                ).fetchone()
                if "isActive" in item:
                    active_value = item["isActive"]
                elif "is_active" in item:
                    active_value = item["is_active"]
                else:
                    active_value = existing["is_active"] if existing is not None and existing["is_active"] is not None else True
                # A local disable is authoritative. A later upstream cache
                # sync must not silently re-enable the alias. Explicit enable
                # and disable actions update this flag separately.
                if existing is not None and existing["is_active"] == 0:
                    active_value = False
                db.execute(
                    """INSERT INTO aliases(anonymous_id, account_id, hme, label, note, forward_to_email,
                       is_active, origin, create_timestamp, last_received_at, last_synced_at, payload_json,
                       created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(account_id, anonymous_id) DO UPDATE SET
                       hme=excluded.hme, label=excluded.label, note=excluded.note,
                       forward_to_email=excluded.forward_to_email, is_active=excluded.is_active,
                       origin=excluded.origin, create_timestamp=excluded.create_timestamp,
                       last_received_at=COALESCE(excluded.last_received_at, aliases.last_received_at),
                       last_synced_at=excluded.last_synced_at, payload_json=excluded.payload_json,
                       updated_at=excluded.updated_at""",
                    (
                        anonymous_id,
                        account_id,
                        item.get("hme"),
                        item.get("label") or item.get("name"),
                        item.get("note"),
                        item.get("forwardToEmail") or item.get("forward_to_email"),
                        1 if active_value else 0,
                        item.get("origin"),
                        item.get("createTimestamp") or item.get("createdAt"),
                        item.get("lastReceivedAt"),
                        now,
                        _json(item),
                        now,
                        now,
                    ),
                )
                count += 1
        return count

    def list_aliases(
        self,
        *,
        account_id: str | None = "default",
        search: str | None = None,
        status: str | None = None,
        sort: str = "created",
        descending: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        limit = max(1, min(int(limit), 100))
        offset = max(0, int(offset))
        where: list[str] = []
        values: list[Any] = []
        account_id = normalize_account_id(account_id)
        where.append("account_id = ?")
        values.append(account_id)
        if search:
            where.append("(hme LIKE ? OR label LIKE ? OR note LIKE ?)")
            needle = f"%{search}%"
            values.extend([needle, needle, needle])
        if status in {"active", "enabled"}:
            where.append("is_active = 1")
        elif status in {"inactive", "disabled"}:
            where.append("is_active = 0")
        order_map = {
            "created": "COALESCE(create_timestamp, created_at)",
            "createdAt": "COALESCE(create_timestamp, created_at)",
            "lastReceived": "last_received_at",
            "updated": "updated_at",
            "address": "hme",
        }
        order = order_map.get(sort, order_map["created"])
        order += " DESC" if descending else " ASC"
        predicate = " WHERE " + " AND ".join(where) if where else ""
        with self._lock, self._connection() as db:
            total = int(db.execute(f"SELECT COUNT(*) AS c FROM aliases{predicate}", values).fetchone()["c"])
            rows = db.execute(
                f"SELECT payload_json, anonymous_id, hme, label, note, is_active, last_received_at, last_synced_at "
                f"FROM aliases{predicate} ORDER BY {order}, anonymous_id LIMIT ? OFFSET ?",
                [*values, limit, offset],
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            try:
                item = json.loads(row["payload_json"])
                if not isinstance(item, dict):
                    item = {}
            except (TypeError, json.JSONDecodeError):
                item = {}
            item.setdefault("anonymousId", row["anonymous_id"])
            item.setdefault("hme", row["hme"])
            if row["label"] is not None:
                item.setdefault("label", row["label"])
            if row["note"] is not None:
                item.setdefault("note", row["note"])
            item["isActive"] = bool(row["is_active"])
            if row["last_received_at"]:
                item["lastReceivedAt"] = row["last_received_at"]
            if row["last_synced_at"]:
                item["lastSyncedAt"] = row["last_synced_at"]
            result.append(item)
        return result, total

    def alias_cache_last_synced_at(self, account_id: str | None = "default") -> str | None:
        """Return the newest upstream sync timestamp for one account's aliases."""
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            row = db.execute(
                "SELECT MAX(last_synced_at) AS last_synced_at FROM aliases WHERE account_id = ?",
                (account_id,),
            ).fetchone()
        return str(row["last_synced_at"]) if row and row["last_synced_at"] else None

    def get_alias(self, anonymous_id: str, account_id: str | None = "default") -> dict[str, Any] | None:
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            row = db.execute(
                "SELECT * FROM aliases WHERE anonymous_id = ? AND account_id = ?",
                (str(anonymous_id), account_id),
            ).fetchone()
        if row is None:
            return None
        item = self._alias_row(row)
        return item

    def set_alias_active(self, anonymous_id: str, active: bool, account_id: str | None = "default") -> dict[str, Any] | None:
        account_id = normalize_account_id(account_id)
        now = utc_now()
        with self._lock, self._connection() as db:
            db.execute(
                "UPDATE aliases SET is_active = ?, updated_at = ? WHERE anonymous_id = ? AND account_id = ?",
                (1 if active else 0, now, str(anonymous_id), account_id),
            )
            row = db.execute(
                "SELECT * FROM aliases WHERE anonymous_id = ? AND account_id = ?",
                (str(anonymous_id), account_id),
            ).fetchone()
        return self._alias_row(row) if row else None

    def delete_alias(self, anonymous_id: str, account_id: str | None = "default") -> bool:
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            cursor = db.execute(
                "DELETE FROM aliases WHERE anonymous_id = ? AND account_id = ?",
                (str(anonymous_id), account_id),
            )
        return cursor.rowcount > 0

    def alias_summary(self, anonymous_id: str, account_id: str | None = "default") -> dict[str, Any] | None:
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            row = db.execute(
                """SELECT anonymous_id, account_id, hme, label, note, is_active,
                          create_timestamp, last_received_at, last_synced_at, updated_at
                      FROM aliases WHERE anonymous_id = ? AND account_id = ?""",
                (str(anonymous_id), account_id),
            ).fetchone()
        if row is None:
            return None
        return {
            "anonymousId": row["anonymous_id"],
            "accountId": row["account_id"],
            "hme": row["hme"],
            "label": row["label"],
            "note": row["note"],
            "isActive": bool(row["is_active"]),
            "createdAt": row["create_timestamp"] or None,
            "lastReceivedAt": row["last_received_at"] or None,
            "lastSyncedAt": row["last_synced_at"] or None,
            "updatedAt": row["updated_at"],
        }

    @staticmethod
    def _alias_row(row: sqlite3.Row) -> dict[str, Any]:
        try:
            value = json.loads(row["payload_json"] or "{}")
            item = value if isinstance(value, dict) else {}
        except (TypeError, json.JSONDecodeError):
            item = {}
        item = dict(item)
        item.setdefault("anonymousId", row["anonymous_id"])
        item.setdefault("hme", row["hme"])
        item["isActive"] = bool(row["is_active"])
        if row["label"] is not None:
            item.setdefault("label", row["label"])
        if row["note"] is not None:
            item.setdefault("note", row["note"])
        if row["last_received_at"]:
            item["lastReceivedAt"] = row["last_received_at"]
        if row["last_synced_at"]:
            item["lastSyncedAt"] = row["last_synced_at"]
        return item

    def save_session(self, account_id: str, state: Mapping[str, Any], expected_version: int | None = None) -> int:
        account_id = normalize_account_id(account_id)
        self.ensure_account(account_id)
        now = utc_now()
        with self._lock, self._connection() as db:
            old = db.execute("SELECT version FROM session_status WHERE account_id = ?", (account_id,)).fetchone()
            version = int(old["version"]) if old else 0
            if expected_version is not None and version != expected_version:
                raise RuntimeError("session state version conflict")
            version += 1
            db.execute(
                """INSERT INTO session_status(account_id, state_json, version, updated_at) VALUES (?, ?, ?, ?)
                   ON CONFLICT(account_id) DO UPDATE SET state_json=excluded.state_json,
                   version=excluded.version, updated_at=excluded.updated_at""",
                (account_id, _json(dict(state)), version, now),
            )
        return version

    def load_session(self, account_id: str) -> tuple[dict[str, Any], int]:
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            row = db.execute("SELECT state_json, version FROM session_status WHERE account_id = ?", (account_id,)).fetchone()
        if row is None:
            return {}, 0
        try:
            state = json.loads(row["state_json"])
        except json.JSONDecodeError:
            state = {}
        return state if isinstance(state, dict) else {}, int(row["version"])

    def save_auto_refresh(self, account_id: str, config: Mapping[str, Any]) -> int:
        account_id = normalize_account_id(account_id)
        self.ensure_account(account_id)
        now = utc_now()
        with self._lock, self._connection() as db:
            row = db.execute("SELECT version FROM auto_refresh_configs WHERE account_id = ?", (account_id,)).fetchone()
            version = int(row["version"]) + 1 if row else 1
            db.execute(
                """INSERT INTO auto_refresh_configs(account_id, config_json, version, updated_at) VALUES (?, ?, ?, ?)
                   ON CONFLICT(account_id) DO UPDATE SET config_json=excluded.config_json,
                   version=excluded.version, updated_at=excluded.updated_at""",
                (account_id, _json(dict(config)), version, now),
            )
        return version

    def load_auto_refresh(self, account_id: str) -> dict[str, Any]:
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            row = db.execute("SELECT config_json FROM auto_refresh_configs WHERE account_id = ?", (account_id,)).fetchone()
        if row is None:
            return {}
        try:
            value = json.loads(row["config_json"])
        except json.JSONDecodeError:
            return {}
        return value if isinstance(value, dict) else {}

    def create_task(
        self,
        task_type: str,
        *,
        account_id: str | None = None,
        payload: Mapping[str, Any] | None = None,
        idempotency_key: str | None = None,
        status: str = "queued",
    ) -> dict[str, Any]:
        task_type = str(task_type or "").strip()
        if not task_type:
            raise ValueError("task_type is required")
        status = str(status or "queued").strip().lower()
        if status != "queued":
            raise ValueError("new tasks must start in queued status")
        account_id = normalize_account_id(account_id)
        idempotency_key = str(idempotency_key or "").strip() or None
        self.ensure_account(account_id)
        now = utc_now()
        task_id = f"task_{uuid.uuid4().hex}"
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO tasks(task_id, account_id, task_type, status, idempotency_key, created_at, updated_at, payload_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(account_id, task_type, idempotency_key) WHERE idempotency_key IS NOT NULL DO NOTHING""",
                (task_id, account_id, task_type, status, idempotency_key, now, now, _json(dict(payload or {}))),
            )
            if idempotency_key is not None:
                row = db.execute(
                    "SELECT * FROM tasks WHERE account_id = ? AND task_type = ? AND idempotency_key = ?",
                    (account_id, task_type, idempotency_key),
                ).fetchone()
                if row is None:
                    raise RuntimeError("task insert did not produce a row")
                result = self._task_row(row)
                if str(row["task_id"]) != task_id:
                    result["_existing"] = True
                return result
            row = db.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        return self._task_row(row)

    def claim_task(
        self,
        task_type: str,
        *,
        account_id: str | None = None,
        payload: Mapping[str, Any] | None = None,
        task_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Atomically claim one active task for an account.

        A queued task is moved to ``running``. A due retry task is claimed in
        the same way. Existing running or not-yet-due retry tasks are returned
        with ``_claimed=False`` so another worker cannot duplicate the work.

        ``task_id`` optionally pins the claim to a task created by an
        idempotent request. Without it, the newest active task of the type is
        selected, which is the behavior used by background workers.
        """
        task_type = str(task_type or "").strip()
        if not task_type:
            raise ValueError("task_type is required")
        account_id = normalize_account_id(account_id)
        self.ensure_account(account_id)
        now = utc_now()
        with self._lock, self._connection() as db:
            # Serialize the read and the claim across store instances and
            # processes. The surrounding connection context commits this
            # transaction or rolls it back on failure.
            db.execute("BEGIN IMMEDIATE")
            if task_id is not None:
                active = db.execute(
                    """
                    SELECT * FROM tasks
                    WHERE task_id = ? AND account_id = ? AND task_type = ?
                    LIMIT 1
                    """,
                    (str(task_id), account_id, task_type),
                ).fetchone()
                if active is None:
                    return None
                if str(active["status"]) not in {"queued", "running", "retry_wait"}:
                    result = self._task_row(active)
                    result["_claimed"] = False
                    return result
            else:
                active = db.execute(
                    """
                    SELECT * FROM tasks
                    WHERE account_id = ? AND task_type = ?
                      AND status IN ('queued', 'running', 'retry_wait')
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    (account_id, task_type),
                ).fetchone()
            if active is not None:
                current_status = str(active["status"])
                retry_due = (
                    current_status == "retry_wait"
                    and (active["next_action_at"] is None or str(active["next_action_at"]) <= now)
                )
                lease_expired = current_status == "running" and (
                    active["lease_expires_at"] is None or str(active["lease_expires_at"]) <= now
                )
                if current_status == "queued" or retry_due or lease_expired:
                    claim_token = uuid.uuid4().hex
                    lease_expires_at = _lease_expiry(now)
                    cursor = db.execute(
                        """
                        UPDATE tasks
                        SET status = 'running', attempts = attempts + 1,
                            error_code = NULL, error_message = NULL,
                            started_at = ?, finished_at = NULL,
                            next_action_at = NULL, updated_at = ?,
                            claim_token = ?, lease_expires_at = ?
                        WHERE task_id = ? AND account_id = ?
                          AND status = ?
                        """,
                        (now, now, claim_token, lease_expires_at, active["task_id"], account_id, current_status),
                    )
                    if cursor.rowcount == 1:
                        row = db.execute(
                            "SELECT * FROM tasks WHERE task_id = ? AND account_id = ?",
                            (active["task_id"], account_id),
                        ).fetchone()
                        result = self._task_row(row)
                        result["_claimed"] = True
                        return result
                result = self._task_row(active)
                result["_claimed"] = False
                return result

            task_id = f"task_{uuid.uuid4().hex}"
            claim_token = uuid.uuid4().hex
            db.execute(
                """
                INSERT INTO tasks(
                    task_id, account_id, task_type, status, created_at, updated_at,
                    started_at, attempts, payload_json, claim_token, lease_expires_at
                ) VALUES (?, ?, ?, 'running', ?, ?, ?, 1, ?, ?, ?)
                """,
                (task_id, account_id, task_type, now, now, now, _json(dict(payload or {})), claim_token, _lease_expiry(now)),
            )
            row = db.execute(
                "SELECT * FROM tasks WHERE task_id = ? AND account_id = ?",
                (task_id, account_id),
            ).fetchone()
        result = self._task_row(row)
        result["_claimed"] = True
        return result

    def update_task(
        self,
        task_id: str,
        expected_status: str | None = None,
        account_id: str | None = "default",
        expected_claim_token: str | None = None,
        **fields: Any,
    ) -> dict[str, Any] | None:
        allowed = {
            "status", "attempts", "error_code", "error_message", "next_action_at", "started_at",
            "finished_at", "result_json", "payload_json", "claim_token", "lease_expires_at",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if "result" in fields and "result_json" not in updates:
            updates["result_json"] = _json(fields["result"])
        if "payload" in fields and "payload_json" not in updates:
            updates["payload_json"] = _json(fields["payload"])
        if isinstance(updates.get("payload_json"), (dict, list)):
            updates["payload_json"] = _json(updates["payload_json"])
        if isinstance(updates.get("result_json"), (dict, list)):
            updates["result_json"] = _json(updates["result_json"])
        if not updates:
            return self.get_task(task_id, account_id)
        updates["updated_at"] = utc_now()
        normalized_account = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            # The transition check and write must observe one serialized
            # snapshot. Without an immediate write transaction two workers can
            # both read ``queued`` and then overwrite each other's state.
            db.execute("BEGIN IMMEDIATE")
            select_where = "task_id = ?"
            select_params: list[Any] = [task_id]
            select_where += " AND account_id = ?"
            select_params.append(normalized_account)
            current = db.execute(f"SELECT status FROM tasks WHERE {select_where}", select_params).fetchone()
            if current is None:
                return None
            if expected_status is not None and str(current["status"]) != str(expected_status):
                return None
            if "status" in updates:
                new_status = str(updates["status"])
                current_status = str(current["status"])
                allowed_targets = _TASK_ALLOWED_TRANSITIONS.get(current_status)
                if allowed_targets is None or new_status not in allowed_targets:
                    raise ValueError(f"invalid task status transition: {current_status} -> {new_status}")
                if new_status in _TASK_TERMINAL_STATES:
                    updates.setdefault("claim_token", None)
                    updates.setdefault("lease_expires_at", None)
            clause = ", ".join(f"{key} = ?" for key in updates)
            where = "task_id = ?"
            params: list[Any] = [*updates.values(), task_id]
            where += " AND account_id = ?"
            params.append(normalized_account)
            if expected_status is not None:
                where += " AND status = ?"
                params.append(expected_status)
            if expected_claim_token is not None:
                where += " AND claim_token = ?"
                params.append(expected_claim_token)
            cursor = db.execute(f"UPDATE tasks SET {clause} WHERE {where}", params)
            if expected_status is not None and cursor.rowcount != 1:
                return None
            row = db.execute(f"SELECT * FROM tasks WHERE {select_where}", select_params).fetchone()
        return self._task_row(row) if row else None

    def get_task(self, task_id: str, account_id: str | None = "default") -> dict[str, Any] | None:
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            row = db.execute(
                "SELECT * FROM tasks WHERE task_id = ? AND account_id = ?",
                (task_id, account_id),
            ).fetchone()
        return self._task_row(row) if row else None

    def list_tasks(
        self,
        *,
        limit: int = 50,
        status: str | None = None,
        task_type: str | None = None,
        account_id: str | None = "default",
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        values: list[Any] = []
        clauses.append("account_id = ?")
        values.append(normalize_account_id(account_id))
        if status:
            clauses.append("status = ?")
            values.append(status)
        if task_type:
            clauses.append("task_type = ?")
            values.append(task_type)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._lock, self._connection() as db:
            rows = db.execute(
                f"SELECT * FROM tasks{where} ORDER BY created_at DESC LIMIT ?", [*values, max(1, min(int(limit), 100))]
            ).fetchall()
        return [self._task_row(row) for row in rows]

    def add_task_item(
        self,
        task_id: str,
        *,
        account_id: str | None = None,
        item_key: str | None = None,
        status: str = "queued",
        error_code: str | None = None,
        error_message: str | None = None,
        result: Any = None,
    ) -> dict[str, Any]:
        now = utc_now()
        normalized_account = normalize_account_id(account_id) if account_id is not None else None
        with self._lock, self._connection() as db:
            task_where = "task_id = ?"
            task_params: list[Any] = [task_id]
            if normalized_account is not None:
                task_where += " AND account_id = ?"
                task_params.append(normalized_account)
            if db.execute(f"SELECT 1 FROM tasks WHERE {task_where}", task_params).fetchone() is None:
                raise ValueError("task not found")
            cursor = db.execute(
                """INSERT INTO task_items(task_id, item_key, status, error_code, error_message, result_json, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (task_id, item_key, status, error_code, error_message, _json(result) if result is not None else None, now),
            )
            row = db.execute("SELECT * FROM task_items WHERE item_id = ?", (cursor.lastrowid,)).fetchone()
        return self._task_item_row(row)

    def update_task_item(self, item_id: int, account_id: str | None = None, **fields: Any) -> dict[str, Any] | None:
        allowed = {"item_key", "status", "error_code", "error_message", "result_json"}
        updates = {key: value for key, value in fields.items() if key in allowed}
        if "result" in fields and "result_json" not in updates:
            updates["result_json"] = _json(fields["result"])
        if isinstance(updates.get("result_json"), (dict, list)):
            updates["result_json"] = _json(updates["result_json"])
        if not updates:
            return self.get_task_item(item_id, account_id)
        updates["updated_at"] = utc_now()
        normalized_account = normalize_account_id(account_id) if account_id is not None else None
        with self._lock, self._connection() as db:
            clause = ", ".join(f"{key} = ?" for key in updates)
            where = "item_id = ?"
            params: list[Any] = [*updates.values(), int(item_id)]
            if normalized_account is not None:
                where += " AND EXISTS (SELECT 1 FROM tasks WHERE tasks.task_id = task_items.task_id AND tasks.account_id = ?)"
                params.append(normalized_account)
            cursor = db.execute(f"UPDATE task_items SET {clause} WHERE {where}", params)
            if cursor.rowcount != 1:
                return None
            select_where = "item_id = ?"
            select_params: list[Any] = [int(item_id)]
            if normalized_account is not None:
                select_where += " AND EXISTS (SELECT 1 FROM tasks WHERE tasks.task_id = task_items.task_id AND tasks.account_id = ?)"
                select_params.append(normalized_account)
            row = db.execute(f"SELECT * FROM task_items WHERE {select_where}", select_params).fetchone()
        return self._task_item_row(row) if row else None

    def get_task_item(self, item_id: int, account_id: str | None = None) -> dict[str, Any] | None:
        normalized_account = normalize_account_id(account_id) if account_id is not None else None
        with self._lock, self._connection() as db:
            where = "task_items.item_id = ?"
            params: list[Any] = [int(item_id)]
            if normalized_account is not None:
                where += " AND EXISTS (SELECT 1 FROM tasks WHERE tasks.task_id = task_items.task_id AND tasks.account_id = ?)"
                params.append(normalized_account)
            row = db.execute(f"SELECT task_items.* FROM task_items WHERE {where}", params).fetchone()
        return self._task_item_row(row) if row else None

    def list_task_items(self, task_id: str, account_id: str | None = "default") -> list[dict[str, Any]]:
        account_id = normalize_account_id(account_id)
        with self._lock, self._connection() as db:
            rows = db.execute(
                """
                SELECT task_items.*
                FROM task_items
                INNER JOIN tasks ON tasks.task_id = task_items.task_id
                WHERE task_items.task_id = ? AND tasks.account_id = ?
                ORDER BY task_items.item_id
                """,
                (task_id, account_id),
            ).fetchall()
        return [self._task_item_row(row) for row in rows]

    @staticmethod
    def _task_item_row(row: sqlite3.Row | None) -> dict[str, Any]:
        if row is None:
            return {}
        result = dict(row)
        raw = result.pop("result_json", None)
        try:
            result["result"] = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            result["result"] = None
        return result

    def task_detail(self, task_id: str, account_id: str | None = "default") -> dict[str, Any] | None:
        task = self.get_task(task_id, account_id)
        if task is None:
            return None
        task["items"] = self.list_task_items(task_id, account_id)
        return task


def encode_cursor(offset: int) -> str:
    raw = str(max(0, int(offset))).encode("ascii")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    value = str(cursor).strip()
    try:
        value += "=" * (-len(value) % 4)
        decoded = base64.urlsafe_b64decode(value.encode("ascii")).decode("ascii")
        return max(0, int(decoded))
    except (ValueError, UnicodeError, base64.binascii.Error) as exc:
        raise ValueError("cursor is invalid") from exc


# Keep task row decoding on the storage class.  This used to be accidentally
# nested under decode_cursor, which made every task read fail at runtime.
def _task_row(row: sqlite3.Row | None) -> dict[str, Any]:
    if row is None:
        return {}
    result = dict(row)
    for key in ("payload_json", "result_json"):
        raw = result.pop(key, None)
        if raw:
            try:
                result["payload" if key == "payload_json" else "result"] = json.loads(raw)
            except json.JSONDecodeError:
                result["payload" if key == "payload_json" else "result"] = None
        else:
            result["payload" if key == "payload_json" else "result"] = None
    return result


SQLiteStore._task_row = staticmethod(_task_row)

