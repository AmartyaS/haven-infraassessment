"""
Tests for B1/B2 part 1: tenant-isolated screening report access control.
"""
from app.access_control import can_access_screening_report
from app.models import Property, PropertyManager, ScreeningReport, Tenant


def _by_id(items, item_id):
    return next(item for item in items if item.id == item_id)


def test_property_manager_allowed_own_account_reports(
    property_managers, properties, tenants, screening_reports
):
    pm_001 = _by_id(property_managers, "pm-001")
    rep_001 = _by_id(screening_reports, "rep-001")
    rep_003 = _by_id(screening_reports, "rep-003")

    assert can_access_screening_report(pm_001, rep_001, properties=properties, tenants=tenants) is True
    assert can_access_screening_report(pm_001, rep_003, properties=properties, tenants=tenants) is True


def test_property_manager_denied_cross_account_report(
    property_managers, properties, tenants, screening_reports
):
    pm_001 = _by_id(property_managers, "pm-001")
    pm_002 = _by_id(property_managers, "pm-002")
    rep_001 = _by_id(screening_reports, "rep-001")
    rep_002 = _by_id(screening_reports, "rep-002")

    assert can_access_screening_report(pm_001, rep_002, properties=properties, tenants=tenants) is False
    assert can_access_screening_report(pm_002, rep_001, properties=properties, tenants=tenants) is False


def test_fail_closed_when_tenant_not_found(property_managers, properties, tenants):
    pm_001 = _by_id(property_managers, "pm-001")
    orphan_report = ScreeningReport(
        id="rep-999", tenant_id="ten-999", ssn_last4="0000", credit_score=700
    )

    assert (
        can_access_screening_report(pm_001, orphan_report, properties=properties, tenants=tenants)
        is False
    )


def test_fail_closed_when_property_not_found(property_managers, properties):
    pm_001 = _by_id(property_managers, "pm-001")
    orphan_tenant = Tenant(id="ten-999", name="Ghost", property_id="prop-999")
    report = ScreeningReport(
        id="rep-999", tenant_id="ten-999", ssn_last4="0000", credit_score=700
    )

    assert (
        can_access_screening_report(
            pm_001, report, properties=properties, tenants=[orphan_tenant]
        )
        is False
    )


def test_fail_closed_when_landlord_account_id_blank():
    pm_blank = PropertyManager(id="pm-blank", name="Blank", landlord_account_id="")
    prop_blank = Property(id="prop-blank", landlord_account_id="", address="1 Unknown Rd")
    tenant = Tenant(id="ten-blank", name="Blank", property_id="prop-blank")
    report = ScreeningReport(
        id="rep-blank", tenant_id="ten-blank", ssn_last4="0000", credit_score=700
    )

    assert (
        can_access_screening_report(
            pm_blank, report, properties=[prop_blank], tenants=[tenant]
        )
        is False
    )
