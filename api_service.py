from __future__ import annotations

import hmac
import logging
import os
import re
import sqlite3
import uuid
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger(__name__)


def _list_aliases_from_client(client_or_factory: Any) -> list[dict[str, Any]]:
    """Load aliases from a client, creating it only when a factory was passed."""
    client = client_or_factory
    if not hasattr(client, "list_aliases") and callable(client):
        client = client()
    return client.list_aliases()


def require_api_key(headers: Mapping[str, str], expected: str | None) -> None:
    if not expected:
        raise PermissionError("UNAUTHORIZED: HME_API_KEY is not configured")
    candidate = _header_value(headers, "X-API-Key") or ""
    if not hmac.compare_digest(candidate, expected):
        raise PermissionError("UNAUTHORIZED: invalid API key")


def ok_response(data: Any, request_id: str | None = None) -> dict[str, Any]:
    return {"ok": True, "data": data, "error": None, "meta": _meta(request_id)}


def error_response(code: str, message: str, request_id: str | None = None) -> dict[str, Any]:
    return {"ok": False, "data": None, "error": {"code": code, "message": message}, "meta": _meta(request_id)}


def list_aliases(client: Any, query: Mapping[str, Any] | None = None, store: Any = None, account_id: str | None = None) -> dict[str, Any]:
    query = query or {}
    validated = _validate_alias_query(query)
    # Preserve the original response shape when no query or persistence layer is requested.
    if not query and store is None:
        return ok_response(_list_aliases_from_client(client))
    cached_total = 0
    force_sync = _truthy_flag(query.get("sync")) or _truthy_flag(query.get("refresh"))
    storage_warning: str | None = None
    if store is not None:
        try:
            account = account_id or "default"
            # Probe the unfiltered cache first.  A filtered query may return zero
            # rows even though the account has cached aliases, and that should not
            # trigger an unnecessary upstream request.
            _, cached_total = store.list_aliases(account_id=account, limit=1, offset=0)
            cache_fresh = True
            ttl_seconds = _alias_cache_ttl_seconds()
            if cached_total and ttl_seconds > 0:
                synced_at = store.alias_cache_last_synced_at(account)
                cache_fresh = _cache_timestamp_is_fresh(synced_at, ttl_seconds)
            if cached_total and not force_sync and cache_fresh:
                aliases, total = store.list_aliases(
                    account_id=account,
                    search=validated["search"],
                    status=validated["status"],
                    sort=validated["sort"],
                    descending=validated["descending"],
                    limit=validated["limit"],
                    offset=validated["offset"],
                )
                return ok_response({"aliases": aliases, "items": aliases, "total": total, "limit": validated["limit"], "offset": validated["offset"]})
        except (AttributeError, TypeError, sqlite3.Error, OSError) as exc:
            # A non-SQLite test double or read-only database falls back to the
            # historical upstream behavior below.
            storage_warning = f"Alias cache read failed: {_safe_message(exc)}"

    upstream = _list_aliases_from_client(client)
    if store is not None:
        try:
            store.save_aliases(upstream, account_id or "default")
            aliases, total = store.list_aliases(
                account_id=account_id,
                search=validated["search"],
                status=validated["status"],
                sort=validated["sort"],
                descending=validated["descending"],
                limit=validated["limit"],
                offset=validated["offset"],
            )
            return ok_response({"aliases": aliases, "items": aliases, "total": total, "limit": validated["limit"], "offset": validated["offset"]})
        except (sqlite3.Error, OSError, AttributeError, TypeError) as exc:
            # The upstream result remains authoritative if a read-only database is unavailable.
            storage_warning = f"Alias cache write failed: {_safe_message(exc)}"
    if storage_warning:
        return ok_response({
            "aliases": upstream,
            "items": upstream,
            "total": len(upstream),
            "limit": validated["limit"],
            "offset": validated["offset"],
            "storageWarning": storage_warning,
        })
    return ok_response(upstream)


