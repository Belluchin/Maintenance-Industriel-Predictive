# Security Audit

## Scope and method

Reviewed the checked-out `main` baseline of the orchestrator API, industrial data
pipeline, dashboard, model loading paths, PostgreSQL connection configuration,
and monitoring Compose/Prometheus configuration. Findings below are source-backed
security weaknesses, not claims that a remote exploit was executed. Line
references point to the baseline before this branch's changes.

## Vulnerability inventory

| ID | Severity | Affected file and lines | Evidence and impact | Remediation status |
|---|---|---|---|---|
| A1 | High | `orchestrator/api/routes.py:119-190`, and all route handlers | Read endpoints and privileged trigger, pause, resume, and backfill operations had no authentication or authorization dependency. Any client that could reach the API could inspect runs and change scheduled work. | Fixed: bearer-token authentication and viewer/operator/admin role dependencies; fails closed when credentials are not configured. |
| A2 | High | `pipeline/load.py:45-46, 138-147`; `orchestrator/core/metadata_store.py:18-38` | A source-controlled default PostgreSQL credential pair encouraged weak/default database credentials; the metadata-store connection had no explicit TLS mode or timeout; connection errors returned driver detail. A reachable PostgreSQL service using weak credentials or insecure transport could expose or alter project data. | Fixed: `DATABASE_URL` is mandatory for pipeline/dashboard; metadata store retains environment-based `DB_*`; both use configurable PostgreSQL SSL mode and finite timeouts; generic client errors. Separate least-privilege SQL guidance is in `SECURITY_IMPLEMENTATION.md`. |
| A3 | High | `dashboard/app.py:29-32, 58-78` | The dashboard had a second source-controlled database password and no access control. Its data includes machine identifiers, maintenance history, predictions, and model metrics. | Fixed: removed the fallback credential; dashboard requires configured Basic credentials, emits security headers, and returns generic database errors. |
| A4 | High | `pipeline/prediction.py:54-58`; `pipeline/ML/evaluation.py:53-57` | `joblib.load` deserializes Python objects and can execute code when given a malicious model artifact. Artifacts were loaded from disk without integrity verification. | Fixed for the repository's existing bundles: verify SHA-256 against source-controlled known-good digests or explicit per-model digest environment variables before deserialization. New/retrained artifacts require an updated trusted digest. |
| A5 | Medium | `dashboard/app.py:654-657`; `pipeline/load.py:143-147` | Raw exception text was returned to the dashboard or API caller, potentially exposing database/server details and query context. | Fixed: log detailed exceptions server-side and return generic client messages. |
| A6 | Medium | `docker-compose.yml` (Prometheus and Grafana `ports`) and `prometheus.yml` | Monitoring UIs were published on all host interfaces without application-level scrape authentication; floating `latest` image tags made deployments less reproducible. | Fixed: loopback-only host binds, pinned image versions, no-new-privileges, required Grafana admin secret, and bearer authentication for scraping `/metrics`. |
| A7 | Medium | `pipeline/ingestion.py:88-100, 242-260` | Dataset glob matches and stream batch/fault settings were accepted without checking symlinks, resolved paths, file size, or safe parameter bounds. A manipulated local input/configuration could cause ingestion to read an out-of-root file or consume excessive resources. | Fixed: source files must be regular files under `DATA_DIR`, source size is capped, and stream batch/fault/interval parameters are bounded. |
| A8 | Medium | `orchestrator/api/routes.py:509-670` | Backfill requests could create unbounded background threads and retain job results in an unbounded in-memory registry. Repeated authorized requests could exhaust process resources. | Fixed: cap concurrent backfills at five, cap retained records at 100, and evict oldest completed/failed records. |
| V1 | Medium (availability regression) | `pipeline/load.py` | `os.getenv` was used without importing `os`, making import of the loader fail at runtime. | Fixed: restored `import os`; regression test checks the import and compilation passes. Runtime import was not tested due to missing data/database packages. |
| V2 | Medium (monitoring config) | `docker-compose.yml`; `prometheus.yml` | Prometheus scrape credentials relied on unsupported environment expansion in its configuration. | Fixed: use `authorization.credentials_file` backed by an ignored local secret file. Static checks pass; Prometheus runtime validation was not executed. |
| V3 | Medium | `orchestrator/api/security.py`; `dashboard/security.py` | Non-ASCII credentials could cause string comparison to raise rather than reject credentials. | Fixed: compare UTF-8 byte values; regression tests pass. |
| V4 | Low | `orchestrator/api/main.py` | Built-in docs and OpenAPI endpoints were enabled by default. | Fixed: disabled docs, ReDoc, and OpenAPI generation; regression test verifies configuration. |
| V5 | Process/control gap | `.github/workflows/security.yml` | No CI job ran basic security regression tests or Python compilation. | Fixed: added a least-privilege workflow with commit-pinned setup actions. Workflow execution is pending GitHub Actions. |

## Other review notes

- The PostgreSQL metadata-store methods use parameterized SQL for values.
- Warehouse table/schema identifiers in `pipeline/load.py` use psycopg2
  `Identifier`; no unsafe string-built value query was confirmed in that module.
- Data validation already quarantines malformed rows, checks typed fields and
  duplicate keys, and transformation has existing row-level repair/quarantine
  behavior. Those existing contracts were preserved.
- No production database permissions were changed. Database roles and network
  segmentation remain operator-managed.
- This was a source review, not a penetration test, dependency audit, or
  infrastructure deployment review. The dashboard is HTTP Basic authentication;
  it must be served only over HTTPS outside loopback/local development.

## Residual risks

See `SECURITY_IMPLEMENTATION.md` and `SECURITY_ARCHITECTURE.md`. In particular,
local environment secrets remain dependent on host access controls, model
digests must be updated through a trusted process when models change, and this
change does not introduce database row-level tenancy or production role grants.
