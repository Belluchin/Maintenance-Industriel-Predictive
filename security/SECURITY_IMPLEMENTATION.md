# Security Implementation

## Authentication and authorization

The orchestrator uses stateless bearer tokens configured through
`API_VIEWER_TOKEN`, `API_OPERATOR_TOKEN`, and `API_ADMIN_TOKEN`. Each configured
token must have at least 32 characters and must be unique. Tokens are compared
using constant-time comparison and are never logged. If none are configured,
API endpoints (including `/metrics`) return `503`; there is no anonymous
fallback.

The role hierarchy is cumulative:

| Role | Permissions |
|---|---|
| `VIEWER` | Health, DAG and run information, backfill status, and metrics. |
| `OPERATOR` | Viewer access plus trigger DAG and submit bounded backfills. |
| `ADMIN` | Operator access plus pause and resume DAGs. |

Send `Authorization: Bearer <token>` on every API request. No token endpoint or
identity provider is included; administrators provision and rotate tokens
through the process environment or a secret manager. Use TLS for non-local
traffic.

## Request validation and errors

The API rejects declared request bodies larger than 1 MiB. Backfill requests
forbid unknown fields, cap explicit logical dates at 1,000, constrain intervals,
and cap generated date ranges at 1,000 executions. Security headers are applied
to API responses. Authentication failures and role denials are logged without
recording credentials. Detailed server failures stay in logs; API responses
remain generic.

At most five backfill jobs may be queued or running at once; the API keeps no
more than 100 backfill status records and evicts the oldest completed/failed
records when capacity is reached.

The body-size middleware checks `Content-Length`; deployments should also set
body-size and rate limits at a reverse proxy because chunked-request limits,
connection concurrency, and request-rate throttling are not implemented here.

## Dashboard

Set `DASHBOARD_USER` and a `DASHBOARD_PASSWORD` of at least 16 characters.
Requests without valid HTTP Basic credentials are rejected. Missing or weak
credentials make the dashboard unavailable (`503`); it does not start
unauthenticated. Responses include anti-framing, MIME-sniffing, referrer,
permissions, CSP frame-ancestors, and no-store headers.

Basic credentials are only protected in transit by HTTPS. Keep the dashboard
bound to loopback for local use, or place it behind an authenticated TLS
reverse proxy before any remote access. The dashboard remains read-only; it
does not provide roles beyond its single configured account.

## PostgreSQL

`pipeline.load` and the dashboard now require `DATABASE_URL`; no source-code
fallback credentials remain. The orchestrator metadata store uses its existing
`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and optional `DB_PASSWORD`
configuration. Both connection paths accept `DB_SSLMODE` and default to
`prefer` for compatibility with local development. Set
`DB_SSLMODE=verify-full` with a correctly installed CA for production.
Connections use finite timeouts and application names. Client errors do not
include raw PostgreSQL exception details.

Use separate non-owner service accounts for ingestion/loading, prediction, and
dashboard reads where the current workflow permits. Do not grant the dashboard
DDL, write, schema-owner, or superuser rights. The repository does not apply
permissions automatically. Example SQL is provided in `SECURITY_ARCHITECTURE.md`;
review table/view dependencies and adapt it to the deployed schema before
running it.

## Pipeline and model artifacts

Ingestion checks source files are regular files within the configured data
directory, rejects symlinks, caps CSV size with `MAX_SOURCE_BYTES` (default
512 MiB), restricts stream batch sizes to 1–10,000 rows, and validates fault
rates and intervals. Existing validation and transformation behavior remains
in place.

Prediction and evaluation verify model artifact SHA-256 digests before calling
`joblib.load`. Repository-provided bundles have known digests in
`pipeline/model_security.py`. To use a newly trained or intentionally replaced
bundle, compute its digest through a trusted workflow and set
`MODEL_SHA256_MACHINE_FAILURE`, `MODEL_SHA256_EQUIPMENT_FAULT`, or
`MODEL_SHA256_SENSOR_ANOMALY` in the environment. Never accept a digest
delivered alongside an untrusted model. Prediction inputs must have unique
columns, required feature names, no infinite numeric values, and at most one
million rows.

## Monitoring and deployment configuration

Compose binds Prometheus and Grafana to `127.0.0.1`, pins image versions, and
sets `no-new-privileges`. Set `GRAFANA_ADMIN_PASSWORD`; do not rely on Grafana
defaults. Prometheus reads its scrape bearer token from the ignored local file
`secrets/prometheus_api_token`; it must contain the same token configured as
`API_VIEWER_TOKEN`. Create the file before starting Compose, and ensure the
Prometheus container's unprivileged user can read it. Never commit the file.

The monitoring services are still on a Compose network with the host gateway
available to scrape a host-run API. Do not publish these ports publicly. For a
remote deployment, segment monitoring from OT/industrial control networks,
restrict ingress to management hosts, terminate TLS at a trusted proxy, and
use firewall allowlists.

## Local configuration and startup

From the repository root, create process-local secrets without committing them:

```bash
export API_VIEWER_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(36))')"
export API_OPERATOR_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(36))')"
export API_ADMIN_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(36))')"
export DASHBOARD_USER="maintenance-operator"
export DASHBOARD_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
export DB_SSLMODE="prefer"
export GRAFANA_ADMIN_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
```

Keep these variables in the process environment or an approved secret manager;
do not place generated values in source control. For Prometheus to scrape the
API, configure Uvicorn with the same `API_VIEWER_TOKEN` in its environment.
Set `DATABASE_URL` from an approved secret manager or shell configuration for
pipeline/dashboard access. Also configure `DB_NAME` and `DB_USER` for the
orchestrator metadata store.
Start the API from `orchestrator/` with one worker:

```bash
cd orchestrator
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Start the dashboard from the repository root with its Python dependencies
installed:

```bash
python -m dashboard.app
```

Start monitoring locally with `docker compose up -d` from the repository root.
Before starting Compose, create the ignored Prometheus token file and make it
readable by the container's unprivileged user:

```bash
mkdir -p secrets
printf '%s' "$API_VIEWER_TOKEN" > secrets/prometheus_api_token
chmod 0444 secrets/prometheus_api_token
```

Set `GRAFANA_ADMIN_PASSWORD` in the environment used by Compose. The default
Prometheus scrape target remains the host API on port 8000. Remove the local
token file when monitoring is no longer needed.

`DATABASE_URL` is shown as a placeholder above; URL-encode special characters
in credentials. Configure database certificates and `verify-full` when TLS is
available.
