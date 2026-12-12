"""
Tests for B2/B3: MCP server `check_plan` tool.
"""
import asyncio
import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from mcp_server.server import mcp


def test_mcp_server_exposes_only_check_plan_tool():
    tools = asyncio.run(mcp.list_tools())
    assert [t.name for t in tools] == ["check_plan"]


def test_mcp_check_plan_returns_missing_addresses_for_fixture():
    result = asyncio.run(mcp.call_tool("check_plan", {"plan_path": "fixtures/plan.json"}))

    assert result.is_error is False
    payload = result.structured_content
    assert payload is not None
    assert payload["compliant"] is False
    assert payload["missing_addresses"] == [
        "aws_s3_bucket.listing_media",
        "aws_lambda_function.mls_feed_sync",
        "aws_s3_bucket.scratch",
    ]
    assert payload["missing_count"] == 3
    assert isinstance(payload["idempotency_key"], str) and len(payload["idempotency_key"]) == 64

    text_body = json.loads(result.content[0].text)
    assert text_body["missing_addresses"] == payload["missing_addresses"]


def test_mcp_check_plan_rejects_path_traversal():
    with pytest.raises(ToolError):
        asyncio.run(mcp.call_tool("check_plan", {"plan_path": "../../etc/passwd"}))
