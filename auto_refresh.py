"""Persistent keep-alive worker for an imported iCloud session.

The worker never receives Apple credentials. It only validates the explicitly
imported session and records scheduling state, errors, and retry backoff.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Any, Mapping

from hme import HmeError
from api_service import _safe_message

DEFAULT_INTERVAL_SECONDS = 600
MIN_INTERVAL_SECONDS = 300
_POLL_SECONDS = 30
_AUTH_ERROR_MARKERS = ("http 401", "http 403", "http 421")
_BACKOFF_SECONDS = (120, 240, 480, 960, 1800)

_STOP = threading.Event()
_THREAD: threading.Thread | None = None
LOGGER = logging.getLogger(__name__)


def config_path(manager: Any) -> Path:
    return Path(manager.state_dir) / "auto-refresh.json"


def defaults() -> dict[str, Any]:
    return {
        "accountId": None,
        "enabled": True,
        "intervalSeconds": DEFAULT_INTERVAL_SECONDS,
        "lastRunAt": None,
        "lastSuccessAt": None,
        "lastDisabledAt": None,
        "lastError": None,
        "lastErrorAt": None,
        "lastErrorCode": None,
        "disabledReason": None,
        "failureCount": 0,
        "retryAfter": None,
        "refreshAfter": None,
        "nextRefreshAt": None,
        "lastRetryAfterSeconds": None,
    }


def _store(manager: Any) -> Any:
    return getattr(manager, "store", None)


def _account_id(manager: Any) -> str:
    return str(getattr(manager, "account_id", None) or "default")


def _parse_bool(value: Any, default: bool = False) -> bool:
    """Parse booleans from JSON, form/query strings, and environment-style values."""
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    normalized = str(value).strip().lower()
    if normalized in {"1", "true", "yes", "on", "y", "t"}:
        return True
    if normalized in {"0", "false", "no", "off", "n", "f", ""}:
        return False
    return default


def _normalize(config: Mapping[str, Any] | None) -> dict[str, Any]:
    merged = {**defaults(), **dict(config or {})}
    try:
        merged["intervalSeconds"] = max(MIN_INTERVAL_SECONDS, int(merged.get("intervalSeconds") or DEFAULT_INTERVAL_SECONDS))
    except (TypeError, ValueError):
        merged["intervalSeconds"] = DEFAULT_INTERVAL_SECONDS
    merged["enabled"] = _parse_bool(merged.get("enabled"), False)
    try:
        merged["failureCount"] = max(0, int(merged.get("failureCount") or 0))
    except (TypeError, ValueError):
        merged["failureCount"] = 0
    return merged


def load_config(manager: Any) -> dict[str, Any]:
    data: dict[str, Any] = {}
    warnings: list[str] = []
    account_id = _account_id(manager)
    store = _store(manager)
    if store is not None:
        try:
            loaded = store.load_auto_refresh(_account_id(manager))
            if isinstance(loaded, dict):
                data.update(loaded)
        except Exception as exc:
            warnings.append(f"auto-refresh SQLite read failed: {_safe_message(exc)}")
    path = config_path(manager)
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                # SQLite is authoritative once it contains a configuration.
                if not data:
                    file_account_id = loaded.get("accountId")
                    if file_account_id in (None, ""):
                        if account_id == "default":
                            data.update(loaded)
                            warnings.append("auto-refresh JSON has no accountId and is treated as legacy default-account data")
                        else:
                            warnings.append("auto-refresh JSON has no accountId and was ignored for the current account")
                    elif str(file_account_id).strip() == account_id:
                        data.update(loaded)
                    else:
                        warnings.append("auto-refresh JSON belongs to a different account")
        except (OSError, json.JSONDecodeError) as exc:
            warnings.append(f"auto-refresh JSON read failed: {_safe_message(exc)}")
    normalized = _normalize(data)
    normalized["accountId"] = account_id
    if warnings:
        normalized["storageWarning"] = "; ".join(warnings)
    return normalized


def save_config(config: Mapping[str, Any], manager: Any) -> dict[str, Any]:
    merged = _normalize(config)
    merged["accountId"] = _account_id(manager)
    merged.pop("storageWarning", None)
    warnings: list[str] = []
    store = _store(manager)
    if store is not None:
        try:
            store.save_auto_refresh(_account_id(manager), merged)
        except Exception as exc:
            warnings.append(f"auto-refresh SQLite write failed: {_safe_message(exc)}")
    path = config_path(manager)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        warnings.append(f"auto-refresh JSON write failed: {_safe_message(exc)}")
    if warnings:
        result = dict(merged)
        result["storageWarning"] = "; ".join(warnings)
        return result
    return merged


def status(manager: Any) -> dict[str, Any]:
    config = load_config(manager)
    config["workerRunning"] = _THREAD is not None and _THREAD.is_alive()
    now = time.time()
    next_at = _as_float(config.get("nextRefreshAt"))
    if config.get("enabled"):
        if next_at is None:
            last_run = _as_float(config.get("lastRunAt"))
            next_at = last_run + config["intervalSeconds"] if last_run else now + config["intervalSeconds"]
        config["remainingSeconds"] = max(0, int(round(next_at - now)))
        config["nextRunAt"] = next_at
        config["nextRefreshAt"] = next_at
    else:
        config["remainingSeconds"] = None
        config["nextRunAt"] = None
    config["serverNow"] = now
    # Keep the historical Unix timestamps above while exposing stable UTC ISO
    # timestamps for API consumers and logs.
    config["server_time"] = _iso(now)
    config["next_run_at"] = _iso(next_at)
    config["next_refresh_at"] = _iso(next_at)
    config["refresh_after"] = _iso(_as_float(config.get("refreshAfter")))
    config["last_success_at"] = _iso(_as_float(config.get("lastSuccessAt")))
    config["last_error_at"] = _iso(_as_float(config.get("lastErrorAt")))
    return config


def update(payload: Mapping[str, Any], manager: Any) -> dict[str, Any]:
    current = load_config(manager)
    if "enabled" in payload:
        current["enabled"] = _parse_bool(payload.get("enabled"), bool(current.get("enabled")))
        if current["enabled"]:
            current.update({"disabledReason": None, "lastDisabledAt": None, "lastError": None, "lastErrorCode": None, "failureCount": 0, "refreshAfter": None})
            current["nextRefreshAt"] = time.time() + int(current.get("intervalSeconds") or DEFAULT_INTERVAL_SECONDS)
    if "intervalSeconds" in payload:
        current["intervalSeconds"] = payload.get("intervalSeconds")
        if current.get("enabled"):
            current["nextRefreshAt"] = time.time() + max(MIN_INTERVAL_SECONDS, int(payload.get("intervalSeconds") or DEFAULT_INTERVAL_SECONDS))
    return save_config(current, manager)


def disable(reason: str, manager: Any, code: str = "session_expired") -> dict[str, Any]:
    current = load_config(manager)
    now = time.time()
    safe_reason = _safe_message(reason)
    current.update({"enabled": False, "lastDisabledAt": now, "disabledReason": safe_reason, "lastError": safe_reason, "lastErrorCode": code, "lastErrorAt": now, "refreshAfter": None, "nextRefreshAt": None})
    return save_config(current, manager)


def _requires_disable(session_status: dict[str, Any]) -> tuple[str, str] | None:
    if not isinstance(session_status, dict):
        return None
    if session_status.get("needsReauth") or session_status.get("refreshRejected"):
        code = str(session_status.get("lastErrorCode") or "session_expired")
        return str(session_status.get("lastError") or "session requires re-import"), code
    error = str(session_status.get("lastError") or "")
    error_lower = error.lower()
    if any(marker in error_lower for marker in _AUTH_ERROR_MARKERS):
        return error, "session_expired"
    return None


def _requires_retry(session_status: dict[str, Any]) -> tuple[str, str] | None:
    if not isinstance(session_status, dict):
        return None
    if session_status.get("needsReauth") or session_status.get("refreshRejected"):
        return None
    code = str(session_status.get("lastErrorCode") or "").lower()
    if code in {"rate_limited", "network_timeout", "upstream_unavailable", "unknown"}:
        return str(session_status.get("lastError") or "session check temporarily failed"), code
    return None


def _retry_after_seconds(error: Any) -> int | None:
    value = getattr(error, "retry_after", None)
    if value is None:
        value = getattr(error, "retry_after_seconds", None)
    if value is None and isinstance(error, Mapping):
        value = error.get("retryAfterSeconds") or error.get("retryAfter") or error.get("retry_after")
    try:
        return max(0, int(float(value))) if value is not None else None
    except (TypeError, ValueError):
        return None


def _classify(error: Any) -> str:
    try:
        from icloud_web_session import classify_session_error
        return classify_session_error(error)
    except Exception:
        text = str(error).lower()
        if "timeout" in text:
            return "network_timeout"
        if "429" in text or "rate" in text:
            return "rate_limited"
        if "503" in text or "network" in text or "connection" in text:
            return "upstream_unavailable"
        return "unknown"


def _backoff(failure_count: int, retry_after: int | None = None) -> int:
    index = min(max(1, int(failure_count)) - 1, len(_BACKOFF_SECONDS) - 1)
    return max(_BACKOFF_SECONDS[index], retry_after or 0)


def run_once(manager: Any) -> dict[str, Any]:
    now = time.time()
    config = load_config(manager)
    task = None
    store = _store(manager)
    if store is not None:
        try:
            task = store.claim_task(
                "session_refresh",
                account_id=_account_id(manager),
                payload={"source": "auto_refresh"},
            )
            if not task.get("_claimed", True):
                # Another worker owns this account's refresh task. Returning
                # the durable state lets callers observe the in-flight task
                # without issuing a second upstream session check.
                summary = {key: value for key, value in task.items() if not key.startswith("_")}
                return {"autoRefresh": config, "session": None, "task": summary, "skipped": True}
        except Exception:
            task = None
    config["lastRunAt"] = now
    try:
        session_status = manager.check()
        reason_info = _requires_disable(session_status)
        if reason_info:
            reason, code = reason_info
            result = {"autoRefresh": disable(reason, manager, code), "session": session_status}
            _finish_task(store, task, "needs_action", code, reason, result)
            return result
        retry_info = _requires_retry(session_status)
        if retry_info:
            reason, code = retry_info
            retry_error = {
                "lastError": reason,
                "retryAfterSeconds": session_status.get("retryAfterSeconds"),
            }
            result = _record_retry(manager, config, task, retry_error, code)
            result["session"] = session_status
            return result
        config.update({"lastSuccessAt": now, "lastError": None, "lastErrorCode": None, "disabledReason": None, "failureCount": 0, "refreshAfter": None, "lastRetryAfterSeconds": None, "nextRefreshAt": now + int(config["intervalSeconds"])})
        saved = save_config(config, manager)
        result = {"autoRefresh": saved, "session": session_status}
        _finish_task(store, task, "success", None, None, result)
        return result
    except HmeError as exc:
        reason = _safe_message(exc)
        code = _classify(exc)
        if any(marker in str(exc).lower() for marker in _AUTH_ERROR_MARKERS) or code in {"session_expired", "session_invalid", "permission_denied"}:
            result = {"autoRefresh": disable(reason, manager, code), "session": None}
            _finish_task(store, task, "needs_action", code, reason, result)
            return result
        return _record_retry(manager, config, task, exc, code)
    except Exception as exc:
        # A worker failure must still transition the task out of ``running``.
        # It is recorded with the same backoff policy as HmeError failures.
        return _record_retry(manager, config, task, exc, _classify(exc))


def _record_retry(manager: Any, config: dict[str, Any], task: dict[str, Any] | None, error: Exception, code: str) -> dict[str, Any]:
    now = time.time()
    failures = int(config.get("failureCount") or 0) + 1
    retry_after = _retry_after_seconds(error)
    wait = _backoff(failures, retry_after)
    raw_reason = error.get("lastError") if isinstance(error, Mapping) else error
    reason = _safe_message(raw_reason or error)
    config.update({"failureCount": failures, "lastError": reason[:500], "lastErrorCode": code, "lastErrorAt": now, "refreshAfter": now + wait, "nextRefreshAt": now + wait, "lastRetryAfterSeconds": retry_after})
    saved = save_config(config, manager)
    result = {"autoRefresh": saved, "session": None}
    _finish_task(_store(manager), task, "retry_wait", code, reason, result, next_action_at=_iso(now + wait))
    return result


def _finish_task(store: Any, task: dict[str, Any] | None, status: str, code: str | None, message: str | None, result: Any, next_action_at: str | None = None) -> None:
    if store is None or not task:
        return
    try:
        safe_message = _safe_message(message) if message else None
        store.update_task(
            task["task_id"],
            expected_status="running",
            account_id=task.get("account_id"),
            expected_claim_token=task.get("claim_token"),
            status=status,
            error_code=code,
            error_message=safe_message,
            result=result,
            finished_at=_iso(time.time()),
            next_action_at=next_action_at,
        )
    except Exception as exc:
        # A failed terminal transition must remain observable. Keep the
        # worker alive, but never put cookies, tokens, or request bodies in
        # the log message.
        LOGGER.warning("auto-refresh task %s state update failed: %s", task.get("task_id"), _safe_message(exc))


def _loop(manager: Any) -> None:
    while not _STOP.is_set():
        try:
            config = load_config(manager)
            if config.get("enabled"):
                next_at = _as_float(config.get("nextRefreshAt"))
                if next_at is None or time.time() >= next_at:
                    run_once(manager)
        except Exception as exc:
            LOGGER.warning("auto-refresh worker error: %s", _safe_message(exc))
        _STOP.wait(_POLL_SECONDS)


def start_worker(manager: Any) -> None:
    global _THREAD
    if _THREAD is not None and _THREAD.is_alive():
        return
    _STOP.clear()
    _THREAD = threading.Thread(target=_loop, args=(manager,), name="hme-auto-refresh", daemon=True)
    _THREAD.start()


def stop_worker() -> None:
    _STOP.set()
    if _THREAD is not None:
        _THREAD.join(timeout=5)


def _as_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _iso(value: float | None) -> str | None:
    if value is None:
        return None
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(value))
