from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api.errors import ServiceError
from apps.api.mixins import OrgScopedMixin, get_scoped_or_404, uuid_param
from apps.changes.models import AIRun, Change, ChangeImpact, Comparison, Decision
from apps.changes.services.compare import start_comparison
from apps.changes.services.review import decide_change
from apps.rbac.constants import Perm


class ComparisonSerializer(serializers.ModelSerializer):
    from_version_number = serializers.IntegerField(source="from_version.version_number", read_only=True)
    to_version_number = serializers.IntegerField(source="to_version.version_number", read_only=True)
    change_count = serializers.SerializerMethodField()

    class Meta:
        model = Comparison
        fields = ["id", "project", "from_version", "to_version", "from_version_number", "to_version_number",
                  "status", "error_code", "error_message", "attempt_count", "change_count", "prompt_version", "has_warnings",
                  "created_at", "completed_at"]

    def get_change_count(self, obj):
        return obj.changes.count()


class AIRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIRun
        fields = ["id", "attempt_no", "model", "status", "tokens_in", "tokens_out", "latency_ms",
                  "error_detail", "validation_notes", "guardrail_findings", "started_at"]


class ComparisonDetailView(APIView):
    required_permissions = {"GET": Perm.COMPARISON_VIEW}

    def get(self, request, comparison_id):
        comparison = get_scoped_or_404(Comparison, request.org, pk=comparison_id)
        return Response(ComparisonSerializer(comparison).data)


class ComparisonRunsView(APIView):
    required_permissions = {"GET": Perm.COMPARISON_VIEW}

    def get(self, request, comparison_id):
        comparison = get_scoped_or_404(Comparison, request.org, pk=comparison_id)
        return Response(AIRunSerializer(AIRun.objects.for_org(request.org).filter(comparison=comparison), many=True).data)


class ComparisonRetryView(APIView):
    required_permissions = {"POST": Perm.COMPARISON_RUN}
    throttle_scope = "compare"

    def post(self, request, comparison_id):
        c = get_scoped_or_404(Comparison, request.org, pk=comparison_id)
        if c.status == Comparison.Status.SUCCEEDED:
            raise ServiceError("already_succeeded", "This comparison already succeeded.", 409)
        comparison, _ = start_comparison(membership=request.membership, project=c.project,
                                         from_version=c.from_version, to_version=c.to_version, request=request)
        return Response(ComparisonSerializer(comparison).data)


class ImpactSerializer(serializers.ModelSerializer):
    department = serializers.SlugRelatedField(slug_field="key", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = ChangeImpact
        fields = ["department", "department_name", "suggested_action", "is_inferred", "source"]


class DecisionSerializer(serializers.ModelSerializer):
    decided_by = serializers.EmailField(source="decided_by.email", read_only=True, default=None)

    class Meta:
        model = Decision
        fields = ["id", "decision", "comment", "decided_by", "created_at"]


class ChangeSerializer(serializers.ModelSerializer):
    project_code = serializers.CharField(source="project.code", read_only=True)
    impacts = ImpactSerializer(many=True, read_only=True)

    class Meta:
        model = Change
        fields = ["id", "project", "project_code", "comparison", "field_key", "field_label", "change_type",
                  "old_value", "new_value", "evidence_old", "evidence_new", "evidence_verified", "is_inferred",
                  "status", "decided_at", "impacts", "created_at"]


class ChangeDetailSerializer(ChangeSerializer):
    decisions = DecisionSerializer(many=True, read_only=True)

    class Meta(ChangeSerializer.Meta):
        fields = ChangeSerializer.Meta.fields + ["decisions"]


class DecideSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)


def _view_perm_for(status):
    return Perm.CHANGE_VIEW_APPROVED if status == Change.Status.APPROVED else Perm.CHANGE_VIEW_PENDING


class ChangeViewSet(OrgScopedMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Pending/rejected changes need change.view_pending; approved ones need change.view_approved."""

    model = Change
    serializer_class = ChangeSerializer
    parser_classes = [JSONParser]
    throttle_scope = None

    def get_required_permission(self, request):
        act = getattr(self, "action", None)
        if act == "list":
            status = request.query_params.get("status", Change.Status.PENDING)
            if status not in Change.Status.values:
                raise ServiceError("invalid_status", "status must be pending, approved or rejected.", 422)
            return _view_perm_for(status)
        if act in ("approve", "reject"):
            return Perm.CHANGE_REVIEW
        if act in ("retrieve", "decisions"):
            return None  # membership is enough here; per-object check in get_object()
        return "__deny__"  # unknown action -> nobody has this permission

    def get_queryset(self):
        qs = super().get_queryset().select_related("project").prefetch_related("impacts__department")
        p = self.request.query_params if not getattr(self, "swagger_fake_view", False) else {}
        if p.get("project"):
            qs = qs.filter(project_id=uuid_param(p["project"], "project"))
        if p.get("comparison"):
            qs = qs.filter(comparison_id=uuid_param(p["comparison"], "comparison"))
        if p.get("department"):
            qs = qs.filter(impacts__department__key=p["department"]).distinct()
        if self.action == "list":
            qs = qs.filter(status=p.get("status", Change.Status.PENDING))
        return qs

    def get_object(self):
        obj = super().get_object()
        if not self.request.membership.has_perm(_view_perm_for(obj.status)):
            raise NotFound()  # do not reveal that a pending change exists to users who cannot see it
        return obj

    def get_serializer_class(self):
        return ChangeDetailSerializer if self.action == "retrieve" else ChangeSerializer

    def retrieve(self, request, *args, **kwargs):
        return Response(ChangeDetailSerializer(self.get_object()).data)

    @action(detail=True, methods=["get"])
    def decisions(self, request, pk=None):
        return Response(DecisionSerializer(self.get_object().decisions.all(), many=True).data)

    def _decide(self, request, pk, decision):
        ser = DecideSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        change = decide_change(membership=request.membership, change_id=pk, decision=decision,
                               comment=ser.validated_data["comment"], request=request)
        return Response(ChangeDetailSerializer(change).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._decide(request, pk, Decision.Choice.APPROVE)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._decide(request, pk, Decision.Choice.REJECT)


class FeedView(ListAPIView):
    """Approved-change feed. Pending and rejected changes never appear here."""

    serializer_class = ChangeSerializer
    required_permissions = {"GET": Perm.CHANGE_VIEW_APPROVED}

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Change.objects.none()
        qs = (Change.objects.for_org(self.request.org).filter(status=Change.Status.APPROVED)
              .select_related("project").prefetch_related("impacts__department").order_by("-decided_at"))
        p = self.request.query_params
        if p.get("project"):
            qs = qs.filter(project_id=uuid_param(p["project"], "project"))
        if p.get("department"):
            qs = qs.filter(impacts__department__key=p["department"]).distinct()
        return qs
