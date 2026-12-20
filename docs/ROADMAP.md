# Delivery Roadmap

## Phase 1 — Local control-plane foundation
- [x] Establish repository and local-only architecture.
- [x] Add explicit service registry for active ecosystem components.
- [x] Add loopback-only health collector and dashboard.
- [x] Add unit tests for registry validation and unsafe-target rejection.
- [ ] Run automated tests and static checks on the exact PR commit.

## Phase 2 — Repository and CI evidence
- Read-only GitHub adapter for repository, PR, workflow and CodeQL state.
- Evidence always keyed by repository and exact commit SHA.
- No write access, workflow dispatch, merge, or repository-setting mutations.

## Phase 3 — API contract visibility
- Inventory existing OpenAPI documents and generated API surfaces.
- Add schema linting and compatibility tests using pinned tool versions.
- Keep contract source and ownership in the service repositories.

## Phase 4 — Disposable integration testing
- Local Compose profile with synthetic fixtures only.
- Test orchestration with explicit allowlisted commands.
- Capture logs and artifacts with sensitive payloads redacted.

## Phase 5 — AI Core integration readiness
- No application traffic until workload authentication and delegated-grant verification are implemented and negative security tests pass.
- AI Chat App must remain functional when AI Core is unavailable.

## Explicitly out of scope
Production deployment, production credentials, database migrations, shared login/session, public exposure, paid infrastructure, and product traffic routing.
