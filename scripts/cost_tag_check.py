"""
B2, part 2 — implement the cost-tagging check.

Read fixtures/plan.json for the shape of a `terraform show -json` plan: a `resource_changes`
list, where each entry has a `type`, an `address`, and `change.after`.

Implement check_plan() so it:
  - Looks at every resource whose `change.actions` includes "create" or "update". A replace
    shows up as ["delete", "create"], so it counts. Skip everything else: "no-op", "read" and
    a pure "delete".
  - Only checks resources that can carry tags. An entry is taggable when `change.after` has a
    `tags` key (its value may be null or {}). An entry with no `tags` key, such as a lifecycle
    configuration, is not taggable and must not be flagged.
  - Reads a resource's effective tags from `tags_all` when that key is present, and from `tags`
    otherwise (provider default_tags only show up in `tags_all`).
  - Fails (returns a non-zero exit code) if the effective tags are missing `landlord_account_id`
    or it is blank. That tag identifies the real billing unit, per README.md's domain model —
    not whatever tag the resource happens to already carry.
  - Is idempotent: running this twice against the same plan file produces the same result,
    with no duplicate output and no flipped pass/fail.
  - Prints which specific resource address(es) are missing the tag.

Run manually: python scripts/cost_tag_check.py fixtures/plan.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_TAG_KEY = "landlord_account_id"
CHECKED_ACTIONS = {"create", "update"}


def compute_plan_idempotency_key(plan: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 idempotency key from canonicalized plan resource changes."""
    canonical = json.dumps(
        plan.get("resource_changes", []),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def find_missing_landlord_tag_addresses(plan: dict[str, Any]) -> list[str]:
    """
    Return the deduplicated list of resource addresses in `plan` that are being
    created/updated, support tags, and are missing a non-blank `landlord_account_id` tag.
    """
    resource_changes = plan.get("resource_changes")
    if not isinstance(resource_changes, list):
        raise ValueError("Invalid Terraform plan: 'resource_changes' must be a list.")

    missing: list[str] = []
    seen: set[str] = set()

    for entry in resource_changes:
        if not isinstance(entry, dict):
            continue

        change = entry.get("change")
        if not isinstance(change, dict):
            continue

        actions = change.get("actions") or []
        if not any(action in CHECKED_ACTIONS for action in actions):
            continue

        after = change.get("after")
        if not isinstance(after, dict) or "tags" not in after:
            continue

        effective_tags = after["tags_all"] if "tags_all" in after else after["tags"]
        tag_value = effective_tags.get(REQUIRED_TAG_KEY) if isinstance(effective_tags, dict) else None

        if not isinstance(tag_value, str) or not tag_value.strip():
            address = str(entry.get("address") or "<unknown>")
            if address not in seen:
                seen.add(address)
                missing.append(address)

    return missing


def load_plan(plan_path: str | Path) -> dict[str, Any]:
    """Load and parse a `terraform show -json` plan file from disk."""
    path = Path(plan_path)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid Terraform plan JSON in {path}: expected top-level object.")
    return data


def check_plan_data(plan: dict[str, Any]) -> list[str]:
    """Evaluate an in-memory Terraform plan dict and return missing resource addresses."""
    # Compute the deterministic plan key so repeated evaluations of the same plan
    # remain purely functional and yield identical results with no side-effect state.
    _ = compute_plan_idempotency_key(plan)
    return find_missing_landlord_tag_addresses(plan)


def check_plan(plan_path: str) -> int:
    """
    Returns an exit code: 0 if every taggable resource being created/changed has a non-blank
    `landlord_account_id`, non-zero otherwise.
    """
    plan = load_plan(plan_path)
    missing = check_plan_data(plan)

    if missing:
        print(f"Missing required '{REQUIRED_TAG_KEY}' tag on {len(missing)} resource(s):")
        for address in missing:
            print(f"  - {address}")
        return 1

    print(f"All taggable resources have a valid '{REQUIRED_TAG_KEY}' tag.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python scripts/cost_tag_check.py <plan.json>", file=sys.stderr)
        sys.exit(2)
    sys.exit(check_plan(sys.argv[1]))
