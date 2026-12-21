import hashlib
import tempfile
import unittest
from pathlib import Path

from dashboard.security import verify_basic_authorization
from orchestrator.api.security import (
    AuthenticationError,
    AuthenticationNotConfigured,
    AuthorizationError,
    authenticate,
    configured_tokens,
    sanitize_execution_records,
)
from pipeline.db_config import require_database_url, ssl_mode
from pipeline.model_security import verify_model_artifact


class ApiAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.tokens = {
            "admin": "a" * 40,
            "operator": "o" * 40,
            "viewer": "v" * 40,
        }

    def test_viewer_can_read_but_cannot_operate_or_administer(self):
        self.assertEqual(authenticate("Bearer " + self.tokens["viewer"], "viewer", self.tokens), "viewer")
        with self.assertRaises(AuthorizationError):
            authenticate("Bearer " + self.tokens["viewer"], "operator", self.tokens)
        with self.assertRaises(AuthorizationError):
            authenticate("Bearer " + self.tokens["operator"], "admin", self.tokens)

    def test_admin_has_lower_role_permissions(self):
        self.assertEqual(authenticate("Bearer " + self.tokens["admin"], "operator", self.tokens), "admin")

    def test_execution_errors_are_redacted_without_mutating_source(self):
        source = [{"task_id": "load", "error": "password=secret"}]
        sanitized = sanitize_execution_records(source)
        self.assertEqual(
            sanitized,
            [{"task_id": "load", "error": "Execution failed. Contact an administrator."}],
        )
        self.assertEqual(source[0]["error"], "password=secret")

    def test_missing_or_invalid_token_is_rejected(self):
        for header in (None, "Basic dXNlcjpwYXNz", "Bearer invalid"):
            with self.subTest(header=header), self.assertRaises(AuthenticationError):
                authenticate(header, "viewer", self.tokens)

    def test_token_configuration_requires_long_distinct_tokens(self):
        with self.assertRaises(AuthenticationNotConfigured):
            configured_tokens({})
        with self.assertRaises(AuthenticationNotConfigured):
            configured_tokens({"API_VIEWER_TOKEN": "short"})
        with self.assertRaises(AuthenticationNotConfigured):
            configured_tokens({"API_VIEWER_TOKEN": "x" * 40, "API_ADMIN_TOKEN": "x" * 40})


class DashboardAuthenticationTests(unittest.TestCase):
    def test_basic_auth_rejects_bad_credentials_and_unconfigured_access(self):
        self.assertIsNone(verify_basic_authorization(None, "", ""))
        self.assertIsNone(verify_basic_authorization(None, "operator", "short"))
        self.assertFalse(verify_basic_authorization("Basic !!!", "operator", "p" * 20))
        self.assertFalse(verify_basic_authorization("Bearer token", "operator", "p" * 20))

    def test_basic_auth_checks_both_credentials(self):
        import base64

        encoded = base64.b64encode(b"operator:correct horse battery").decode("ascii")
        self.assertTrue(
            verify_basic_authorization(
                "Basic " + encoded, "operator", "correct horse battery"
            )
        )
        self.assertFalse(
            verify_basic_authorization(
                "Basic " + encoded, "operator", "different password value"
            )
        )


class DatabaseConfigurationTests(unittest.TestCase):
    def test_database_url_is_required_and_must_be_postgresql(self):
        with self.assertRaises(ValueError):
            require_database_url({})
        with self.assertRaises(ValueError):
            require_database_url({"DATABASE_URL": "mysql://db"})
        self.assertEqual(
            require_database_url({"DATABASE_URL": "postgresql://db"}),
            "postgresql://db",
        )

    def test_ssl_mode_is_validated(self):
        self.assertEqual(ssl_mode({}), "prefer")
        self.assertEqual(ssl_mode({"DB_SSLMODE": "verify-full"}), "verify-full")
        with self.assertRaises(ValueError):
            ssl_mode({"DB_SSLMODE": "not-a-mode"})


class ModelIntegrityTests(unittest.TestCase):
    def test_known_model_hash_matches(self):
        repository_root = Path(__file__).resolve().parents[2]
        artifact = repository_root / "ml/models/machine_failure.pkl"
        self.assertTrue(verify_model_artifact(artifact, "machine_failure"))

    def test_modified_model_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "model.pkl"
            artifact.write_bytes(b"not the expected model")
            with self.assertRaises(ValueError):
                verify_model_artifact(
                    artifact,
                    "machine_failure",
                    {"MODEL_SHA256_MACHINE_FAILURE": hashlib.sha256(b"different").hexdigest()},
                )

    def test_symlink_model_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.pkl"
            target.write_bytes(b"model")
            link = Path(directory) / "model.pkl"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                verify_model_artifact(
                    link,
                    "machine_failure",
                    {"MODEL_SHA256_MACHINE_FAILURE": hashlib.sha256(b"model").hexdigest()},
                )


if __name__ == "__main__":
    unittest.main()
