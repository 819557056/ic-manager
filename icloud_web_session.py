from __future__ import annotations

import json
import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hme import HmeClient, HmeError, load_config, region_for_host
from icloud_mail import MailClient
from storage import SQLiteStore, normalize_account_id

COOKIE_PLACEHOLDER = "PASTE_AUTHORIZED_ICLOUD_WEB_COOKIE_HERE"
SESSION_MISSING_MESSAGE = (
    "尚未匯入 iCloud session。請先在後台「匯入 Session」貼上 /v2/hme/list 的 cURL/HAR。"
)


class SessionConfigError(HmeError):
    """Raised when an imported session config exists but cannot be used."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class HmeSessionMetadata:
    host: str
    dsid: str
    client_id: str
    client_build_number: str
    client_mastering_number: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HmeSessionMetadata":
        return cls(
            host=str(data["host"]),
            dsid=str(data["dsid"]),
            client_id=str(data["clientId"]),
            client_build_number=str(data["clientBuildNumber"]),
            client_mastering_number=str(data["clientMasteringNumber"]),
        )

    def to_dict(self) -> dict[str, str]:
        return {
            "host": self.host,
            "dsid": self.dsid,
            "clientId": self.client_id,
            "clientBuildNumber": self.client_build_number,
            "clientMasteringNumber": self.client_mastering_number,
        }


class ICloudSessionManager:
    """Import-only session manager: the session comes from a cURL/HAR import
    that writes hme-config.json; all iCloud calls go through the cookie client."""

    def __init__(
        self,
        state_dir: Path | str = "state",
        config_path: Path | str = "hme-config.json",
        db_path: Path | str | None = None,
    ):
        self.state_dir = Path(state_dir)
        self.config_path = Path(config_path)
        self.metadata_path = self.state_dir / "hme-session.json"
        self.session_state_path = self.state_dir / "session-state.json"
        self.store = SQLiteStore.for_state_dir(self.state_dir, db_path)
        self._lock = threading.RLock()
        self._mail_client: MailClient | None = None
        self._config_error_code: str | None = None
        self._config_error: str | None = None
        self._storage_warning: str | None = None
        self._session_state_version = 0
        self.metadata = self._load_metadata()
        self.account_id = self._derive_account_id()
        self._migrate_json_state()

    def get_client(self) -> HmeClient:
        with self._lock:
            client = self._get_imported_cookie_client()
            if client is None:
                raise HmeError(SESSION_MISSING_MESSAGE)
            return client

    def get_mail_client(self) -> MailClient:
        """Mail web service client backed by the same imported session.

        Cached so the setup-service host resolution only runs once per import."""
        with self._lock:
            if self._mail_client is not None:
                return self._mail_client
            client = self._get_imported_cookie_client()
            if client is None:
                raise HmeError(SESSION_MISSING_MESSAGE)
            self._mail_client = MailClient(client.config)
            return self._mail_client

    def reload(self) -> None:
        """Re-read metadata after the config file changed (e.g. new import)."""
        with self._lock:
            self._mail_client = None
            self.metadata = self._load_metadata()
            self.account_id = self._derive_account_id()
            self._migrate_json_state()

    def check(self) -> dict[str, Any]:
        with self._lock:
            try:
                client = self._get_imported_cookie_client()
            except SessionConfigError as exc:
                status = self.status()
                status.update({"lastError": _safe_session_error(exc), "lastErrorCode": exc.code.lower()})
                return status
            if client is None:
                return self.status()
            now = time.time()
            try:
                result = client.check()
                status = self.status()
                status.update(self._record_session_check_success(now))
                status.update({"hme": result})
                return status
            except HmeError as exc:
                status = self.status()
                status.update(self._record_session_check_failure(exc, now))
                return status

    def status(self) -> dict[str, Any]:
        persisted = self._persisted_session_status()
        management = self._management_status(persisted)
        web_status = self._web_status(persisted)
        return {
            "account_id": self.account_id,
            "account_name": self.account_id,
            "server_time": _iso_time(time.time()),
            "metadataDetected": self.metadata is not None,
            "metadata": self.metadata.to_dict() if self.metadata else None,
            "region": region_for_host(self.metadata.host) if self.metadata else None,
            **persisted,
            "management": management,
            "web": web_status,
            "overall_status": self._overall_status(persisted),
        }

    def _derive_account_id(self) -> str:
        if self.metadata is None:
            return "default"
        return str(self.metadata.dsid or self.metadata.client_id or "default")

    def _migrate_json_state(self) -> None:
        """Import the legacy state file once, without copying any cookie data."""
        try:
            persisted, version = self.store.load_session(self.account_id)
            self._session_state_version = version
        except Exception as exc:
            self._set_storage_warning(f"Session SQLite read failed: {_safe_session_error(exc)}")
            persisted = {}
        if not persisted and self.session_state_path.exists():
            state = self._load_session_state_json_only()
            if state:
                try:
                    self._session_state_version = self.store.save_session(
                        self.account_id,
                        {**state, "accountId": self.account_id},
                        expected_version=self._session_state_version,
                    )
                except Exception as exc:
                    self._set_storage_warning(f"Session SQLite migration failed: {_safe_session_error(exc)}")

    def _load_session_state_json_only(self) -> dict[str, Any]:
        if not self.session_state_path.exists():
            return {}
        try:
            loaded = json.loads(self.session_state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self._set_storage_warning(f"Session state JSON read failed: {_safe_session_error(exc)}")
            return {}
        if not isinstance(loaded, dict):
            self._set_storage_warning("Session state JSON must contain an object")
            return {}
        file_account_id = loaded.get("accountId")
        if file_account_id not in (None, "") and normalize_account_id(file_account_id) != normalize_account_id(self.account_id):
            self._set_storage_warning("Session state belongs to a different account")
            return {}
        allowed = self._session_state_defaults().keys()
        return {key: loaded[key] for key in allowed if key in loaded}

    def _load_metadata(self) -> HmeSessionMetadata | None:
        if not self.metadata_path.exists():
            return self._load_metadata_from_config()
        try:
            return HmeSessionMetadata.from_dict(json.loads(self.metadata_path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            self._set_config_issue("SESSION_CONFIG_INVALID", f"session metadata is invalid: {_safe_session_error(exc)}")
            metadata = self._load_metadata_from_config()
            if metadata is not None:
                self._clear_config_issue()
            return metadata

    def _load_metadata_from_config(self) -> HmeSessionMetadata | None:
        if not self.config_path.exists():
            return None
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                self._set_config_issue("SESSION_CONFIG_INVALID", "config file must contain a JSON object")
                return None
            return HmeSessionMetadata.from_dict(data)
        except FileNotFoundError:
            return None
        except PermissionError as exc:
            self._set_config_issue("SESSION_CONFIG_UNREADABLE", f"config file permission denied: {_safe_session_error(exc)}")
            return None
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            self._set_config_issue("SESSION_CONFIG_INVALID", f"config file is invalid: {_safe_session_error(exc)}")
            return None

    def _get_imported_cookie_client(self) -> HmeClient | None:
        if not self.config_path.exists():
            return None
        try:
            config = load_config(self.config_path)
        except PermissionError as exc:
            self._set_config_issue("SESSION_CONFIG_UNREADABLE", f"config file permission denied: {_safe_session_error(exc)}")
            raise SessionConfigError(self._config_error_code or "SESSION_CONFIG_UNREADABLE", self._config_error or "config file is unreadable") from exc
        except FileNotFoundError:
            return None
        except HmeError as exc:
            self._set_config_issue("SESSION_CONFIG_INVALID", f"config file is invalid: {_safe_session_error(exc)}")
            raise SessionConfigError(self._config_error_code or "SESSION_CONFIG_INVALID", self._config_error or "config file is invalid") from exc
        except (json.JSONDecodeError, OSError, ValueError, TypeError) as exc:
            self._set_config_issue("SESSION_CONFIG_INVALID", f"config file is invalid: {_safe_session_error(exc)}")
            raise SessionConfigError(self._config_error_code or "SESSION_CONFIG_INVALID", self._config_error or "config file is invalid") from exc
        if COOKIE_PLACEHOLDER in config.cookie:
            return None
        self._clear_config_issue()
        return HmeClient(config)

    def _persisted_session_status(self) -> dict[str, Any]:
        status: dict[str, Any] = {
            "persistedSession": False,
            "configPath": str(self.config_path),
            "configUpdatedAt": None,
            "lastSavedAt": None,
            "configErrorCode": self._config_error_code,
            "configError": self._config_error,
            "storageWarning": self._storage_warning,
            **self._session_state_defaults(),
        }
        if not self.config_path.exists():
            status.update(self._load_session_state())
            status["storageWarning"] = self._storage_warning
            return status
        try:
            config = load_config(self.config_path)
        except PermissionError as exc:
            self._set_config_issue("SESSION_CONFIG_UNREADABLE", f"config file permission denied: {_safe_session_error(exc)}")
            status.update({"configErrorCode": self._config_error_code, "configError": self._config_error})
            status.update(self._load_session_state())
            status["storageWarning"] = self._storage_warning
            return status
        except (HmeError, json.JSONDecodeError, OSError, ValueError, TypeError) as exc:
            self._set_config_issue("SESSION_CONFIG_INVALID", f"config file is invalid: {_safe_session_error(exc)}")
            status.update({"configErrorCode": self._config_error_code, "configError": self._config_error})
            status.update(self._load_session_state())
            status["storageWarning"] = self._storage_warning
            return status
        if COOKIE_PLACEHOLDER in config.cookie:
            status.update(self._load_session_state())
            status["storageWarning"] = self._storage_warning
            return status
        self._clear_config_issue()
        status["persistedSession"] = True
        try:
            status["configUpdatedAt"] = self.config_path.stat().st_mtime
            status["lastSavedAt"] = status["configUpdatedAt"]
        except OSError:
            pass
        status.update(self._load_session_state())
        status["storageWarning"] = self._storage_warning
        return status

    def _session_state_defaults(self) -> dict[str, Any]:
        return {
            "sessionValid": False,
            "lastRefreshAt": None,
            "lastValidAt": None,
            "expiresHint": "apple-controlled",
            "lastError": None,
            "needsReauth": False,
            "statusCode": None,
            "lastErrorCode": None,
            "failureCount": 0,
            "nextRefreshAt": None,
            "refreshAfter": None,
            "refreshRejected": False,
            "retryAfterSeconds": None,
        }

    def _load_session_state(self) -> dict[str, Any]:
        try:
            loaded, version = self.store.load_session(self.account_id)
            self._session_state_version = version
        except Exception as exc:
            self._set_storage_warning(f"Session SQLite read failed: {_safe_session_error(exc)}")
            self._session_state_version = 0
            loaded = {}
        if not loaded:
            loaded = self._load_session_state_json_only()
        allowed = self._session_state_defaults().keys()
        return {key: loaded[key] for key in allowed if key in loaded}

    def _save_session_state(self, state: dict[str, Any]) -> None:
        previous_warning = self._storage_warning
        self._storage_warning = None
        payload = {**self._session_state_defaults(), **state, "accountId": self.account_id}
        sqlite_saved = False
        write_json = True
        try:
            self._session_state_version = self.store.save_session(
                self.account_id,
                payload,
                expected_version=self._session_state_version,
            )
            sqlite_saved = True
        except RuntimeError as exc:
            if "version conflict" in str(exc).lower():
                self._set_storage_warning("Session SQLite write conflict; newer state was preserved")
                try:
                    latest, latest_version = self.store.load_session(self.account_id)
                    self._session_state_version = latest_version
                    if latest:
                        # Mirror the state that won the CAS race into the JSON
                        # fallback. Never replace it with this worker's stale
                        # payload after a conflict.
                        payload = {**self._session_state_defaults(), **latest, "accountId": self.account_id}
                    else:
                        write_json = False
                except Exception as reload_exc:
                    self._set_storage_warning(f"Session SQLite conflict reload failed: {_safe_session_error(reload_exc)}")
                    write_json = False
            else:
                self._set_storage_warning(f"Session SQLite write failed: {_safe_session_error(exc)}")
        except Exception as exc:
            self._set_storage_warning(f"Session SQLite write failed: {_safe_session_error(exc)}")
        if write_json:
            try:
                self.state_dir.mkdir(parents=True, exist_ok=True)
                temporary_path = self.session_state_path.with_name(
                    f".{self.session_state_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
                )
                try:
                    temporary_path.write_text(
                        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    os.replace(temporary_path, self.session_state_path)
                finally:
                    try:
                        temporary_path.unlink(missing_ok=True)
                    except OSError:
                        pass
            except Exception as exc:
                self._set_storage_warning(f"Session state JSON write failed: {_safe_session_error(exc)}")
        if not sqlite_saved and previous_warning:
            self._set_storage_warning(previous_warning)

    def _set_config_issue(self, code: str, message: str) -> None:
        self._config_error_code = code
        self._config_error = _safe_session_error(message)

    def _clear_config_issue(self) -> None:
        self._config_error_code = None
        self._config_error = None

    def _set_storage_warning(self, message: str) -> None:
        warning = _safe_session_error(message)
        if not warning:
            return
        if not self._storage_warning:
            self._storage_warning = warning
        elif warning not in self._storage_warning:
            self._storage_warning = f"{self._storage_warning}; {warning}"

    def _record_session_check_success(self, timestamp: float) -> dict[str, Any]:
        state = {
            "sessionValid": True,
            "lastRefreshAt": timestamp,
            "lastValidAt": timestamp,
            "expiresHint": "apple-controlled",
            "lastError": None,
            "needsReauth": False,
            "statusCode": 200,
            "lastErrorCode": None,
            "failureCount": 0,
            "nextRefreshAt": None,
            "refreshAfter": None,
            "refreshRejected": False,
            "retryAfterSeconds": None,
        }
        self._save_session_state(state)
        return state

    def _record_session_check_failure(self, error: HmeError, timestamp: float) -> dict[str, Any]:
        previous_state = self._load_session_state()
        error_code = classify_session_error(error)
        status_code = _status_code_from_error(error)
        retry_after = _retry_after_seconds(error)
        failure_count = int(previous_state.get("failureCount") or 0) + 1
        requires_reauth = error_code in {"session_expired", "session_invalid", "permission_denied"}
        wait_seconds = _backoff_seconds(failure_count, retry_after)
        state = {
            "sessionValid": False,
            "lastRefreshAt": timestamp,
            "lastValidAt": previous_state.get("lastValidAt"),
            "expiresHint": "apple-controlled",
            "lastError": _safe_session_error(error),
            "needsReauth": requires_reauth,
            "statusCode": status_code,
            "lastErrorCode": error_code,
            "failureCount": failure_count,
            "nextRefreshAt": None if requires_reauth else timestamp + wait_seconds,
            "refreshAfter": None if requires_reauth else timestamp + wait_seconds,
            "refreshRejected": requires_reauth,
            "retryAfterSeconds": retry_after,
        }
        self._save_session_state(state)
        return state

    def _management_status(self, persisted: dict[str, Any]) -> dict[str, Any]:
        state = self._channel_status(persisted, unavailable="unavailable")
        return {
            "status": state,
            "authenticated_at": _iso_time(persisted.get("lastValidAt")),
            "last_success_at": _iso_time(persisted.get("lastValidAt")),
            "next_refresh_at": _iso_time(persisted.get("nextRefreshAt")),
            "refresh_after": _iso_time(persisted.get("refreshAfter")),
            "refresh_failures": int(persisted.get("failureCount") or 0),
            "last_error_code": persisted.get("lastErrorCode"),
            "refresh_rejected": bool(persisted.get("refreshRejected")),
        }

    def _web_status(self, persisted: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": self._channel_status(persisted, unavailable="unavailable"),
            "last_validated_at": _iso_time(persisted.get("lastValidAt")),
            "next_refresh_at": _iso_time(persisted.get("nextRefreshAt")),
            "last_error_code": persisted.get("lastErrorCode"),
        }

    @staticmethod
    def _channel_status(persisted: dict[str, Any], *, unavailable: str) -> str:
        error_code = str(persisted.get("lastErrorCode") or "").lower()
        if error_code in {"session_invalid", "permission_denied"}:
            return error_code
        if persisted.get("sessionValid"):
            return "healthy"
        if persisted.get("needsReauth") or error_code == "session_expired":
            return "needs_action"
        return unavailable

    @staticmethod
    def _overall_status(persisted: dict[str, Any]) -> str:
        error_code = str(persisted.get("lastErrorCode") or "").lower()
        if error_code in {"session_invalid", "permission_denied"}:
            return error_code
        if persisted.get("needsReauth"):
            return "needs_action"
        if persisted.get("sessionValid"):
            return "available"
        return "unavailable"


def _safe_session_error(error: Exception) -> str:
    parts = [str(error)]
    for nested in (getattr(error, "__cause__", None), getattr(error, "__context__", None)):
        if nested is not None and str(nested) and str(nested) not in parts:
            parts.append(str(nested))
    text = " ".join(parts).replace("\r", " ").replace("\n", " ").strip()
    # Imported request material can contain an arbitrary mixture of cookies,
    # headers, query strings, and body data.  Return a generic message when the
    # error itself includes a full cURL/HAR payload.
    if re.search(r"(?i)\bcurl\b|\bhar\b|--header|(?:^|\s)-H\s|\"(?:headers|queryString|postData|request)\"\s*:", text):
        return "session request failed"
    text = re.sub(r"(?i)(https?://)([^/@\s]+):([^/@\s]+)@", r"\1<redacted>@", text)
    text = re.sub(r"(?i)([?&](?:token|secret|password|authorization|cookie|session|key)=)[^&#\s]+", r"\1<redacted>", text)
    text = re.sub(
        r"(?i)(?<![a-z0-9_-])([\"']?(?:cookie|authorization|x-apple-[a-z0-9-]+|token|secret|password|session|key)[\"']?)\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^,;\]}\r\n]+)",
        r"\1=<redacted>",
        text,
    )
    return text[:500] or "session request failed"


def classify_session_error(error: Exception | str) -> str:
    text = str(error).lower()
    if "401" in text or "421" in text or "expired" in text or "invalid global session" in text:
        return "session_expired"
    if any(marker in text for marker in ("invalid session", "invalid token", "malformed session", "invalid cookie")):
        return "session_invalid"
    if "403" in text or "permission" in text or "forbidden" in text:
        return "permission_denied"
    if "429" in text or "retry-after" in text or "rate" in text:
        return "rate_limited"
    if "timeout" in text:
        return "network_timeout"
    if re.search(r"\b5\d{2}\b", text) or any(marker in text for marker in ("network", "connection", "unavailable", "service unavailable")):
        return "upstream_unavailable"
    return "unknown"


def _retry_after_seconds(error: Any) -> int | None:
    value = getattr(error, "retry_after", None)
    if value is None:
        value = getattr(error, "retry_after_seconds", None)
    if value is None:
        match = re.search(r"(?i)retry[- ]after\s*[:=]\s*(\d+)", str(error))
        value = match.group(1) if match else None
    try:
        return max(0, int(float(value))) if value is not None else None
    except (TypeError, ValueError):
        return None


def _backoff_seconds(failure_count: int, retry_after: int | None = None) -> int:
    schedule = (120, 240, 480, 960, 1800)
    index = min(max(1, int(failure_count)) - 1, len(schedule) - 1)
    return max(schedule[index], retry_after or 0)


def _status_code_from_error(error: Exception) -> int | None:
    match = re.search(r"\bHTTP\s+(\d{3})\b", str(error), flags=re.I)
    return int(match.group(1)) if match else None


def _iso_time(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(value)))
    return str(value)