def create_alias(client: Any, payload: Mapping[str, Any], store: Any = None, account_id: str | None = None) -> dict[str, Any]:
    label = str(payload.get("label", "")).strip()
    if not label:
        raise ValueError("label is required")
    note = str(payload.get("note", ""))
    idempotency_key = str(payload.get("idempotency_key") or payload.get("idempotencyKey") or "").strip() or None
    task = None
    if store is not None and idempotency_key:
        task = store.create_task("alias_create", account_id=account_id, payload={"label": label, "note": note}, idempotency_key=idempotency_key)
        existing_task = bool(task.pop("_existing", False))
        if task.get("status") == "success":
            result = task.get("result")
            if isinstance(result, Mapping):
                result = dict(result)
                result["task_id"] = task["task_id"]
                return ok_response(result)
            # A successful task without a durable result means the upstream
            # side effect may already exist. Never replay the request because
            # doing so could create a second alias. Keep the task terminal and
            # surface a repairable local consistency error instead.
            message = "completed alias task has no persisted result"
            try:
                store.update_task(
                    task["task_id"],
                    account_id=account_id,
                    error_code="TASK_RESULT_MISSING",
                    error_message=message,
                )
            except Exception:
                pass
            return error_response("TASK_RESULT_MISSING", message)
        # An idempotency key identifies one upstream side effect. Terminal and
        # retry-wait states are durable decisions, so do not replay the
        # upstream request. A running task is still claimable when its lease
        # has expired, which lets a crashed worker be recovered safely.
        if existing_task and task.get("status") in {"failed", "needs_action", "retry_wait"}:
            return ok_response({
                "task_id": task["task_id"],
                "status": task.get("status"),
                "attempts": task.get("attempts", 0),
                "error_code": task.get("error_code"),
                "error_message": task.get("error_message"),
            })
        claimed = store.claim_task(
            "alias_create",
            account_id=account_id,
            payload={"label": label, "note": note},
            task_id=task["task_id"],
        )
        if claimed is None:
            current = store.get_task(task["task_id"], account_id)
            return ok_response({
                "task_id": task["task_id"],
                "status": current.get("status") if current else "missing",
                "attempts": current.get("attempts", 0) if current else 0,
                "error_code": current.get("error_code") if current else None,
                "error_message": current.get("error_message") if current else None,
            })
        if not claimed.get("_claimed", True):
            current = claimed
            if current.get("status") == "success":
                result = current.get("result")
                if isinstance(result, Mapping):
                    result = dict(result)
                    result["task_id"] = current["task_id"]
                    return ok_response(result)
                message = "completed alias task has no persisted result"
                try:
                    store.update_task(
                        current["task_id"],
                        account_id=account_id,
                        error_code="TASK_RESULT_MISSING",
                        error_message=message,
                    )
                except Exception:
                    pass
                return error_response("TASK_RESULT_MISSING", message)
            return ok_response({
                "task_id": current["task_id"],
                "status": current.get("status"),
                "attempts": current.get("attempts", 0),
                "error_code": current.get("error_code"),
                "error_message": current.get("error_message"),
            })
        task = claimed
    try:
        alias = client.create_alias(label=label, note=note)
    except Exception as exc:
        if task and store is not None:
            try:
                store.update_task(
                    task["task_id"],
                    account_id=account_id,
                    expected_status="running",
                    expected_claim_token=task.get("claim_token"),
                    status="failed",
                    error_code=classify_error(exc),
                    error_message=_safe_message(exc),
                    finished_at=_utc_now(),
                )
            except Exception as update_exc:
                LOGGER.warning("failed to persist failed alias task %s: %s", task.get("task_id"), _safe_message(update_exc))
        raise
    storage_warning: str | None = None
    alias_persisted = True
    if store is not None:
        try:
            store.save_aliases([alias], account_id or "default")
        except Exception as exc:
            alias_persisted = False
            storage_warning = f"Alias created upstream, but local persistence failed: {_safe_message(exc)}"
        if task:
            try:
                task_status = "success" if alias_persisted else "needs_action"
                store.update_task(
                    task["task_id"],
                    account_id=account_id,
                    expected_status="running",
                    expected_claim_token=task.get("claim_token"),
                    status=task_status,
                    error_code=None if alias_persisted else "STORAGE_ERROR",
                    error_message=None if alias_persisted else storage_warning,
                    result=alias,
                    finished_at=_utc_now(),
                )
            except Exception as exc:
                detail = f"Task persistence failed: {_safe_message(exc)}"
                storage_warning = f"{storage_warning}; {detail}" if storage_warning else detail
            alias = dict(alias)
            alias["task_id"] = task["task_id"]
    if storage_warning:
        alias = dict(alias)
        alias["storageWarning"] = storage_warning
    return ok_response(alias)


