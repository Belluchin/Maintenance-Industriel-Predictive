# Security Tests

## Tests added

`security/tests/test_security_helpers.py` and
`security/tests/test_regressions.py` use Python's standard library and cover:

- Viewer/operator/admin permission boundaries and cumulative permissions.
- Missing, malformed, invalid, short, and duplicate API token configuration.
- Redaction of execution exceptions while preserving source records.
- Dashboard Basic authentication and missing/weak credential behavior.
- Required PostgreSQL URL and allowed SSL-mode validation.
- Verification of the repository machine-failure model digest, rejection of a
  modified artifact, and rejection of symlink artifacts.
- Regression checks for the `pipeline.load` import, non-ASCII credentials,
  disabled API docs, Prometheus token-file configuration, and ignored local
  secrets.

## Execution results

| Check | Command | Result |
|---|---|---|
| Focused dependency-free security tests | `python -m unittest discover -s security/tests -v` | **PASSED** — 18 tests executed, 18 passed. |
| Python syntax compilation | `python -m compileall -q orchestrator/api orchestrator/core pipeline dashboard` | **PASSED** — command exited successfully. |
| Existing project test suite | `python -m pytest` | **NOT EXECUTED** — pytest is not installed in the environment (`No module named pytest`). |
| GitHub Actions `security` workflow | Push run for commit `1ef7031` | **PASSED** — compilation and dependency-free security/regression tests completed successfully. |
| GitHub Actions `security` workflow | Runs for later documentation-only commits | **NOT EXECUTED** — GitHub concluded `action_required` before starting jobs; latest commit has no CI result. |
| API integration/authorization tests | Not run | **NOT EXECUTED** — FastAPI, Pydantic, and HTTPX are not installed in the environment. |
| Dashboard/database integration tests | Not run | **NOT EXECUTED** — dashboard and PostgreSQL Python dependencies are absent, and no database service was configured. |
| Compose startup and container checks | Not run | **NOT EXECUTED** — no Compose validation/startup was performed. |
| Full API startup and end-to-end compatibility | Not run | **NOT EXECUTED** — required application packages and PostgreSQL are unavailable. |

The regression tests verify the specific prior defects without pretending to
be full HTTP or deployment integration tests. They do not substitute for route
authorization tests, malformed Pandas sensor-frame tests, or database-backed
compatibility checks.

## Limitations and follow-up

Before deployment, install the project's documented runtime dependencies and
run the existing `pipeline/tests` and orchestrator test suites. Add API
integration tests using FastAPI's test client to assert anonymous `401`,
viewer/operator/admin `403`/success behavior for each route, request-size
handling, and backfill validation. Add ingestion/validation tests for unsafe
source paths and malformed numeric/time-series input. Exercise database
connections, role permissions, TLS certificate validation, Prometheus scraping,
and the dashboard over HTTPS in a staging environment.
