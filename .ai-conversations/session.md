# AI Conversation Log — Haven Platform Infrastructure Assessment

This log records the prompts, AI outputs, verification steps, and corrections made while completing the assessment in `haven-infra-assessment`.

---

## Session 1 — Repository Analysis & Architectural Scoping

**User Prompt:**
> Analise the entire repo

**AI Summary / Key Findings:**
- Mapped the domain hierarchy from `README.md`, `app/models.py`, and `app/seed_data.py`:
  `LandlordAccount` (billing & tenancy unit) → `Property` → `Tenant` → `ScreeningReport`, with `PropertyManager` scoped 1:1 to `LandlordAccount`.
- Identified the protected read-only files (`app/models.py`, `app/seed_data.py`, `fixtures/plan.json`, `service/`).
- Identified three B0 defects in `k8s/` by comparing against `service/app.py`:
  1. `k8s/deployment.yaml` probes hit `/health` (404) instead of `/ready` (readiness) and `/healthz` (liveness).
  2. `k8s/service.yaml` set `targetPort: 8081` while `service/app.py` listens on `8080`.
  3. No RBAC `Role`/`RoleBinding` existed for `ServiceAccount` `photo-api` to `get` `ConfigMap` `haven-config`.
- Evaluated all 10 entries in `fixtures/plan.json` against the `scripts/cost_tag_check.py` docstring rules (4 pass, 3 fail, 3 skipped).

---

## Session 2 — Full Implementation & Narration Guide

**User Prompt:**
> Develop the complete assignemtn and add it to repo. Also provide me proper narration for each addition in the code base to say while recording

**AI Output / Implementation Summary:**
- **B0 (`k8s/`, `B0.md`, `TERMINAL_LOG.md`):**
  - Updated `k8s/deployment.yaml` (`/ready` and `/healthz`) and `k8s/service.yaml` (`targetPort: 8080`).
  - Created `k8s/rbac.yaml` with least-privilege `Role` `photo-api-config-reader` (`resourceNames: ["haven-config"]`, `verbs: ["get"]`) and `RoleBinding`.
  - Documented root causes in `B0.md`.
- **Pre-B1 (`ASK.md`):**
  - Recorded 5 Product Owner questions and working assumptions covering 1:1 `PropertyManager` scoping, fail-closed missing-record handling, shared resource tagging & `tags_all`, offline string validation, and `after_unknown` nulls.
- **B1 (`app/access_control.py`, `scripts/cost_tag_check.py`, tests, `DESIGN_NOTES.md`):**
  - Implemented `can_access_screening_report()` walking `ScreeningReport -> Tenant -> Property -> LandlordAccount`, failing closed on missing or blank IDs.
  - Implemented `check_plan()`, `check_plan_data()`, `find_missing_landlord_tag_addresses()`, and `compute_plan_idempotency_key()` (SHA-256 of canonicalized `plan["resource_changes"]`) for stateless, idempotent plan validation.
  - Added 10 unit tests across `tests/test_access_control.py` and `tests/test_cost_tag_check.py` (all 10 passed).
- **B2 (`mcp_server/`, `requirements.txt`, `tests/test_mcp_server.py`, `DESIGN_NOTES.md`):**
  - Built `mcp_server/server.py` over `stdio` transport exposing one read-only tool `check_plan(plan_path)`, confined to `.json` files under `REPO_ROOT` (`_resolve_plan_path`) and capped at 10 MiB.

---

## Catch & Correction #1 — MCP Python SDK v2.3.0 API & Field Names

**What the AI initially got wrong:**
1. When generating `tests/test_mcp_server.py`, the AI assumed MCP v1-style imports and camelCase response attributes:
   - Imported `from mcp.server.exceptions import ToolError`
   - Asserted `result.isError is False` and `result.structuredContent`
2. Running `pytest` caught the mistakes immediately:
   - `ModuleNotFoundError: No module named 'mcp.server.exceptions'`
   - `AttributeError: 'CallToolResult' object has no attribute 'isError'. Did you mean: 'is_error'?`

**Correction Applied:**
- Inspected the installed `mcp-2.3.0` package (`mcp.server.mcpserver.exceptions` and `CallToolResult`) instead of relying on assumed SDK conventions.
- Fixed `tests/test_mcp_server.py` to import `from mcp.server.mcpserver.exceptions import ToolError` and read `result.is_error` and `result.structured_content`.
- Re-ran `.venv\Scripts\python.exe -m pytest -v` → **13 passed in 1.19s**.

---

## Catch & Correction #2 — Windows CRLF Breaking `./scripts/verify_b0.sh` in Linux CI & WSL Docker Integration

**Prompt / Failure Observed:**
> Run ./scripts/verify_b0.sh
> env: $'bash\r': No such file or directory
> Error: Process completed with exit code 127.

**Diagnosis & Correction:**
- Because the repo was checked out and pushed on Windows (`core.autocrlf = true`), `scripts/verify_b0.sh` had `CRLF` (`\r\n`) stored in the git index (`i/crlf`), causing `ubuntu-latest` in `.github/workflows/verify.yml` to fail interpreting the shebang.
- Converted `scripts/verify_b0.sh` to `LF` (`\n`) and added `.gitattributes` (`*.sh text eol=lf`) so Windows Git preserves `LF` on shell scripts without altering any read-only assessment files.
- Verified locally in WSL2 (`kind` + Docker Desktop WSL integration):
  - `./scripts/verify_b0.sh` returned `{"service": "photo-api", "config": {"max_upload_mb": "25", "region": "us-east-1"}}` and `B0 OK (restarts: 0)`.
  - Captured both **Before fixes** (`Ready: False`, probes on `/health`) and **After fixes** (`1/1 Running`, `Ready: True`, probes on `/ready` and `/healthz`) `kubectl -n haven describe pod -l app=photo-api` outputs in `TERMINAL_LOG.md`.
