"""Dependency-free regression checks for security hardening changes."""

import ast
import base64
import unittest
from pathlib import Path

from dashboard.security import verify_basic_authorization
from orchestrator.api.security import AuthenticationError, authenticate


ROOT = Path(__file__).resolve().parents[2]


class RegressionTests(unittest.TestCase):
    def test_pipeline_load_keeps_required_os_import(self):
        source = (ROOT / "pipeline/load.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported_modules = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        imported_modules.update(
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module
        )
        self.assertIn("os", imported_modules)
        self.assertIn("os.getenv", source)

    def test_non_ascii_api_token_is_rejected_without_type_error(self):
        with self.assertRaises(AuthenticationError):
            authenticate("Bearer café", "viewer", {"viewer": "v" * 40})

    def test_non_ascii_dashboard_credentials_are_compared_safely(self):
        header = "Basic " + base64.b64encode("usér:contraseña-segura".encode()).decode()
        self.assertTrue(
            verify_basic_authorization(
                header,
                "usér",
                "contraseña-segura",
            )
        )

    def test_fastapi_interactive_docs_are_disabled(self):
        source = (ROOT / "orchestrator/api/main.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        app_config = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "FastAPI"
        )
        settings = {keyword.arg: keyword.value for keyword in app_config.keywords}
        for setting in ("docs_url", "redoc_url", "openapi_url"):
            self.assertIn(setting, settings)
            self.assertIsInstance(settings[setting], ast.Constant)
            self.assertIsNone(settings[setting].value)

    def test_prometheus_uses_a_credentials_file_not_env_expansion(self):
        config = (ROOT / "prometheus.yml").read_text(encoding="utf-8")
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("credentials_file:", config)
        self.assertNotIn("${", config)
        self.assertNotIn("config.expand-env", compose)
        self.assertIn("./secrets/prometheus_api_token:", compose)

    def test_local_secret_directory_is_ignored(self):
        result = __import__("subprocess").run(
            ["git", "check-ignore", "-q", "secrets/prometheus_api_token"],
            cwd=ROOT,
            check=False,
        )
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
