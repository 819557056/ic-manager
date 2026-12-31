import json
import re
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest
from pathlib import Path

from api_service import _safe_message, list_aliases
from icloud_web_session import _safe_session_error
from storage import SQLiteStore, encode_cursor, normalize_account_id


class CountingClient:
    def __init__(self, aliases):
        self.aliases = list(aliases)
        self.calls = 0

    def list_aliases(self):
        self.calls += 1
        return list(self.aliases)


class StorageTests(unittest.TestCase):
    def test_normalize_account_id_uses_default_for_empty_values(self):
        self.assertEqual(normalize_account_id(None), "default")
        self.assertEqual(normalize_account_id(""), "default")
        self.assertEqual(normalize_account_id("  "), "default")
        self.assertEqual(normalize_account_id(" account-a "), "account-a")

    def test_for_state_dir_uses_data_database_location(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = SQLiteStore.for_state_dir(root / "state")
            self.assertEqual(store.path, root / "data" / "hme.sqlite3")

            container_store = SQLiteStore.for_state_dir(root / "data" / "state")
            self.assertEqual(container_store.path, root / "data" / "hme.sqlite3")

            explicit = root / "custom.sqlite3"
            explicit_store = SQLiteStore.for_state_dir(root / "state", explicit)
            self.assertEqual(explicit_store.path, explicit)

    def test_aliases_are_isolated_by_account_for_lifecycle_operations(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(Path(tmp) / "hme.sqlite3")
            alias_a = {"anonymousId": "same-id", "hme": "a@icloud.com", "label": "A", "isActive": True}
            alias_b = {"anonymousId": "same-id", "hme": "b@icloud.com", "label": "B", "isActive": True}
            store.save_aliases([alias_a], "account-a")
            store.save_aliases([alias_b], "account-b")

            rows_a, total_a = store.list_aliases(account_id="account-a")
            rows_b, total_b = store.list_aliases(account_id="account-b")
            self.assertEqual((total_a, rows_a[0]["hme"]), (1, "a@icloud.com"))
            self.assertEqual((total_b, rows_b[0]["hme"]), (1, "b@icloud.com"))

            store.set_alias_active("same-id", False, "account-a")
            self.assertFalse(store.get_alias("same-id", "account-a")["isActive"])
            self.assertTrue(store.get_alias("same-id", "account-b")["isActive"])
            self.assertEqual(store.alias_summary("same-id", "account-a")["accountId"], "account-a")
            self.assertIsNone(store.alias_summary("missing", "account-a"))

            self.assertTrue(store.delete_alias("same-id", "account-a"))
            self.assertIsNone(store.get_alias("same-id", "account-a"))
            self.assertIsNotNone(store.get_alias("same-id", "account-b"))

    def test_task_idempotency_and_queries_are_isolated_by_account(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(Path(tmp) / "hme.sqlite3")
            first = store.create_task("alias_create", account_id="account-a", idempotency_key="same", payload={"n": 1})
            duplicate = store.create_task("alias_create", account_id="account-a", idempotency_key="same", payload={"n": 2})
            other_account = store.create_task("alias_create", account_id="account-b", idempotency_key="same", payload={"n": 3})

            self.assertEqual(first["task_id"], duplicate["task_id"])
            self.assertTrue(duplicate.get("_existing"))
            self.assertNotEqual(first["task_id"], other_account["task_id"])
            self.assertEqual([item["task_id"] for item in store.list_tasks(account_id="account-a")], [first["task_id"]])
            self.assertEqual([item["task_id"] for item in store.list_tasks(account_id="account-b")], [other_account["task_id"]])
            self.assertIsNone(store.get_task(first["task_id"], "account-b"))
            self.assertIsNotNone(store.task_detail(first["task_id"], "account-a"))

    def test_task_idempotency_is_atomic_across_store_instances(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "hme.sqlite3"
            SQLiteStore(path)

            def create_duplicate():
                return SQLiteStore(path).create_task(
                    "alias_create",
                    account_id="account-a",
                    payload={"label": "GPT"},
                    idempotency_key="concurrent-key",
                )

            with ThreadPoolExecutor(max_workers=8) as executor:
                results = list(executor.map(lambda _: create_duplicate(), range(8)))

        self.assertEqual({item["task_id"] for item in results}, {results[0]["task_id"]})
        self.assertEqual(sum(bool(item.get("_existing")) for item in results), 7)

    def test_alias_cache_avoids_upstream_and_sync_flag_refreshes_it(self):
        aliases = [{"anonymousId": "id-1", "hme": "cached@icloud.com", "label": "cached"}]
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(Path(tmp) / "hme.sqlite3")
            store.save_aliases(aliases, "account-a")
            client = CountingClient([{"anonymousId": "id-1", "hme": "fresh@icloud.com", "label": "fresh"}])

            cached = list_aliases(client, {"limit": 1}, store, "account-a")
            self.assertEqual(client.calls, 0)
            self.assertEqual(cached["data"]["aliases"][0]["hme"], "cached@icloud.com")

            refreshed = list_aliases(client, {"limit": 1, "sync": "1"}, store, "account-a")
            self.assertEqual(client.calls, 1)
            self.assertEqual(refreshed["data"]["aliases"][0]["hme"], "fresh@icloud.com")

    def test_alias_cache_sync_and_cache_hit_use_the_same_response_shape(self):
        aliases = [{"anonymousId": "id-1", "hme": "fresh@icloud.com", "label": "fresh"}]
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(Path(tmp) / "hme.sqlite3")
            client = CountingClient(aliases)

            synced = list_aliases(client, {}, store, "account-a")
            cached = list_aliases(client, {}, store, "account-a")

        self.assertEqual(client.calls, 1)
        self.assertEqual(set(synced["data"]), {"aliases", "items", "total", "limit", "offset"})
        self.assertEqual(synced["data"], cached["data"])

    def test_alias_cursor_pagination_uses_encoded_offset(self):
        aliases = [
            {"anonymousId": f"id-{index}", "hme": f"{index}@icloud.com", "label": str(index), "createTimestamp": f"2026-01-0{index + 1}T00:00:00Z"}
            for index in range(3)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(Path(tmp) / "hme.sqlite3")
            store.save_aliases(aliases, "account-a")
            client = CountingClient([])

            page = list_aliases(client, {"limit": 2, "cursor": encode_cursor(1)}, store, "account-a")
            self.assertEqual(page["data"]["offset"], 1)
            self.assertEqual(page["data"]["total"], 3)
            self.assertEqual(len(page["data"]["items"]), 2)
            self.assertEqual(client.calls, 0)

    def test_safe_error_messages_remove_import_material_and_secrets(self):
        curl_error = "curl 'https://example.test/?token=top-secret' -H 'Authorization: Bearer abc'"
        self.assertNotIn("top-secret", _safe_message(curl_error))
        self.assertNotIn("abc", _safe_message(curl_error))
        self.assertEqual(_safe_message(curl_error), "request import or upstream request failed")

        session_error = 'HTTP 401: cookie=secret-cookie; token="secret-token" https://user:password@example.test'
        safe = _safe_session_error(RuntimeError(session_error))
        self.assertNotIn("secret-cookie", safe)
        self.assertNotIn("secret-token", safe)
        self.assertNotIn("password", safe)
        self.assertIn("HTTP 401", safe)

        for message, secret in (
            ("Authorization: Bearer abc", "abc"),
            ("Authorization: Basic abc", "abc"),
            ("Cookie: session=secret", "secret"),
        ):
            self.assertNotIn(secret, _safe_message(message))
            self.assertNotIn(secret, _safe_session_error(RuntimeError(message)))

    def test_task_detail_and_items_are_isolated_by_account(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(Path(tmp) / "hme.sqlite3")
            task = store.create_task("alias_create", account_id="account-a", payload={"label": "A"})
            item = store.add_task_item(task["task_id"], account_id="account-a", item_key="alias-a", result={"ok": True})

            detail_a = store.task_detail(task["task_id"], "account-a")
            self.assertIsNotNone(detail_a)
            self.assertEqual(len(detail_a["items"]), 1)
            self.assertEqual(store.list_task_items(task["task_id"], "account-b"), [])
            self.assertIsNone(store.task_detail(task["task_id"], "account-b"))
            self.assertIsNone(store.get_task_item(item["item_id"], "account-b"))
            self.assertIsNone(store.update_task_item(item["item_id"], "account-b", status="success"))
            with self.assertRaisesRegex(ValueError, "task not found"):
                store.add_task_item(task["task_id"], account_id="account-b", item_key="cross-account")

    def test_task_updates_are_account_scoped_and_terminal_states_cannot_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteStore(Path(tmp) / "hme.sqlite3")
            task = store.create_task("alias_create", account_id="account-a")

            self.assertIsNone(store.update_task(task["task_id"], account_id="account-b", status="running"))
            running = store.update_task(task["task_id"], account_id="account-a", expected_status="queued", status="running")
            self.assertEqual(running["status"], "running")
            success = store.update_task(task["task_id"], account_id="account-a", expected_status="running", status="success")
            self.assertEqual(success["status"], "success")
            with self.assertRaisesRegex(ValueError, "invalid task status transition"):
                store.update_task(task["task_id"], account_id="account-a", status="running")

    def test_old_alias_schema_is_migrated_to_default_account(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.sqlite3"
            connection = sqlite3.connect(path)
            connection.executescript(
                """
                CREATE TABLE aliases (
                    anonymous_id TEXT PRIMARY KEY,
                    hme TEXT,
                    label TEXT,
                    note TEXT,
                    is_active INTEGER,
                    payload_json TEXT,
                    created_at TEXT,
                    updated_at TEXT
                );
                INSERT INTO aliases VALUES (
                    'legacy-id', 'legacy@icloud.com', 'Legacy', 'note', 1,
                    '{"anonymousId":"legacy-id","hme":"legacy@icloud.com"}',
                    '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z'
                );
                """
            )
            connection.commit()
            connection.close()

            store = SQLiteStore(path)
            rows, total = store.list_aliases(account_id="default")
            self.assertEqual(total, 1)
            self.assertEqual(rows[0]["anonymousId"], "legacy-id")
            self.assertEqual(rows[0]["hme"], "legacy@icloud.com")
            self.assertEqual(store.get_alias("legacy-id", "default")["hme"], "legacy@icloud.com")
            self.assertEqual(store.alias_summary("legacy-id", "default")["accountId"], "default")


if __name__ == "__main__":
    unittest.main()
