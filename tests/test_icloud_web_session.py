import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hme import HmeClient, HmeError
from icloud_web_session import ICloudSessionManager


class FakeCheckClient:
    def __init__(self, result=None, error=None):
        self.result = result or {"aliasCount": 1, "selectedForwardTo": "me@example.com"}
        self.error = error

    def check(self):
        if self.error is not None:
            raise self.error
        return self.result


class ICloudWebSessionTests(unittest.TestCase):
    def test_loads_metadata_from_hme_config_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hme-config.json").write_text(
                json.dumps(
                    {
                        "host": "p119-maildomainws.icloud.com",
                        "dsid": "608658063",
                        "clientId": "client-1",
                        "clientBuildNumber": "2614Build17",
                        "clientMasteringNumber": "2614Build17",
                        "cookie": "SESSION=ok",
                    }
                ),
                encoding="utf-8",
            )

            manager = ICloudSessionManager(state_dir=root / "state", config_path=root / "hme-config.json")

        self.assertIsNotNone(manager.metadata)
        self.assertEqual(manager.metadata.host, "p119-maildomainws.icloud.com")
        self.assertEqual(manager.metadata.client_id, "client-1")

    def test_valid_config_fallback_clears_invalid_metadata_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_dir = root / "state"
            state_dir.mkdir()
            (state_dir / "hme-session.json").write_text("{broken", encoding="utf-8")
            config_path = root / "hme-config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "host": "p119-maildomainws.icloud.com",
                        "dsid": "608658063",
                        "clientId": "client-1",
                        "clientBuildNumber": "2614Build17",
                        "clientMasteringNumber": "2614Build17",
                        "cookie": "SESSION=ok",
                    }
                ),
                encoding="utf-8",
            )

            manager = ICloudSessionManager(state_dir=state_dir, config_path=config_path)
            status = manager.status()

        self.assertIsNotNone(manager.metadata)
        self.assertIsNone(status["configErrorCode"])
        self.assertIsNone(status["configError"])

    def test_session_state_load_preserves_sqlite_and_json_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = ICloudSessionManager(state_dir=root / "state", config_path=root / "hme-config.json")
            manager.state_dir.mkdir(parents=True, exist_ok=True)
            manager.session_state_path.write_text("{broken", encoding="utf-8")
            with patch.object(manager.store, "load_session", side_effect=OSError("database unavailable")):
                loaded = manager._load_session_state()

        self.assertEqual(loaded, {})
        self.assertIn("Session SQLite read failed", manager._storage_warning)
        self.assertIn("Session state JSON read failed", manager._storage_warning)

    def test_get_client_uses_imported_cookie_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hme-config.json").write_text(
                json.dumps(
                    {
                        "host": "p119-maildomainws.icloud.com",
                        "dsid": "608658063",
                        "clientId": "client-1",
                        "clientBuildNumber": "2614Build17",
                        "clientMasteringNumber": "2614Build17",
                        "cookie": "SESSION=ok",
                    }
                ),
                encoding="utf-8",
            )

            manager = ICloudSessionManager(state_dir=root / "state", config_path=root / "hme-config.json")
            client = manager.get_client()

        self.assertIsInstance(client, HmeClient)

    def test_get_client_requires_imported_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = ICloudSessionManager(state_dir=Path(tmp) / "state", config_path=Path(tmp) / "hme-config.json")

            with self.assertRaisesRegex(HmeError, "尚未匯入"):
                manager.get_client()

    def test_status_reports_persisted_session_without_cookie_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / "hme-config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "host": "p119-maildomainws.icloud.com",
                        "dsid": "608658063",
                        "clientId": "client-1",
                        "clientBuildNumber": "2614Build17",
                        "clientMasteringNumber": "2614Build17",
                        "cookie": "X-APPLE-WEBAUTH-USER=user-secret; X-APPLE-DS-WEB-SESSION-TOKEN=session-secret",
                    }
                ),
                encoding="utf-8",
            )
            manager = ICloudSessionManager(state_dir=root / "state", config_path=config_path)

            status = manager.status()

        self.assertTrue(status["persistedSession"])
        self.assertEqual(status["configPath"], str(config_path))
        self.assertFalse(status["sessionValid"])
        self.assertFalse(status["needsReauth"])
        self.assertIsNone(status["lastRefreshAt"])
        self.assertIsNone(status["lastValidAt"])
        self.assertEqual(status["lastSavedAt"], status["configUpdatedAt"])
        self.assertEqual(status["expiresHint"], "apple-controlled")
        self.assertNotIn("cookie", json.dumps(status).lower())
        self.assertNotIn("session-secret", json.dumps(status))

    def test_check_records_successful_cookie_session_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / "hme-config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "host": "p119-maildomainws.icloud.com",
                        "dsid": "608658063",
                        "clientId": "client-1",
                        "clientBuildNumber": "2614Build17",
                        "clientMasteringNumber": "2614Build17",
                        "cookie": "SESSION=ok",
                    }
                ),
                encoding="utf-8",
            )
            manager = ICloudSessionManager(state_dir=root / "state", config_path=config_path)
            with patch.object(manager, "_get_imported_cookie_client", return_value=FakeCheckClient()):
                status = manager.check()
                persisted_status = manager.status()

        self.assertTrue(status["sessionValid"])
        self.assertFalse(status["needsReauth"])
        self.assertIsNone(status["lastError"])
        self.assertIsNotNone(status["lastRefreshAt"])
        self.assertIsNotNone(status["lastValidAt"])
        self.assertEqual(status["lastRefreshAt"], persisted_status["lastRefreshAt"])
        self.assertEqual(status["lastValidAt"], persisted_status["lastValidAt"])
        self.assertNotIn("SESSION=ok", json.dumps(status))

    def test_check_records_expired_cookie_session_without_raising(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / "hme-config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "host": "p119-maildomainws.icloud.com",
                        "dsid": "608658063",
                        "clientId": "client-1",
                        "clientBuildNumber": "2614Build17",
                        "clientMasteringNumber": "2614Build17",
                        "cookie": "SESSION=expired",
                    }
                ),
                encoding="utf-8",
            )
            manager = ICloudSessionManager(state_dir=root / "state", config_path=config_path)
            failing_client = FakeCheckClient(error=HmeError("HTTP 401: unauthorized"))
            with patch.object(manager, "_get_imported_cookie_client", return_value=failing_client):
                status = manager.check()
                persisted_status = manager.status()

        self.assertFalse(status["sessionValid"])
        self.assertTrue(status["needsReauth"])
        self.assertIn("HTTP 401", status["lastError"])
        self.assertIsNotNone(status["lastRefreshAt"])
        self.assertIsNone(status["lastValidAt"])
        self.assertEqual(status["lastError"], persisted_status["lastError"])
        self.assertTrue(persisted_status["needsReauth"])

    def test_session_cas_conflict_mirrors_winning_state_to_json_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = ICloudSessionManager(state_dir=root / "state", config_path=root / "hme-config.json")
            manager.store.save_session(manager.account_id, {"sessionValid": True}, expected_version=0)

            manager._save_session_state({"sessionValid": False})
            persisted_json = json.loads(manager.session_state_path.read_text(encoding="utf-8"))
            persisted_sqlite, version = manager.store.load_session(manager.account_id)

        self.assertEqual(version, 1)
        self.assertTrue(persisted_sqlite["sessionValid"])
        self.assertTrue(persisted_json["sessionValid"])
        self.assertEqual(manager._session_state_version, 1)
        self.assertIn("write conflict", manager._storage_warning.lower())


if __name__ == "__main__":
    unittest.main()
