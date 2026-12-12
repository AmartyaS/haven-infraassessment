"""
Tests for B1/B2 part 2: Terraform plan landlord_account_id cost-tagging check.
"""
import copy
import json
from pathlib import Path

from scripts.cost_tag_check import (
    check_plan,
    check_plan_data,
    compute_plan_idempotency_key,
)

FIXTURE_PLAN = Path(__file__).resolve().parent.parent / "fixtures" / "plan.json"


def test_fixture_plan_flags_expected_resources(capsys):
    exit_code = check_plan(str(FIXTURE_PLAN))
    captured = capsys.readouterr()

    assert exit_code != 0

    expected_flagged = [
        "aws_s3_bucket.listing_media",
        "aws_lambda_function.mls_feed_sync",
        "aws_s3_bucket.scratch",
    ]
    for address in expected_flagged:
        assert address in captured.out

    expected_not_flagged = [
        "aws_s3_bucket.landlord_media[0]",
        "aws_lambda_function.screening_report_export",
        "aws_s3_bucket_lifecycle_configuration.listing_media_archive",
        "aws_lambda_function.report_worker",
        "aws_s3_bucket.audit_logs",
        "aws_lambda_function.legacy_exporter",
        "aws_lambda_function.notifier",
    ]
    for address in expected_not_flagged:
        assert address not in captured.out


def test_check_plan_is_idempotent_on_fixture(capsys):
    rc_first = check_plan(str(FIXTURE_PLAN))
    out_first = capsys.readouterr().out

    rc_second = check_plan(str(FIXTURE_PLAN))
    out_second = capsys.readouterr().out

    assert rc_first == rc_second != 0
    assert out_first == out_second


def test_modified_plan_passes_when_all_taggable_resources_tagged(tmp_path, capsys):
    plan = json.loads(FIXTURE_PLAN.read_text(encoding="utf-8"))
    for entry in plan["resource_changes"]:
        if entry["address"] in {
            "aws_s3_bucket.listing_media",
            "aws_lambda_function.mls_feed_sync",
            "aws_s3_bucket.scratch",
        }:
            entry["change"]["after"]["tags"] = {"landlord_account_id": "la-001"}

    modified_plan_path = tmp_path / "modified_plan.json"
    modified_plan_path.write_text(json.dumps(plan), encoding="utf-8")

    rc_first = check_plan(str(modified_plan_path))
    out_first = capsys.readouterr().out
    rc_second = check_plan(str(modified_plan_path))
    out_second = capsys.readouterr().out

    assert rc_first == rc_second == 0
    assert out_first == out_second


def test_generic_in_memory_plan_variants():
    in_memory_plan = {
        "format_version": "1.2",
        "resource_changes": [
            {
                "address": "aws_rds_cluster.blank_tag",
                "type": "aws_rds_cluster",
                "change": {
                    "actions": ["create"],
                    "after": {"tags": {"landlord_account_id": "   "}},
                },
            },
            {
                "address": "aws_ecs_service.replace_untagged",
                "type": "aws_ecs_service",
                "change": {
                    "actions": ["delete", "create"],
                    "after": {"tags": {"tenant_id": "ten-001"}},
                },
            },
            {
                "address": "aws_sqs_queue.default_tags_ok",
                "type": "aws_sqs_queue",
                "change": {
                    "actions": ["update"],
                    "after": {
                        "tags": {},
                        "tags_all": {"landlord_account_id": "la-002"},
                    },
                },
            },
            {
                "address": "aws_iam_role_policy.non_taggable",
                "type": "aws_iam_role_policy",
                "change": {
                    "actions": ["create"],
                    "after": {"policy": "{}"},
                },
            },
            {
                "address": "aws_s3_bucket.data_read_only",
                "type": "aws_s3_bucket",
                "change": {
                    "actions": ["read"],
                    "after": {"tags": {}},
                },
            },
        ],
    }

    assert check_plan_data(in_memory_plan) == [
        "aws_rds_cluster.blank_tag",
        "aws_ecs_service.replace_untagged",
    ]


def test_idempotency_key_deterministic_and_content_sensitive():
    plan = json.loads(FIXTURE_PLAN.read_text(encoding="utf-8"))
    modified = copy.deepcopy(plan)
    modified["resource_changes"][1]["change"]["after"]["tags"]["landlord_account_id"] = "la-001"

    assert compute_plan_idempotency_key(plan) == compute_plan_idempotency_key(plan)
    assert compute_plan_idempotency_key(plan) != compute_plan_idempotency_key(modified)