def session_status(source: Any) -> dict[str, Any]:
    if hasattr(source, "status"):
        return ok_response(source.status())
    return ok_response(source.check())


def refresh_session(source: Any) -> dict[str, Any]:
    if hasattr(source, "refresh_via_validate"):
        return ok_response(source.refresh_via_validate())
    return ok_response(source.check())


def import_session(manager: Any, payload: Mapping[str, Any]) -> dict[str, Any]:
    raw_import = payload.get("curl_text")
    if raw_import is None:
        raw_import = payload.get("curlText")
    if raw_import is None:
        raw_import = payload.get("har_text")
    if raw_import is None:
        raw_import = payload.get("text")
    if raw_import is None and payload.get("har") is not None:
        raw_import = payload.get("har")
    if isinstance(raw_import, (dict, list)):
        import json
        raw_import = json.dumps(raw_import, ensure_ascii=False)
    curl_text = str(raw_import or "").strip()
    if not curl_text:
        raise ValueError("curl_text, har, har_text, or text is required")
    from session_import import parse_import_text, save_imported_session

    config = parse_import_text(curl_text)
    save_imported_session(config, Path(manager.config_path), Path(manager.metadata_path))
    manager.reload()
    return ok_response({"imported": True, "region": _region_of(config)})


def _region_of(config: Mapping[str, Any]) -> str:
    from hme import region_for_host

    return region_for_host(str(config.get("host", "")))


def export_aliases_csv(client: Any) -> str:
    from hme import aliases_to_csv
    return aliases_to_csv(client.list_aliases())


def list_mail_folders(client: Any) -> dict[str, Any]:
    return ok_response(client.list_folders())


def list_mail_messages(client: Any, query: Mapping[str, Any]) -> dict[str, Any]:
    limit = _int_param(query, "limit", default=20, minimum=1, maximum=100)
    offset = _int_param(query, "offset", default=0, minimum=0, maximum=None)
    to = str(query.get("to") or "").strip()
    folder = str(query.get("folder") or "").strip()
    if not folder:
        folder = str(client.inbox_folder().get("guid") or "")
    if not folder:
        raise ValueError("folder is required (no inbox folder could be detected)")
    return ok_response(client.list_messages(folder, limit=limit, offset=offset, to=to or None))


def get_mail_message(client: Any, message_guid: str) -> dict[str, Any]:
    if not message_guid.strip():
        raise ValueError("message guid is required")
    return ok_response(client.get_message(message_guid))


def disable_alias(client: Any, anonymous_id: str, store: Any = None, account_id: str | None = None) -> dict[str, Any]:
    _require_alias_ownership(store, anonymous_id, account_id)
    result = client.deactivate_alias(anonymous_id)
    storage_warning: str | None = None
    if store is not None:
        try:
            store.set_alias_active(anonymous_id, False, account_id)
        except Exception as exc:
            storage_warning = f"Alias disabled upstream, but local persistence failed: {_safe_message(exc)}"
    return _alias_mutation_response(result, storage_warning)


def delete_alias(client: Any, anonymous_id: str, store: Any = None, account_id: str | None = None) -> dict[str, Any]:
    _require_alias_ownership(store, anonymous_id, account_id)
    result = client.delete_alias(anonymous_id)
    storage_warning: str | None = None
    if store is not None:
        try:
            store.delete_alias(anonymous_id, account_id)
        except Exception as exc:
            storage_warning = f"Alias deleted upstream, but local persistence failed: {_safe_message(exc)}"
    return _alias_mutation_response(result, storage_warning)


def enable_alias(client: Any, anonymous_id: str, store: Any = None, account_id: str | None = None) -> dict[str, Any]:
    _require_alias_ownership(store, anonymous_id, account_id)
    result = client.activate_alias(anonymous_id)
    storage_warning: str | None = None
    if store is not None:
        try:
            store.set_alias_active(anonymous_id, True, account_id)
        except Exception as exc:
            storage_warning = f"Alias enabled upstream, but local persistence failed: {_safe_message(exc)}"
    return _alias_mutation_response(result, storage_warning)


