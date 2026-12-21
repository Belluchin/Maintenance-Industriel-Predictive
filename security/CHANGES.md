# Security Changes

## Modified files

| File | Original problem | Change and necessity | Security benefit | Functional impact and verification |
|---|---|---|---|---|
| `README.md` | Deployment instructions did not describe the new mandatory API/dashboard credentials. | Added a concise pointer to the security setup and configuration requirements. | Helps operators configure access controls before startup. | Documentation only; no runtime change. |
| `orchestrator/api/main.py` | Metrics were anonymous; API had no request-size or security-header guard. | Require viewer role for metrics; reject declared bodies above 1 MiB and add response headers. | Protects operational metrics, limits large declared request bodies, and applies browser security headers. | Existing payloads under 1 MiB are unchanged. Verified by Python compilation; API integration was not executable here. |
| `orchestrator/api/routes.py` | All read/write routes were unauthenticated; backfills were unbounded; internal exception text could reach clients. | Apply viewer/operator/admin dependencies, log auth events, bound generated backfills and concurrent jobs, cap retained job records, and generalize error responses. | Protects execution history and administrative controls, mitigates resource exhaustion, and reduces information disclosure. | URL/response schemas stay in place; requests now require tokens, backfill capacity can return `429`, and oversized backfills receive `422`. Unit role logic and compilation passed; route integration not run. |
| `orchestrator/api/schemas.py` | Backfill bodies accepted extra fields and large date lists. | Forbid unknown fields and cap date list/interval sizes. | Narrows accepted input and resource consumption. | Valid existing request fields remain compatible; oversized or unknown fields are rejected. Compilation passed. |
| `pipeline/ingestion.py` | Source symlinks/out-of-root paths, oversized files, and unbounded stream settings were not rejected. | Validate source paths/files, cap source size and stream batch settings, validate fault rates and intervals. | Reduces local file disclosure and resource-exhaustion risk. | Dataset format and normal batching remain unchanged. Existing pipeline test suite was not run because pytest/Pandas are absent. |
| `pipeline/load.py` | Hardcoded fallback database credentials and verbose raw connection errors. | Require `DATABASE_URL`, validate SSL mode, add connection timeout/application name, and suppress raw driver details. | Removes source-controlled credentials and reduces error disclosure. | Operators must configure `DATABASE_URL`; default local credential fallback is intentionally removed. Syntax compiled; PostgreSQL connection not tested. |
| `orchestrator/core/metadata_store.py` | Metadata connections had no explicit SSL mode, timeout, or application identity. | Validate and pass `DB_SSLMODE`, connection timeout, and application name using existing environment-based credentials. | Enables TLS policy and bounded, attributable database connections. | Defaults to `prefer` for local compatibility; invalid SSL modes now fail during startup. Syntax compiled; database connection not tested. |
| `pipeline/prediction.py` | Model bundles were unpickled without authenticity checks; input shape was assumed. | Verify known/trusted artifact digest before `joblib.load`; validate bundle kind and input columns, row count, and infinite values. | Blocks modified model artifacts and malformed prediction inputs before model execution. | Valid repository artifacts retain behavior. Trusted digest overrides are required for new models. The artifact digest test passed; model scoring was not executed. |
| `pipeline/ML/evaluation.py` | Evaluation independently loaded serialized models without integrity checks. | Verify trusted digest before deserialization. | Applies the same artifact trust boundary to evaluation. | Existing known bundles remain loadable. Compilation passed; evaluation dependencies were unavailable. |
| `dashboard/app.py` | Source-controlled DB password, unauthenticated access, and raw backend exceptions in responses. | Remove password fallback; require Basic auth; add response security headers; require database environment and sanitize errors. | Protects dashboard data and reduces credential/error disclosure. | Dashboard now needs configured credentials and returns `503` if absent; database error messages are generic. Syntax compiled; dashboard startup not run. |
| `docker-compose.yml` | Monitoring ports were bound on all interfaces; images floated at `latest`; no required Grafana secret or no-new-privileges setting. | Bind to loopback, pin images, require Grafana password, and set `no-new-privileges`. | Reduces network exposure and makes the sample versions reproducible. | `docker compose up` now requires environment values; container behavior was not tested. |
| `prometheus.yml` | Prometheus scraped an unprotected metrics endpoint. | Add bearer authorization using environment expansion. | Prevents anonymous metrics scraping when paired with API viewer-token configuration. | `PROMETHEUS_BEARER_TOKEN` must equal `API_VIEWER_TOKEN`; Prometheus config validation was not run. |

## New files

| File | Purpose |
|---|---|
| `orchestrator/api/security.py` | Dependency-free role token validation and privilege hierarchy. |
| `pipeline/db_config.py` | Required PostgreSQL URL and SSL-mode validation shared by services. |
| `pipeline/model_security.py` | Trusted model artifact SHA-256 verification. |
| `dashboard/security.py` | Constant-time HTTP Basic credential verification helper. |
| `security/tests/test_security_helpers.py` | Standard-library tests for authentication, DB config, and model integrity. |
| `security/SECURITY_AUDIT.md` | Evidence-backed vulnerability inventory and remediation status. |
| `security/SECURITY_IMPLEMENTATION.md` | Implementation/configuration and deployment instructions. |
| `security/SECURITY_TESTS.md` | Exact test execution status and limitations. |
| `security/SECURITY_ARCHITECTURE.md` | Boundaries, authentication flow, segmentation, and remaining risks. |
| `security/CHANGES.md` | Per-file changes and verification record. |

## Deleted files

None.

## Dependencies and configuration

- Added runtime dependencies: **none**.
- Modified configurations: `docker-compose.yml`, `prometheus.yml`.
- New environment variables: `API_VIEWER_TOKEN`, `API_OPERATOR_TOKEN`,
  `API_ADMIN_TOKEN`, `DASHBOARD_USER`, `DASHBOARD_PASSWORD`,
  `DB_SSLMODE`, `MAX_SOURCE_BYTES`, `GRAFANA_ADMIN_PASSWORD`,
  `PROMETHEUS_BEARER_TOKEN`, and optional
  `MODEL_SHA256_MACHINE_FAILURE`, `MODEL_SHA256_EQUIPMENT_FAULT`,
  `MODEL_SHA256_SENSOR_ANOMALY`.
- `DATABASE_URL` was already an environment option but is now mandatory for
  pipeline loading and dashboard database access; its hardcoded defaults were
  removed.
- Manual setup required: configure unique API role tokens of at least 32
  characters; set the dashboard account/password (password at least 16
  characters); set `PROMETHEUS_BEARER_TOKEN` equal to `API_VIEWER_TOKEN`;
  provide `DATABASE_URL`; choose appropriate SSL trust settings; provide a
  Grafana admin password before Compose startup.
- No `.env` file, credential, dataset, or model artifact was added, removed, or
  modified.
