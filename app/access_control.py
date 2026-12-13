"""
B2, part 1 — implement can_access_screening_report().

Read README.md's domain model first. A ScreeningReport belongs to a Tenant, a Tenant belongs to
a Property, and a Property belongs to a LandlordAccount. A PropertyManager is scoped to exactly
one LandlordAccount.

Work out from that hierarchy which boundary actually gates access to a ScreeningReport.
"""
from app.models import Property, PropertyManager, ScreeningReport, Tenant


def can_access_screening_report(
    actor: PropertyManager,
    report: ScreeningReport,
    *,
    properties: list[Property],
    tenants: list[Tenant],
) -> bool:
    """
    Return True if actor may view report, False otherwise.

    Traverses ScreeningReport -> Tenant -> Property -> LandlordAccount and enforces
    that the owning Property's landlord_account_id matches actor.landlord_account_id.
    Fails closed (returns False) if any record or ID needed for resolution is missing.
    """
    if actor is None or report is None:
        return False
    if not actor.landlord_account_id or not report.tenant_id:
        return False

    tenants_by_id = {t.id: t for t in tenants}
    tenant = tenants_by_id.get(report.tenant_id)
    if tenant is None or not tenant.property_id:
        return False

    properties_by_id = {p.id: p for p in properties}
    prop = properties_by_id.get(tenant.property_id)
    if prop is None or not prop.landlord_account_id:
        return False

    return prop.landlord_account_id == actor.landlord_account_id
