# Phase 1 Architecture

## Runtime shape

The control plane is a local Python standard-library HTTP server bound to `127.0.0.1:8765`.

- `config/services.json`: explicit service registry.
- `control_plane.py`: registry validation, local health probes, and read-only JSON endpoints.
- `web/index.html`: browser dashboard.
- `tests/`: unit tests for registry and SSRF boundary.

## API

- `GET /` — dashboard.
- `GET /api/services` — validated service registry.
- `GET /api/health` — availability snapshot.

The service health URL is null by default. A developer may configure a local URL after inspecting the target's documented development port and health semantics. The collector rejects non-loopback hostnames, URL credentials and fragments, and does not follow redirects.

## Security properties and limits

- Loopback binding is fixed in this phase.
- No CORS policy is needed because UI and API share an origin.
- No write endpoints, authentication endpoints, database connections, credentials or user payloads.
- Health checks have a 1.5 second timeout and are explicit opt-in per service.
- This is a development utility, not a hardened multi-user service. Do not expose it to a LAN or the internet.
- Python's standard library HTTP server is not intended as a production server.

## Planned adapters

GitHub PR/CI/security evidence, OpenAPI validation, and disposable integration-test orchestration are separate follow-on increments. Each adapter must have bounded permissions, exact-commit evidence, and tests before being enabled.
