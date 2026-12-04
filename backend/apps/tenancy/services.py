from apps.tenancy.models import OrganisationSettings


def get_org_settings(org):
    settings_obj, _ = OrganisationSettings.objects.get_or_create(org=org)
    return settings_obj
