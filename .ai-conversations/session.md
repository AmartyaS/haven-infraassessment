# AI Engineering Log — Haven Platform Infrastructure Assessment

**Role / Perspective:** Senior Data & Platform Engineer  
**Workflow:** Used AI selectively as a second pair of eyes for initial codebase mapping, test scaffolding, and rapid cross-referencing of SDK/environment behavior, while driving all architectural boundaries, data-grain decisions, security constraints, and live verification directly.

---

## 1. Domain & Boundary Audit (Pre-Implementation)

**Engineering Focus:** Establish the authoritative ownership and cost-attribution grain before touching code (`README.md`, `app/models.py`, `app/seed_data.py`, `fixtures/plan.json`).

**Prompt / Direction to AI:**
> Audit the repository layout, domain model, and `k8s/` vs `service/app.py`. Identify read-only constraints, existing misconfigurations in B0, and how the fixture schema maps to the rules in `scripts/cost_tag_check.py`.

**Outcome & Engineering Judgment:**
- Confirmed `LandlordAccount` is the canonical billing and tenancy grain (`LandlordAccount -> Property -> Tenant -> ScreeningReport`), whereas existing fixtures use `tenant_id` inconsistently.
- Verified `k8s/` vs `service/app.py` and isolated three defects:
  1. `k8s/deployment.yaml` probes targeted `/health` (404) instead of separating process liveness (`/healthz`) from ConfigMap readiness (`/ready`).
  2. `k8s/service.yaml` mapped `targetPort: 8081` instead of `8080`.
  3. `service/app.py` queries the Kubernetes API for `ConfigMap/haven-config` using the `photo-api` `ServiceAccount`, requiring a least-privilege `Role` (`resourceNames: ["haven-config"]`, `verbs: ["get"]`) and `RoleBinding` in `k8s/rbac.yaml`.
- Before writing B1 code, documented five edge-case ambiguities and fail-closed assumptions in `ASK.md` (strict 1:1 `PropertyManager` scope, orphan reference handling, `tags_all` precedence, offline validation, and `after_unknown` nulls).

---

## 2. Targeted Code & Design Decisions (B1 & B2)

**Prompt / Direction to AI:**
> Draft `can_access_screening_report` (fail-closed) and `cost_tag_check.py` with pure, reusable plan-parsing helpers so both the CLI and `mcp_server/` share one implementation without subprocess shelling. Include an idempotency mechanism that does not mutate disk state.

**Design Choices & Reviews:**
- **Referential Integrity (`app/access_control.py`):** Chose explicit dictionary lookups (`tenants_by_id`, `properties_by_id`) with fail-closed guards on missing or blank `landlord_account_id` values so stale foreign keys never permit cross-tenant reads of SSN/credit data.
- **Idempotent Pipeline Semantics (`scripts/cost_tag_check.py`):** Rejected a local cache/state file (which would either suppress stdout on repeat CI runs or leave workspace side effects) in favor of pure stateless evaluation paired with `compute_plan_idempotency_key()` (SHA-256 over canonicalized `plan["resource_changes"]`) and in-run address deduplication.
- **Least-Privilege MCP Surface (`mcp_server/server.py`):** Selected `stdio` transport over HTTP/SSE to avoid binding ports or widening network exposure. Chose direct Python module reuse over `subprocess` execution to eliminate command-injection vectors and fragile stdout scraping, and enforced path confinement (`Path.resolve()` + `is_relative_to()`), `.json` extension checks, and a 10 MiB file-size cap on untrusted `plan_path` inputs.

---

## 3. Verification Catches & Corrections

**What the AI initially got wrong:**
1. When generating `tests/test_mcp_server.py`, the AI assumed MCP v1-style imports and camelCase response attributes:
   - Imported `from mcp.server.exceptions import ToolError`
   - Asserted `result.isError is False` and `result.structuredContent`
2. Running `pytest` caught the mistakes immediately:
   - `ModuleNotFoundError: No module named 'mcp.server.exceptions'`
   - `AttributeError: 'CallToolResult' object has no attribute 'isError'. Did you mean: 'is_error'?`

**Where the AI was wrong:**
- In the initial `tests/test_mcp_server.py` test draft, the AI assumed MCP v1 conventions:
  - `from mcp.server.exceptions import ToolError`
  - CamelCase `CallToolResult` fields (`result.isError`, `result.structuredContent`)

**How I caught and corrected it:**
- Running `pytest` surfaced `ModuleNotFoundError: No module named 'mcp.server.exceptions'` and subsequently `AttributeError: 'CallToolResult' object has no attribute 'isError'`.
- Rather than guessing, I inspected the installed `mcp-2.3.0` package symbols (`mcp.server.MCPServer`, `mcp.server.mcpserver.exceptions.ToolError`) and actual `CallToolResult` Pydantic fields (`is_error`, `structured_content`).
- Updated `tests/test_mcp_server.py` and `requirements.txt` (`mcp>=2.0.0` for consistent SDK alignment across Python 3.11 CI and local Python 3.14), after which all **13/13** tests passed (`pytest -v`).

### Catch #2 — Windows `CRLF` Line Endings Breaking Linux CI & Cluster Verification Sequencing

**Failure Observed in GitHub Actions (`b0` job):**
> `Run ./scripts/verify_b0.sh`  
> `env: $'bash\r': No such file or directory` (`exit code 127`)

**Diagnosis & Fix:**
- Checked index line endings via `git ls-files --eol` and found `scripts/verify_b0.sh` stored as `i/crlf` due to Windows `core.autocrlf = true`.
- Normalized `scripts/verify_b0.sh` to `LF` and added `.gitattributes` (`*.sh text eol=lf`) scoped strictly to shell scripts so `app/models.py`, `app/seed_data.py`, `fixtures/plan.json`, and `service/` remained content-identical (`git diff -w 9f6d02f` empty).
- Validated end-to-end in WSL2 (`kind` + Docker Desktop WSL integration):
  - Observed `./scripts/verify_b0.sh` fail transiently when a prior terminating pod occupied `.items[0]`, confirmed pod lifecycle convergence, and re-verified `B0 OK (restarts: 0)` with `{"service": "photo-api", "config": {"max_upload_mb": "25", "region": "us-east-1"}}`.
  - Captured chronological **Before** (`Ready: False`, `/health` probes) and **After** (`Ready: True`, `Restart Count: 0`, `/healthz` + `/ready` probes) `kubectl -n haven describe pod` logs in `TERMINAL_LOG.md`.