def _alias_mutation_response(result: Any, storage_warning: str | None) -> dict[str, Any]:
    if not storage_warning:
        return ok_response(result)
    if isinstance(result, Mapping):
        data = {**result, "storageWarning": storage_warning}
    else:
        data = {"result": result, "storageWarning": storage_warning}
    return ok_response(data)


def _require_alias_ownership(store: Any, anonymous_id: str, account_id: str | None) -> None:
    if store is None:
        return
    alias = store.get_alias(str(anonymous_id or "").strip(), account_id)
    if alias is None:
        raise ValueError("alias not found for the current account")


def batch_aliases(client: Any, payload: Mapping[str, Any], store: Any = None, account_id: str | None = None) -> dict[str, Any]:
    ids = payload.get("ids") or payload.get("anonymousIds") or payload.get("anonymous_ids") or []
    if isinstance(ids, str):
        raw_ids = ids.split(",")
    elif isinstance(ids, (list, tuple)):
        raw_ids = list(ids)
    else:
        raw_ids = []
    normalized_ids = [str(raw_id or "").strip() for raw_id in raw_ids]
    if not normalized_ids or any(not anonymous_id for anonymous_id in normalized_ids):
        raise ValueError("ids must be a non-empty array")
    ids = normalized_ids
    action = str(payload.get("action") or "").lower().strip()
    actions = {"enable": enable_alias, "disable": disable_alias, "delete": delete_alias}
    if action not in actions:
        raise ValueError("action must be enable, disable, or delete")
    results, failures = [], []
    for anonymous_id in ids:
        try:
            response = actions[action](client, anonymous_id, store, account_id)
            results.append({"anonymousId": anonymous_id, "ok": True, "data": response["data"]})
        except Exception as exc:
            failures.append({"anonymousId": anonymous_id, "ok": False, "error": {"code": classify_error(exc), "message": _safe_message(exc)}})
    return ok_response({"action": action, "results": results, "failed": failures, "succeeded": len(results), "failedCount": len(failures)})


def alias_summary(manager: Any, anonymous_id: str, account_id: str | None = None) -> dict[str, Any]:
    store = getattr(manager, "store", None)
    if store is not None:
        summary = store.alias_summary(anonymous_id, account_id)
        if summary is not None:
            return ok_response(summary)
    client = manager.get_client() if hasattr(manager, "get_client") else manager
    for alias in client.list_aliases():
        if str(alias.get("anonymousId") or alias.get("anonymous_id") or "") == anonymous_id:
            return ok_response(alias)
    raise ValueError("alias not found")


def list_tasks(manager: Any, query: Mapping[str, Any], account_id: str | None = None) -> dict[str, Any]:
    store = getattr(manager, "store", None)
    if store is None:
        return ok_response([])
    tasks = store.list_tasks(
        limit=_int_param(query, "limit", 50, 1, 100),
        status=str(query.get("status") or "") or None,
        task_type=str(query.get("type") or query.get("task_type") or "") or None,
        account_id=account_id,
    )
    return ok_response([_public_task(task) for task in tasks])


def task_detail(manager: Any, task_id: str, account_id: str | None = None) -> dict[str, Any]:
    store = getattr(manager, "store", None)
    if store is None:
        raise ValueError("task not found")
    task = store.task_detail(task_id, account_id)
    if task is None:
        raise ValueError("task not found")
    return ok_response(_public_task(task))


_PRIVATE_TASK_FIELDS = {"claim_token", "lease_expires_at"}


def _public_task(task: Mapping[str, Any]) -> dict[str, Any]:
    """Serialize a task for API consumers without exposing worker claims."""
    def clean(value: Any) -> Any:
        if isinstance(value, Mapping):
            return {
                key: clean(nested)
                for key, nested in value.items()
                if not isinstance(key, str) or (key not in _PRIVATE_TASK_FIELDS and not key.startswith("_"))
            }
        if isinstance(value, (list, tuple)):
            return [clean(item) for item in value]
        return value

    return clean(task)


def auto_refresh_status(manager: Any) -> dict[str, Any]:
    import auto_refresh
    return ok_response(auto_refresh.status(manager))


