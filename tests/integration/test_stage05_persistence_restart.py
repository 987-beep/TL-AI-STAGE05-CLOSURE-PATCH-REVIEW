"""[INTEGRATION / REAL PERSISTENT DPAPI & FAIL-CLOSED STARTUP] Persistence & startup tests."""

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from src.app_bootstrap import PROD_ROOT, create_production_runtime
from src.brain.central_brain import CentralBrain
from src.brain.model_registry import ModelRegistry
from src.brain.personality import PersonalityProfile
from src.brain.resource_guard import ResourceGuard
from src.interface.api import create_app
from src.interface.auth import SessionManager
from src.memory.memory_store import MemoryStore


class TestStage05PersistenceRestart(unittest.TestCase):
    def setUp(self) -> None:
        ResourceGuard.reset_for_tests(force=True)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmpdir.name) / "prod_data"

    def tearDown(self) -> None:
        self.tmpdir.cleanup()
        ResourceGuard.reset_for_tests(force=True)

    def test_create_app_fails_closed_without_production_session_manager(self):
        mem = MemoryStore(":memory:")
        brain = CentralBrain(
            ModelRegistry.from_json(PROD_ROOT / "model_registry" / "selected_models.json"),
            ResourceGuard(),
            mem,
            PersonalityProfile.from_json(PROD_ROOT / "config" / "personality_profile.json"),
        )
        # Missing SessionManager -> RuntimeError
        with self.assertRaises(RuntimeError):
            create_app(brain, None)  # type: ignore[arg-type]
        # Ephemeral non-production SessionManager in production_mode=True -> RuntimeError
        ephemeral = SessionManager()
        with self.assertRaises(RuntimeError):
            create_app(brain, ephemeral, production_mode=True)
        ephemeral.close()
        mem.close()

    def test_production_mode_forbids_in_memory_and_missing_key_fails_securely(self):
        with self.assertRaises(RuntimeError):
            SessionManager(auth_db_path=":memory:", production_mode=True)

        rt = create_production_runtime(prod_root=PROD_ROOT, data_dir=self.data_dir)
        rt.shutdown()
        key_file = self.data_dir / "signing_key.dpapi"
        self.assertTrue(key_file.exists())
        os.remove(key_file)

        with self.assertRaises(RuntimeError):
            create_production_runtime(prod_root=PROD_ROOT, data_dir=self.data_dir)

        with open(key_file, "wb") as f:
            f.write(b"corrupted-dpapi-bytes")
        with self.assertRaises(RuntimeError):
            create_production_runtime(prod_root=PROD_ROOT, data_dir=self.data_dir)

    def test_auth_state_signing_key_and_revocations_survive_clean_restart(self):
        rt1 = create_production_runtime(prod_root=PROD_ROOT, data_dir=self.data_dir)
        c1 = TestClient(rt1.app)
        boot = rt1.session_manager.read_local_bootstrap_secret_for_desktop()
        adm_tok = c1.post(
            "/api/v1/auth/admin/enroll",
            json={"admin_id": "adm_persist", "admin_password": "PersistAdminPass!99", "bootstrap_secret": boot},
        ).json()["access_token"]
        inv = c1.post(
            "/api/v1/auth/admin/invitations",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"user_id": "u_persist"},
        ).json()["invitation_token"]
        u_tok_keep = c1.post(
            "/api/v1/auth/register",
            json={"user_id": "u_persist", "password": "PersistUserPass!99", "invitation_token": inv},
        ).json()["access_token"]
        u_tok_revoke = c1.post(
            "/api/v1/auth/login",
            json={"user_id": "u_persist", "password": "PersistUserPass!99"},
        ).json()["access_token"]
        self.assertEqual(c1.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {u_tok_revoke}"}).status_code, 200)
        rt1.shutdown()

        rt2 = create_production_runtime(prod_root=PROD_ROOT, data_dir=self.data_dir)
        c2 = TestClient(rt2.app)
        self.assertTrue(rt2.session_manager.is_admin_enrolled())
        self.assertEqual(c2.get("/api/v1/workers", headers={"Authorization": f"Bearer {u_tok_keep}"}).status_code, 200)
        self.assertEqual(c2.get("/api/v1/health/detailed", headers={"Authorization": f"Bearer {adm_tok}"}).status_code, 200)
        self.assertEqual(c2.get("/api/v1/workers", headers={"Authorization": f"Bearer {u_tok_revoke}"}).status_code, 401)
        self.assertEqual(
            c2.post("/api/v1/auth/login", json={"user_id": "u_persist", "password": "PersistUserPass!99"}).status_code,
            200,
        )
        self.assertEqual(
            c2.post("/api/v1/auth/admin/login", json={"admin_id": "adm_persist", "admin_password": "PersistAdminPass!99"}).status_code,
            200,
        )
        rt2.shutdown()


if __name__ == "__main__":
    unittest.main()
