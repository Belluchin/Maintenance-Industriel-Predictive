# Security Verification Report

**Repository:** `Belluchin/Maintenance-Industriel-Predictive`
**Branch:** `security/industrial-hardening`
**Scope:** Review and regression fixes based on the submitted verification patch.
**Status:** Source changes and dependency-free tests completed. Full application,
database, and monitoring integration checks remain outstanding.

## Summary

The submitted review identified several real defects in the hardening branch.
This branch addresses them, adds regression tests and a minimal least-privilege
CI workflow. The tests executed in this session are listed with exact outcomes
below; assertions in the supplied report that were not independently reproduced
are not treated as verified findings.

## Findings and fixes

| ID | Severity | Finding | Fix | Verification |
|---|---|---|---|---|
| V1 | Medium (availability regression) | `pipeline/load.py` called `os.getenv` after `import os` had been removed. Importing the module would raise `NameError`, blocking pipeline loading and prediction modules that import it. | Restored `import os`. | Regression test checks that `pipeline/load.py` imports `os` and uses it. Python compilation passes. A true runtime import was not possible because Pandas and psycopg2 are unavailable. |
| V2 | Medium (monitoring configuration) | Prometheus config used `${PROMETHEUS_BEARER_TOKEN}` and Compose enabled `--config.expand-env`; Prometheus configuration does not provide this environment substitution mechanism. | Switched to Prometheus `authorization.credentials_file` and a read-only mount from ignored `secrets/prometheus_api_token`; removed token environment interpolation. | Static regression test asserts credentials-file configuration and absence of env expansion. `git check-ignore` confirms the local token path is ignored. Prometheus itself was not started to validate the config. |
| V3 | Medium (request handling) | `hmac.compare_digest` on non-ASCII Python strings may raise `TypeError`, producing a server error instead of rejecting an invalid credential. | Compare UTF-8 encoded bytes for API bearer tokens and dashboard Basic credentials. | Regression tests exercise non-ASCII API and dashboard credentials without raising; the API helper rejects the invalid token. |
| V4 | Low (information disclosure) | FastAPI's interactive docs and OpenAPI schema were enabled and exposed the API surface without authentication. | Disabled `/docs`, `/redoc`, and `/openapi.json`. | Regression test parses application configuration and confirms all three URL settings are disabled. HTTP responses were not tested because FastAPI/HTTPX are unavailable. |
| V5 | Process/control gap | No automated CI workflow checked Python syntax or the dependency-free security tests. | Added `.github/workflows/security.yml` with read-only repository permissions, commit-pinned checkout/setup-python actions, compilation, and standard-library test execution. | Workflow syntax and GitHub execution were not validated in this session. The underlying commands passed locally. |

## Test results

| Check | Result |
|---|---|
| `python -m unittest discover -s security/tests -v` | **PASSED** — 18 tests executed successfully. |
| `python -m compileall -q orchestrator/api orchestrator/core pipeline dashboard` | **PASSED**. |
| `git diff --check` | **PASSED**. |
| `git check-ignore -v secrets/prometheus_api_token` | **PASSED** — token path is ignored by `.gitignore`. |
| GitHub Actions `security` workflow on commit `1ef7031` | **PASSED** — compilation and dependency-free test job completed successfully. |
| Workflow runs for later documentation-only commits | **NOT EXECUTED** — GitHub concluded `action_required` before starting jobs; the latest commit has no CI result. |
| Existing `pytest` tests | **NOT EXECUTED** — pytest is not installed. |
| API route integration tests | **NOT EXECUTED** — FastAPI, Pydantic, and HTTPX are not installed. |
| PostgreSQL/dashboard integration | **NOT EXECUTED** — dependencies and a test database are unavailable. |
| Prometheus/Grafana Compose validation or startup | **NOT EXECUTED** — Docker Compose is unavailable in this environment. |
| Bandit, pip-audit, and Gitleaks scans | **NOT EXECUTED** — those tools were not run; the added CI workflow does not claim to run them. |

## Historical credential note

A history search confirmed that the former database password string appears
in repository history (commit `f896b19`, among the searched source paths), even
though its source-code fallback has been removed. Treat any credential that
was active as compromised: rotate it anywhere it was used. This change does
not rewrite Git history; coordinate history rewriting separately if needed.

## Remaining risks and limitations

- `DB_SSLMODE` still defaults to `prefer` for local compatibility. Configure
  `verify-full` and trusted certificates for production.
- Model digests are stored in the repository alongside model artifacts; this
  detects accidental/tampered single-file changes but does not protect against
  an attacker able to change both the artifact and trusted digest.
- `joblib` deserialization remains executable Python serialization; only use
  models from a trusted source.
- The API and dashboard still need TLS, rate limiting, and controlled credential
  rotation/revocation for remote use.
- Health checks require a viewer token because `/health` is protected.
- No live database, Docker Compose stack, or end-to-end application startup was
  tested. No production database permissions were changed.

## Reproduction

From the repository root:

```bash
python -m unittest discover -s security/tests -v
python -m compileall -q orchestrator/api orchestrator/core pipeline dashboard
git diff --check
git check-ignore -v secrets/prometheus_api_token
```

Before deployment, run the existing pipeline tests and API integration checks
in an environment with project dependencies and a disposable test database.
Create the ignored Prometheus token file with the same value as
`API_VIEWER_TOKEN`, ensure its permissions allow the Prometheus container's
unprivileged user to read it, then validate/start Compose in a controlled
environment.
