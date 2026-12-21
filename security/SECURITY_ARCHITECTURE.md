# Security Architecture

## Protected components and trust boundaries

```text
Operator / viewer
      | HTTPS recommended; bearer token
      v
FastAPI orchestrator ---- viewer token ----> Prometheus
      | admin/operator/viewer roles                    |
      | parameterized SQL / DB URL                     v
      v                                             Grafana
PostgreSQL <--- DB URL --- dashboard                   |
      ^             Basic auth (HTTPS required)         |
      |                                                  |
      +--- pipeline ingestion -> validation -> transform +-> prediction
                       trusted local files                 trusted model
```

- API and dashboard clients are untrusted; credentials are configured out of
  band and must never be embedded in source or browser assets.
- Pipeline input files are untrusted data. CSV validation/quarantine remains
  the data contract boundary before transformation and database loading.
- PostgreSQL is a separate trust boundary. Application access should use
  narrowly scoped roles and TLS where supported.
- Model artifacts are executable serialized Python objects. Integrity is
  checked against a trusted digest before deserialization.
- Prometheus and Grafana are administrative monitoring services and are
  restricted to loopback host ports by the supplied Compose configuration.

## Authentication flow

1. FastAPI reads configured role tokens when processing a protected request.
2. The client sends an `Authorization: Bearer ...` header.
3. The token is compared against configured values using constant-time
   comparison; only the role is returned to the authorization dependency.
4. Missing/invalid credentials receive `401`; valid but insufficient roles
   receive `403`; missing/invalid server-side token configuration fails closed
   with `503`.
5. Authentication and authorization events are logged without token values.

The dashboard uses a separate HTTP Basic account. Missing or weak credentials
disable access with `503`. Basic authentication is not a substitute for TLS.

## Authorization model

`VIEWER < OPERATOR < ADMIN` is cumulative. Read operations, health, backfill
status and metrics require viewer or higher. DAG trigger and backfill submission
require operator or admin. Pause and resume require admin. The API does not
currently have tenant-level access control; any authorized viewer can inspect
all registered DAGs and execution history.

## Data protection and monitoring

- Database credentials are required from environment configuration, and raw
  driver errors are withheld from clients.
- SQL values use parameter binding in existing persistence/loading paths;
  schema and table identifiers are separately quoted by database helpers.
- Backfill and ingestion sizes are bounded; request and response data are not
  cached by clients through API/dashboard response headers.
- Sensor validation and quarantine retain the existing pipeline data-contract
  behavior.
- Model integrity checks happen before unpickling; trusted model hashes are
  maintained separately from runtime model inputs.
- Prometheus scrape requests use the viewer bearer credential. Grafana's admin
  password is required through environment configuration.

## Segmentation and least privilege

The sample Compose stack is intended for local development. Keep monitoring
ports bound to loopback. In a deployment, place dashboard/API, data processing,
PostgreSQL, and monitoring in separately controlled network zones. Allow only
required flows: operator clients to API, dashboard to PostgreSQL read views,
pipeline services to the required input storage/database tables, and
Prometheus to API metrics. Restrict PostgreSQL to application subnets; never
expose it to the public Internet or directly to the OT control plane.

The following is an illustrative, manually reviewed SQL pattern, not an
automatically applied migration. Adjust table/view names and the schema before
running it. Create separate service users using secrets managed by the DBA:

```sql
-- Example only: replace role names and review object ownership first.
REVOKE CREATE ON SCHEMA industrial FROM PUBLIC;
GRANT USAGE ON SCHEMA industrial TO maintenance_dashboard;
GRANT SELECT ON ALL TABLES IN SCHEMA industrial TO maintenance_dashboard;
ALTER DEFAULT PRIVILEGES IN SCHEMA industrial
  GRANT SELECT ON TABLES TO maintenance_dashboard;
```

Do not grant `CREATE`, `DROP`, ownership, or superuser privileges to the
dashboard account. Restrict the pipeline's write privileges to the tables it
actually loads; the exact grants depend on the deployment's schema owner and
prediction workflow.

## Remaining risks

- No external identity provider, token revocation service, or automated token
  rotation is implemented.
- No API rate limiter or complete chunked-request body limit exists; enforce
  these at the reverse proxy.
- Dashboard Basic authentication requires HTTPS outside loopback.
- No production database roles, grants, firewall rules, certificates, or
  network segmentation are applied by this repository.
- Pickle/joblib remains unsafe if an attacker can alter both the artifact and
  trusted digest configuration.
- Local filesystem permissions and secret-store protection remain deployment
  responsibilities.
- The application has not been started against PostgreSQL or exercised in a
  deployed environment in this session.
