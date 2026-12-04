import re

from rest_framework import mixins, serializers, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api.mixins import OrgScopedMixin
from apps.audit.models import record
from apps.rbac.constants import Perm
from apps.tenancy.models import Department, OrganisationSettings
from apps.tenancy.services import get_org_settings


class OrgSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganisationSettings
        fields = ["display_name", "primary_color", "logo_url", "timezone", "require_review_comment",
                  "ban_self_approval", "required_approvals", "use_routing_rules", "daily_ai_limit", "max_upload_kb",
                  "ai_model"]

    def validate_timezone(self, value):
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise serializers.ValidationError("Use an IANA timezone name such as Asia/Kolkata.")
        return value

    def validate_primary_color(self, value):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", value):
            raise serializers.ValidationError("Use a hex colour such as #1f6feb.")
        return value

    def validate_required_approvals(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Must be between 1 and 5.")
        return value

    def validate_max_upload_kb(self, value):
        if not 1 <= value <= 5120:
            raise serializers.ValidationError("Must be between 1 and 5120.")
        return value


def org_payload(org):
    return {"slug": org.slug, "name": org.name, "settings": OrgSettingsSerializer(get_org_settings(org)).data}


class OrgView(APIView):
    required_permissions = {"GET": Perm.ORG_VIEW}

    def get(self, request):
        return Response(org_payload(request.org))


class OrgSettingsView(APIView):
    required_permissions = {"PATCH": Perm.ORG_MANAGE}

    def patch(self, request):
        ser = OrgSettingsSerializer(get_org_settings(request.org), data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        record(org=request.org, actor=request.user, action="org.settings_updated",
               metadata={"fields": list(request.data.keys())}, request=request)
        return Response(ser.data)


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "key", "name"]
        read_only_fields = ["id"]

    def validate_key(self, value):
        org = self.context["request"].org
        if Department.objects.for_org(org).filter(key=value).exists():
            raise serializers.ValidationError("Department key already exists.")
        return value


class DepartmentViewSet(OrgScopedMixin, mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    model = Department
    serializer_class = DepartmentSerializer
    required_permissions = {"list": Perm.ORG_VIEW, "create": Perm.DEPARTMENT_MANAGE}

    def perform_create(self, serializer):
        serializer.save(org=self.request.org)
