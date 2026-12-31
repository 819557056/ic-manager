"""HTTP entry point: serves the workbench UI and the /v1 JSON API.

Routing is declarative (see ROUTES): each entry maps method + path pattern to
a handler taking (manager, body, query, params). Adding an endpoint means
adding one line here plus a handler in api_service.py.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import uuid
from pathlib import Path
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from typing import Any, Callable, Mapping
from urllib.parse import parse_qs, parse_qsl, unquote, urlencode, urlparse, urlunsplit

import auto_refresh
from api_service import (
    create_alias,
    alias_summary,
    auto_refresh_status,
    batch_aliases,
    delete_alias,
    disable_alias,
    enable_alias,
    error_response,
    export_aliases_csv,
    get_mail_message,
    import_session,
    list_aliases,
    list_tasks,
    list_mail_folders,
    list_mail_messages,
    ok_response,
    refresh_session,
    require_api_key,
    session_status,
    task_detail,
)
# _safe_message is deliberately reused here so HTTP-level errors follow the
# same redaction rules as task and batch-operation errors.
from api_service import _safe_message
from hme import HmeError
from icloud_web_session import ICloudSessionManager


MAX_REQUEST_BODY_BYTES = 1024 * 1024
PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_runtime_path(value: str | Path | None, default: str) -> Path:
    """Resolve local runtime paths relative to the application directory.

    Docker deployments commonly use POSIX paths such as ``/data/state`` even
    when the development environment is Windows, so preserve those paths as
    supplied instead of treating them as project-relative values.
    """
    raw = str(value or default).strip()
    path = Path(raw).expanduser()
    if path.is_absolute() or raw.startswith(("/", "\\\\")):
        return path
    return (PROJECT_ROOT / path).resolve()


def _resolve_config_path(value: str | Path | None) -> Path:
    path = _resolve_runtime_path(value, "hme-config.json")
    legacy_data_path = (PROJECT_ROOT / "data" / "hme-config.json").resolve()
    root_config_path = (PROJECT_ROOT / "hme-config.json").resolve()
    # Older local sessions were imported into the project root while .env
    # later pointed at data/hme-config.json. Keep that existing session usable
    # without moving or overwriting the user's config file.
    if path == legacy_data_path and not path.exists() and root_config_path.exists():
        return root_config_path
    return path


def load_dotenv(path: str | Path, env: dict[str, str] | None = None) -> None:
    """Load simple KEY=VALUE entries without overriding the process environment.

    The project intentionally has no third-party dependencies, so startup cannot
    rely on python-dotenv. Existing environment variables take precedence, which
    also keeps Docker/Render configuration authoritative over a local .env file.
    """
    target = os.environ if env is None else env
    dotenv_path = Path(path)
    if not dotenv_path.is_file():
        return

    for line in dotenv_path.read_text(encoding="utf-8-sig").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("export "):
            entry = entry[7:].lstrip()
        if "=" not in entry:
            continue
        key, value = entry.split("=", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) or key in target:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            # In unquoted values, a whitespace-prefixed # starts a comment.
            value = re.split(r"\s+#", value, maxsplit=1)[0].rstrip()
        target[key] = value


def create_manager_from_env(env: Mapping[str, str] | None = None) -> ICloudSessionManager:
    env = os.environ if env is None else env
    return ICloudSessionManager(
        state_dir=_resolve_runtime_path(env.get("HME_STATE_DIR"), "state"),
        config_path=_resolve_config_path(env.get("ICLOUD_HME_CONFIG")),
    )


RUNTIME_ENV = dict(os.environ)
load_dotenv(Path(__file__).resolve().parent / ".env", RUNTIME_ENV)
# Manager construction touches the state directory and opens SQLite.  Keep it
# lazy so importing routing helpers has no filesystem side effects.
MANAGER: ICloudSessionManager | None = None


def get_manager() -> ICloudSessionManager:
    global MANAGER
    if MANAGER is None:
        MANAGER = create_manager_from_env(RUNTIME_ENV)
    return MANAGER

STATIC_DIR = PROJECT_ROOT / "static"


def _read_static(name: str) -> str:
    return (STATIC_DIR / name).read_text(encoding="utf-8")


def render_index() -> str:
    return _read_static("index.html")


def health_payload() -> dict[str, Any]:
    return ok_response({"status": "ok"})


def is_api_path(path: str) -> bool:
    return urlparse(path).path.startswith("/v1/")


_SENSITIVE_QUERY_KEY = re.compile(r"(?:token|secret|cookie|authorization|api[_-]?key|password|credential|session)", re.IGNORECASE)


def _safe_request_target(target: object) -> str:
    """Return a request target suitable for access logs without secrets."""
    parsed = urlparse(str(target or ""))
    safe_query: list[tuple[str, str]] = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        safe_query.append((key, "[redacted]" if _SENSITIVE_QUERY_KEY.search(key) else value[:200]))
    return urlunsplit(("", "", parsed.path or "/", urlencode(safe_query), ""))


def _safe_request_line(request_line: object) -> str:
    """Redact the URL inside an HTTP request line before it reaches logs."""
    text = str(request_line or "")
    parts = text.split(" ", 2)
    if len(parts) < 2:
        return text
    parts[1] = _safe_request_target(parts[1])
    return " ".join(parts)


# ---------- /v1 route handlers ----------

Handler = Callable[[Any, dict[str, Any], dict[str, str], dict[str, str]], dict[str, Any]]


def _h_session_status(manager, body, query, params):
    return session_status(manager)


def _h_session_refresh(manager, body, query, params):
    return refresh_session(manager)


def _h_session_import(manager, body, query, params):
    return import_session(manager, body)


def _h_auto_refresh_get(manager, body, query, params):
    return ok_response(auto_refresh.status(manager))


def _h_auto_refresh_update(manager, body, query, params):
    return ok_response(auto_refresh.update(body, manager))


def _h_auto_refresh_run(manager, body, query, params):
    return ok_response(auto_refresh.run_once(manager))


def _h_auto_refresh_status(manager, body, query, params):
    return auto_refresh_status(manager)


def _h_aliases_list(manager, body, query, params):
    return list_aliases(lambda: manager.get_client(), query, getattr(manager, "store", None), getattr(manager, "account_id", None))


def _h_aliases_export(manager, body, query, params):
    return ok_response(export_aliases_csv(manager.get_client()))


def _h_aliases_create(manager, body, query, params):
    return create_alias(manager.get_client(), body, getattr(manager, "store", None), getattr(manager, "account_id", None))


def _h_aliases_batch(manager, body, query, params):
    return batch_aliases(manager.get_client(), body, getattr(manager, "store", None), getattr(manager, "account_id", None))


def _h_alias_summary(manager, body, query, params):
    return alias_summary(manager, unquote(params["anonymousId"]), getattr(manager, "account_id", None))


def _h_tasks_list(manager, body, query, params):
    return list_tasks(manager, query, getattr(manager, "account_id", None))


def _h_task_detail(manager, body, query, params):
    return task_detail(manager, unquote(params["taskId"]), getattr(manager, "account_id", None))


def _h_alias_disable(manager, body, query, params):
    return disable_alias(manager.get_client(), unquote(params["anonymousId"]), getattr(manager, "store", None), getattr(manager, "account_id", None))


def _h_alias_enable(manager, body, query, params):
    return enable_alias(manager.get_client(), unquote(params["anonymousId"]), getattr(manager, "store", None), getattr(manager, "account_id", None))


def _h_alias_delete(manager, body, query, params):
    return delete_alias(manager.get_client(), unquote(params["anonymousId"]), getattr(manager, "store", None), getattr(manager, "account_id", None))


def _h_mail_folders(manager, body, query, params):
    return list_mail_folders(manager.get_mail_client())


def _h_mail_messages(manager, body, query, params):
    return list_mail_messages(manager.get_mail_client(), query)


def _h_mail_message(manager, body, query, params):
    return get_mail_message(manager.get_mail_client(), unquote(params["guid"]))


ROUTES: tuple[tuple[str, re.Pattern[str], Handler], ...] = (
    ("GET", re.compile(r"^/v1/session/status$"), _h_session_status),
    ("POST", re.compile(r"^/v1/session/refresh$"), _h_session_refresh),
    ("POST", re.compile(r"^/v1/session/import$"), _h_session_import),
    ("GET", re.compile(r"^/v1/auto-refresh$"), _h_auto_refresh_get),
    ("POST", re.compile(r"^/v1/auto-refresh$"), _h_auto_refresh_update),
    ("POST", re.compile(r"^/v1/auto-refresh/run$"), _h_auto_refresh_run),
    ("GET", re.compile(r"^/v1/auto-refresh/status$"), _h_auto_refresh_status),
    ("GET", re.compile(r"^/v1/aliases$"), _h_aliases_list),
    ("GET", re.compile(r"^/v1/aliases/export\.csv$"), _h_aliases_export),
    ("POST", re.compile(r"^/v1/aliases$"), _h_aliases_create),
    ("POST", re.compile(r"^/v1/aliases/batch$"), _h_aliases_batch),
    ("GET", re.compile(r"^/v1/aliases/(?P<anonymousId>[^/]+)/summary$"), _h_alias_summary),
    ("POST", re.compile(r"^/v1/aliases/(?P<anonymousId>[^/]+)/disable$"), _h_alias_disable),
    ("POST", re.compile(r"^/v1/aliases/(?P<anonymousId>[^/]+)/enable$"), _h_alias_enable),
    ("POST", re.compile(r"^/v1/aliases/(?P<anonymousId>[^/]+)/delete$"), _h_alias_delete),
    ("GET", re.compile(r"^/v1/tasks$"), _h_tasks_list),
    ("GET", re.compile(r"^/v1/tasks/(?P<taskId>[^/]+)$"), _h_task_detail),
    ("GET", re.compile(r"^/v1/mail/folders$"), _h_mail_folders),
    ("GET", re.compile(r"^/v1/mail/messages$"), _h_mail_messages),
    ("GET", re.compile(r"^/v1/mail/messages/(?P<guid>[^/]+)$"), _h_mail_message),
)


def dispatch_private_api(
    method: str,
    path: str,
    headers: Mapping[str, str],
    body: bytes,
    manager: ICloudSessionManager,
    api_key: str | None,
) -> tuple[HTTPStatus, dict[str, Any]]:
    parsed = urlparse(path)
    query = {key: values[0] for key, values in parse_qs(parsed.query).items() if values}
    request_id = "req_" + uuid.uuid4().hex[:16]
    try:
        require_api_key(headers, api_key)
    except PermissionError:
        return HTTPStatus.UNAUTHORIZED, error_response("UNAUTHORIZED", "invalid API key", request_id=request_id)
    try:
        for route_method, pattern, handler in ROUTES:
            if route_method != method:
                continue
            match = pattern.match(parsed.path)
            if match is None:
                continue
            payload = _json_body(body) if method == "POST" else {}
            response = handler(manager, payload, query, match.groupdict())
            response.setdefault("meta", {}).update({"server_time": __import__("api_service")._utc_now(), "request_id": request_id, "next_cursor": _next_cursor(response, query)})
            return HTTPStatus.OK, response
        return HTTPStatus.NOT_FOUND, error_response("NOT_FOUND", "not found", request_id=request_id)
    except json.JSONDecodeError:
        return HTTPStatus.BAD_REQUEST, error_response("BAD_REQUEST", "invalid JSON body", request_id=request_id)
    except ValueError as exc:
        return HTTPStatus.BAD_REQUEST, error_response("BAD_REQUEST", _safe_message(exc), request_id=request_id)
    except HmeError as exc:
        code, status = _hme_error_code_and_status(str(exc))
        return status, error_response(code, _safe_message(exc), request_id=request_id)
    except PermissionError:
        return HTTPStatus.INTERNAL_SERVER_ERROR, error_response("STORAGE_ERROR", "storage operation failed", request_id=request_id)
    except (sqlite3.Error, OSError):
        return HTTPStatus.INTERNAL_SERVER_ERROR, error_response("STORAGE_ERROR", "storage operation failed", request_id=request_id)
    except Exception:
        # Never send arbitrary exception text to the browser. The request ID
        # gives operators a stable value to correlate with server-side logs.
        return HTTPStatus.INTERNAL_SERVER_ERROR, error_response("INTERNAL_ERROR", "internal server error", request_id=request_id)


def _next_cursor(response: Mapping[str, Any], query: Mapping[str, str]) -> str | None:
    data = response.get("data") if isinstance(response, Mapping) else None
    if not isinstance(data, Mapping) or "total" not in data:
        return None
    try:
        offset = int(data.get("offset") or 0)
        limit = int(data.get("limit") or 0)
        total = int(data.get("total") or 0)
    except (TypeError, ValueError):
        return None
    if limit <= 0 or offset + limit >= total:
        return None
    from storage import encode_cursor
    return encode_cursor(offset + limit)


def _json_body(body: bytes) -> dict[str, Any]:
    if not body:
        return {}
    payload = json.loads(body.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("JSON body must be an object")
    return payload


def _hme_error_code_and_status(message: str) -> tuple[str, HTTPStatus]:
    lowered = str(message).lower()
    if any(marker in lowered for marker in ("session_config_invalid", "invalid config", "malformed config")):
        return "CONFIG_INVALID", HTTPStatus.UNPROCESSABLE_ENTITY
    if any(marker in lowered for marker in ("session_config_unreadable", "config permission", "config unreadable")):
        return "CONFIG_UNREADABLE", HTTPStatus.INTERNAL_SERVER_ERROR
    if any(marker in lowered for marker in ("storage_error", "storage operation failed", "persistence failed")):
        return "STORAGE_ERROR", HTTPStatus.INTERNAL_SERVER_ERROR
    if "尚未匯入" in message or "missing required config" in lowered or "config file not found" in lowered:
        return "SESSION_MISSING", HTTPStatus.CONFLICT
    if "http 401" in lowered or "http 421" in lowered:
        return "SESSION_EXPIRED", HTTPStatus.CONFLICT
    if "http 403" in lowered or "permission" in lowered or "forbidden" in lowered:
        return "PERMISSION_DENIED", HTTPStatus.FORBIDDEN
    if any(marker in lowered for marker in ("invalid token", "invalid session", "malformed session", "invalid cookie")):
        return "SESSION_INVALID", HTTPStatus.CONFLICT
    return "ICLOUD_ERROR", HTTPStatus.BAD_GATEWAY


class HmeWebHandler(BaseHTTPRequestHandler):
    server_version = "HmeWeb/0.2"

    def do_GET(self) -> None:
        try:
            if self.path == "/health":
                self._json(health_payload())
                return
            if is_api_path(self.path):
                status, payload = dispatch_private_api(
                    "GET",
                    self.path,
                    self.headers,
                    b"",
                    get_manager(),
                    RUNTIME_ENV.get("HME_API_KEY"),
                )
                self._json(payload, status=status)
                return
            if self.path == "/" or self.path.startswith("/?"):
                self._html(render_index())
                return
            # Browser cache-busting parameters belong to the URL query and
            # must not be treated as part of the whitelisted asset name.
            static_path = urlparse(self.path).path
            if static_path.startswith("/static/"):
                self._serve_static(static_path[len("/static/"):])
                return
            if self.path == "/favicon.ico":
                self._send(HTTPStatus.NO_CONTENT, b"", "text/plain")
                return
            self._json(error_response("NOT_FOUND", "not found"), status=HTTPStatus.NOT_FOUND)
        except HmeError as exc:
            code, status = _hme_error_code_and_status(str(exc))
            self._json(error_response(code, _safe_message(exc)), status=status)
        except Exception:
            self._json(error_response("INTERNAL_ERROR", "internal server error"), status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        try:
            if is_api_path(self.path):
                status, payload = dispatch_private_api(
                    "POST",
                    self.path,
                    self.headers,
                    self._read_body(),
                    get_manager(),
                    RUNTIME_ENV.get("HME_API_KEY"),
                )
                self._json(payload, status=status)
                return
            self._json(error_response("NOT_FOUND", "not found"), status=HTTPStatus.NOT_FOUND)
        except HmeError as exc:
            code, status = _hme_error_code_and_status(str(exc))
            self._json(error_response(code, _safe_message(exc)), status=status)
        except json.JSONDecodeError:
            self._json(error_response("BAD_REQUEST", "invalid JSON body"), status=HTTPStatus.BAD_REQUEST)
        except ValueError as exc:
            self._json(error_response("BAD_REQUEST", _safe_message(exc)), status=HTTPStatus.BAD_REQUEST)
        except Exception:
            self._json(error_response("INTERNAL_ERROR", "internal server error"), status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_message(self, format: str, *args: object) -> None:
        safe_args = list(args)
        # BaseHTTPRequestHandler passes the complete request line as args[0]
        # and the response status as args[1]. Redacting args[1] corrupts the
        # status code while leaving query-string credentials in the log.
        if safe_args:
            safe_args[0] = _safe_request_line(safe_args[0])
        print("%s - %s" % (self.address_string(), format % tuple(safe_args)))

    def _read_body(self) -> bytes:
        raw_length = self.headers.get("Content-Length", "0") or "0"
        try:
            length = int(raw_length)
        except (TypeError, ValueError) as exc:
            raise ValueError("Content-Length must be an integer") from exc
        if length < 0:
            raise ValueError("Content-Length must not be negative")
        if length > MAX_REQUEST_BODY_BYTES:
            raise ValueError("request body is too large")
        return self.rfile.read(length)

    def _json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _html(self, content: str) -> None:
        self._send(HTTPStatus.OK, content.encode("utf-8"), "text/html; charset=utf-8")

    STATIC_CONTENT_TYPES = {
        "app.css": "text/css; charset=utf-8",
        "app.js": "text/javascript; charset=utf-8",
        "logo.svg": "image/svg+xml",
    }

    def _serve_static(self, name: str) -> None:
        content_type = self.STATIC_CONTENT_TYPES.get(name)
        if content_type is None:  # whitelist only; blocks path traversal
            self._json(error_response("NOT_FOUND", "not found"), status=HTTPStatus.NOT_FOUND)
            return
        self._send(HTTPStatus.OK, _read_static(name).encode("utf-8"), content_type)

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def create_server(host: str, port: int) -> HTTPServer:
    # Threading keeps the UI responsive while a slow Apple request is in flight.
    server = ThreadingHTTPServer((host, port), HmeWebHandler)
    server.daemon_threads = True
    return server


def run(host: str, port: int) -> None:
    manager = get_manager()
    server = create_server(host, port)
    auto_refresh.start_worker(manager)
    print(f"Listening on http://{host}:{port}")
    try:
        server.serve_forever()
    finally:
        auto_refresh.stop_worker()
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Local web UI for iCloud Hide My Email")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=int(RUNTIME_ENV.get("PORT", "8000")), type=int)
    args = parser.parse_args()
    run(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
