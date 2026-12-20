# Unified Developer Control Plane

Local-first developer dashboard for the HVA09 active ecosystem.

## Current status

Phase 1 foundation is under development. The first release is deliberately read-only and local-only:

- A version-controlled service registry.
- Health probes only for explicitly configured loopback endpoints.
- A dashboard and JSON API.
- No product database access, credentials, user content, production deployment, or product traffic proxying.

## Quick start

Requires Python 3.11+; runtime and tests use only the Python standard library.

```bash
python3 control_plane.py
```

Open http://127.0.0.1:8765

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

The server binds to loopback by default. Service health checks are disabled until a developer explicitly configures a loopback URL in `config/services.json`.

## Security boundary

This application is a developer tool, not an identity provider, API gateway, deployment controller, or production monitoring agent. It must never be exposed publicly without a separate security design and review. Only loopback HTTP(S) targets are accepted by the initial health collector to prevent SSRF and accidental production probing.

See `docs/ARCHITECTURE.md` and `docs/ROADMAP.md`.
