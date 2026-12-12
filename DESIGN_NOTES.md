# Design Notes

## B2 — idempotency key

State exactly what key your `cost_tag_check.py` uses to decide a plan has already been
checked/reported on. Use the word "idempotency" in your explanation.

The exact idempotency key used by `scripts/cost_tag_check.py` (`compute_plan_idempotency_key`) is the **SHA-256 hex digest of the canonicalized JSON array `plan["resource_changes"]`** (`json.dumps(plan.get("resource_changes", []), sort_keys=True, separators=(",", ":"))`).

Why this ensures **idempotency**:
- Two runs on the same plan (or two plans with identical `resource_changes` regardless of JSON key ordering or whitespace formatting) produce the exact same idempotency key.
- Because `check_plan()` and `check_plan_data()` are completely pure and stateless (no mutable global cache, no append-only report file, and in-run deduplication of resource addresses), evaluating a plan with the same idempotency key always yields the identical exit code (`0` or `1`) and identical stdout with no duplicated lines or flipped pass/fail state.

## B3 — MCP wrapper

Which MCP transport did you use, and why? What can your tool access, and how did you limit
that? What input does it read that you don't control, and how do you handle it?

- **Transport (`stdio`):** The server runs over **`stdio`** (`mcp.run(transport="stdio")`) using the official MCP Python SDK (`mcp.server.MCPServer`). `stdio` is the right fit for a local CLI/CI inspection tool because the MCP host spawns and communicates with it over standard input/output without binding a network port, avoiding local port collisions and remote network exposure.
- **Access scope & limits:** The server exposes **only one read-only tool (`check_plan`)** and has no write tools, no shell execution, and no AWS/Terraform CLI calls. Filesystem reads are confined by `_resolve_plan_path()` to `.json` regular files under `_allowed_root()` (defaulting to the repository root, or `HAVEN_PLAN_ROOT` if explicitly configured), enforced via `Path.resolve()` + `Path.is_relative_to()` and a 10 MiB (`MAX_PLAN_BYTES`) file-size limit.
- **Untrusted inputs & handling:**
  1. **`plan_path` argument (from the MCP caller/LLM):** Validated to be a non-empty string, canonicalized via `resolve()`, rejected if it traverses outside the allowed root (`../` or absolute paths elsewhere), rejected if not an existing regular `.json` file, and rejected if larger than 10 MiB. It is never passed to a shell or subprocess.
  2. **Plan JSON file contents (externally generated):** Parsed strictly with `json.load()` (never evaluated), validated at top level (`dict` with `resource_changes` as a `list`), and walked defensively—ignoring unknown keys and malformed entries while returning structured JSON (`compliant`, `missing_addresses`, `missing_count`, `idempotency_key`) or raising a controlled `ValueError` surfaced cleanly as an MCP `ToolError`.

## Any other decision with a non-obvious alternative

1. **Pure stateless checking vs. persistent cache file for idempotency:** Rather than writing a `.cost_tag_check_state` file to track seen plan hashes (which would either suppress stdout on repeat runs—breaking CLI/CI callers expecting consistent output—or leave untracked artifacts in the workspace), `cost_tag_check.py` computes the deterministic SHA-256 idempotency key over canonical `resource_changes` and evaluates statelessly.
2. **Shared Python library functions vs. subprocess wrapping in `mcp_server/`:** Instead of having `mcp_server/server.py` spawn `scripts/cost_tag_check.py` as a subprocess and scrape stdout, both the CLI and the MCP tool call the same pure helpers (`load_plan`, `find_missing_landlord_tag_addresses`, `compute_plan_idempotency_key`). This avoids subprocess overhead, command-injection risks, and brittle stdout parsing.
3. **Scoped Kubernetes `Role` with `resourceNames` vs. namespace-wide ConfigMap read:** In `k8s/rbac.yaml`, the `photo-api-config-reader` `Role` restricts `get` access specifically to `resourceNames: ["haven-config"]` (and omits `list`/`watch`), adhering to least privilege so `photo-api` cannot read other ConfigMaps or Secrets in the `haven` namespace.
4. **Canonical `tags_all` precedence over `tags`:** Following the spec in `scripts/cost_tag_check.py`, when `tags_all` is present in `change.after`, it is treated as the authoritative merged tag map (capturing AWS provider `default_tags`), falling back to `tags` only when `tags_all` is absent.