def _int_param(query: Mapping[str, Any], name: str, default: int, minimum: int, maximum: int | None) -> int:
    raw = query.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = int(str(raw).strip())
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


def _cursor_offset(query: Mapping[str, Any]) -> int:
    raw = query.get("cursor")
    if raw:
        from storage import decode_cursor
        return decode_cursor(str(raw))
    return _int_param(query, "offset", 0, 0, None)


def _truthy_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _alias_cache_ttl_seconds() -> int:
    raw = os.environ.get("HME_ALIAS_CACHE_TTL_SECONDS", "0")
    try:
        return max(0, int(str(raw).strip() or "0"))
    except (TypeError, ValueError):
        return 0


def _cache_timestamp_is_fresh(timestamp: str | None, ttl_seconds: int) -> bool:
    if ttl_seconds <= 0:
        return True
    if not timestamp:
        return False
    try:
        parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
    except ValueError:
        return False
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    age = (datetime.now(timezone.utc) - parsed).total_seconds()
    return age < ttl_seconds


def _validate_alias_query(query: Mapping[str, Any]) -> dict[str, Any]:
    status = str(query.get("status") or "").strip().lower() or None
    if status not in {None, "active", "enabled", "inactive", "disabled"}:
        raise ValueError("status must be active or inactive")
    sort = str(query.get("sort") or "created").strip()
    if sort not in {"created", "createdAt", "lastReceived", "updated", "address"}:
        raise ValueError("sort is invalid")
    direction = str(query.get("order") or query.get("direction") or "desc").strip().lower()
    if direction not in {"asc", "desc"}:
        raise ValueError("order must be asc or desc")
    return {
        "limit": _int_param(query, "limit", 50, 1, 100),
        "offset": _cursor_offset(query),
        "search": str(query.get("search") or query.get("q") or "").strip() or None,
        "status": status,
        "sort": sort,
        "descending": direction == "desc",
    }


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def classify_error(error: Exception | str) -> str:
    text = str(error).lower()
    if "timeout" in text:
        return "network_timeout"
    if any(marker in text for marker in ("invalid session", "invalid token", "malformed session", "invalid cookie")):
        return "session_invalid"
    if "401" in text or "421" in text or "expired" in text or "invalid global session" in text:
        return "session_expired"
    if "403" in text or "permission" in text or "forbidden" in text:
        return "permission_denied"
    if "429" in text or "retry-after" in text or "rate" in text:
        return "rate_limited"
    if "malformed" in text or "curl" in text or "har" in text:
        return "malformed_import"
    if "network" in text or "connection" in text or "503" in text:
        return "upstream_unavailable"
    return "unknown"


def _safe_message(error: Exception | str) -> str:
    text = str(error).replace("\r", " ").replace("\n", " ").strip()
    if re.search(r"(?i)\bcurl\s+", text) or re.search(r"(?i)\bhar\b", text):
        return "request import or upstream request failed"
    text = re.sub(r"(?i)(https?://)([^/@\s]+):([^/@\s]+)@", r"\1<redacted>@", text)
    text = re.sub(
        r"(?i)(?<![a-z0-9_-])([\"']?(?:cookie|authorization|x-apple-[a-z0-9-]+|token|secret|password|session|key)[\"']?)\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^,;\]}\r\n]+)",
        r"\1=<redacted>",
        text,
    )
    text = re.sub(r"(?i)([?&](?:token|secret|password|authorization|cookie)=)[^&#\s]+", r"\1<redacted>", text)
    return text[:240] or "request failed"


def _header_value(headers: Mapping[str, str], name: str) -> str | None:
    value = headers.get(name)
    if value is not None:
        return str(value)
    lowered = name.lower()
    for key, candidate in headers.items():
        if str(key).lower() == lowered:
            return str(candidate)
    return None


def _meta(request_id: str | None) -> dict[str, Any]:
    # Direct helper callers retain the historical envelope. HTTP dispatch adds
    # the richer tracing fields below.
    base: dict[str, Any] = {"service": "hme-manager", "version": "1", "requestId": request_id}
    if request_id is not None:
        base.update({"server_time": _utc_now(), "request_id": request_id, "next_cursor": None})
    return base
