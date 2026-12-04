from apps.tenancy.models import OrganisationSettings


def get_org_settings(org):
    settings_obj, _ = OrganisationSettings.objects.get_or_create(org=org)
    return settings_obj


def ensure_default_rules(org):
    """Create the starter routing rules ONCE per organisation (idempotent). An admin who later deletes them is not
    overridden, because routing_defaults_seeded stays True. Returns the number of rules created."""
    from apps.changes.services.routing import DEFAULT_KEYWORDS
    from apps.tenancy.models import Department, OrganisationSettings, RoutingRule

    org_settings = get_org_settings(org)
    if org_settings.routing_defaults_seeded:
        return 0
    created = 0
    for dept in Department.objects.for_org(org):
        for keyword in DEFAULT_KEYWORDS.get(dept.key, []):
            _, new = RoutingRule.objects.get_or_create(org=org, department=dept, keyword=keyword)
            created += new
    OrganisationSettings.objects.filter(pk=org_settings.pk).update(routing_defaults_seeded=True)
    return created
