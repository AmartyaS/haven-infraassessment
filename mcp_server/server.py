"""
MCP wrapper exposing Haven's Terraform cost-tag check over stdio transport.

Run directly:
    python -m mcp_server.server
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mcp.server import MCPServer

from scripts.cost_tag_check import (
    compute_plan_idempotency_key,
    find_missing_landlord_tag_addresses,
    load_plan,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
MAX_PLAN_BYTES = 10 * 1024 * 1024  # 10 MiB guard against oversized untrusted files

mcp = MCPServer(
    name="haven-cost-tag-check",
    instructions=(
        "Checks Terraform `terraform show -json` plan files for taggable resources "
        "missing a non-blank `landlord_account_id` tag."
    ),
)


def _allowed_root() -> Path:
    configured = os.environ.get("HAVEN_PLAN_ROOT")
    return Path(configured).resolve() if configured else REPO_ROOT


def _resolve_plan_path(plan_path: str) -> Path:
    """Resolve and confine `plan_path` to the allowed workspace directory."""
    if not isinstance(plan_path, str) or not plan_path.strip():
        raise ValueError("plan_path must be a non-empty file path.")

    root = _allowed_root()
    raw = Path(plan_path)
    candidate = (root / raw).resolve() if not raw.is_absolute() else raw.resolve()

    if not candidate.is_relative_to(root):
        raise ValueError(f"Access denied: path must stay within {root}.")
    if not candidate.is_file():
        raise ValueError(f"Plan file not found: {plan_path}")
    if candidate.suffix.lower() != ".json":
        raise ValueError("Plan file must have a .json extension.")
    if candidate.stat().st_size > MAX_PLAN_BYTES:
        raise ValueError(f"Plan file exceeds maximum allowed size ({MAX_PLAN_BYTES} bytes).")

    return candidate


@mcp.tool()
def check_plan(plan_path: str) -> dict[str, Any]:
    """
    Validate a Terraform JSON plan file for `landlord_account_id` cost-attribution tags.

    Returns a dictionary containing `compliant`, `missing_addresses`, `missing_count`,
    and the deterministic `idempotency_key` for the plan.
    """
    resolved_path = _resolve_plan_path(plan_path)
    plan = load_plan(resolved_path)
    missing = find_missing_landlord_tag_addresses(plan)

    return {
        "compliant": len(missing) == 0,
        "missing_addresses": missing,
        "missing_count": len(missing),
        "idempotency_key": compute_plan_idempotency_key(plan),
    }


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
