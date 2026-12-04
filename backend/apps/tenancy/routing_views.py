"""Admin API for department routing rules. Everything is scoped to the caller's organisation."""
from django.db import IntegrityError
from rest_framework import mixins, serializers, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api.errors import ServiceError
from apps.api.mixins import OrgScopedMixin
from apps.audit.models import record
from apps.changes.services.routing import KEYWORD_RE, MAX_RULES_PER_ORG, load_rules, matching_rules, normalise_keyword
from apps.rbac.constants import Perm
from apps.tenancy.models import Department, RoutingRule
from apps.tenancy.services import get_org_settings


class RoutingRuleSerializer(serializers.ModelSerializer):
    department = serializers.SlugRelatedField(slug_field="key", queryset=Department.objects.all())
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = RoutingRule
        fields = ["id", "department", "department_name", "keyword", "action_template", "is_active"]
        read_only_fields = ["id"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and hasattr(request, "org"):  # a rule can only target this organisation's departments
            self.fields["department"].queryset = Department.objects.for_org(request.org)

    def validate_keyword(self, value):
        value = normalise_keyword(value)
        if not KEYWORD_RE.match(value):
            raise serializers.ValidationError("Use 2-50 lowercase letters, digits, spaces or hyphens.")
        return value

    def validate_action_template(self, value):
        if value and "{" in value.replace("{field}", "").replace("{department}", ""):
            raise serializers.ValidationError("Only {field} and {department} may be used as placeholders.")
        return value


class RoutingRuleViewSet(OrgScopedMixin, mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin,
                         mixins.DestroyModelMixin, viewsets.GenericViewSet):
    model = RoutingRule
    serializer_class = RoutingRuleSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    required_permissions = {k: Perm.DEPARTMENT_MANAGE for k in ("list", "create", "partial_update", "destroy")}

    def get_queryset(self):
        return super().get_queryset().select_related("department")

    def _meta(self, rule):
        return {"keyword": rule.keyword, "department": rule.department.key, "is_active": rule.is_active}

    def perform_create(self, serializer):
        if RoutingRule.objects.for_org(self.request.org).count() >= MAX_RULES_PER_ORG:
            raise ServiceError("rule_limit_reached", f"An organisation can have at most {MAX_RULES_PER_ORG} rules.", 409)
        try:
            rule = serializer.save(org=self.request.org)
        except IntegrityError:
            raise ServiceError("rule_exists", "This department already has a rule with that keyword.", 409)
        record(org=self.request.org, actor=self.request.user, action="routing_rule.created", entity=rule,
               metadata=self._meta(rule), request=self.request)

    def perform_update(self, serializer):
        try:
            rule = serializer.save()
        except IntegrityError:
            raise ServiceError("rule_exists", "This department already has a rule with that keyword.", 409)
        record(org=self.request.org, actor=self.request.user, action="routing_rule.updated", entity=rule,
               metadata=self._meta(rule), request=self.request)

    def perform_destroy(self, instance):
        record(org=self.request.org, actor=self.request.user, action="routing_rule.deleted", entity=instance,
               metadata=self._meta(instance), request=self.request)
        instance.delete()


class RoutingPreviewView(APIView):
    """'If a change were called X, which departments would the rules add?' Lets admins test rules before relying on them."""

    required_permissions = {"POST": Perm.DEPARTMENT_MANAGE}

    def post(self, request):
        field = str(request.data.get("field", "")).strip()
        if not 1 <= len(field) <= 150:
            raise serializers.ValidationError({"field": ["Enter a field name between 1 and 150 characters."]})
        grouped = {}
        for rule in matching_rules(field, load_rules(request.org)):
            entry = grouped.setdefault(rule.department.key, {"department": rule.department.key,
                                                            "department_name": rule.department.name, "keywords": []})
            entry["keywords"].append(rule.keyword)
        return Response({"field": field, "routing_enabled": get_org_settings(request.org).use_routing_rules,
                         "matches": list(grouped.values())})
