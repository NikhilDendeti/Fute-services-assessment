from rest_framework import mixins, serializers, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api.errors import ServiceError
from apps.api.mixins import OrgScopedMixin, get_scoped_or_404
from apps.audit.models import record
from apps.changes.models import Comparison
from apps.changes.services.compare import start_comparison
from apps.projects.models import DocumentVersion, Project, VersionFact
from apps.projects.services.state import current_state
from apps.projects.services.versions import create_version
from apps.rbac.constants import Perm


class ProjectSerializer(serializers.ModelSerializer):
    latest_version = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = ["id", "code", "name", "description", "status", "latest_version", "created_at"]
        read_only_fields = ["id", "created_at"]

    def get_latest_version(self, obj):
        v = obj.versions.order_by("-version_number").first()
        return v.version_number if v else None

    def validate_code(self, value):
        org = self.context["request"].org
        qs = Project.objects.for_org(org).filter(code=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Project code already exists.")
        return value


class ProjectViewSet(OrgScopedMixin, mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                     mixins.UpdateModelMixin, viewsets.GenericViewSet):
    model = Project
    serializer_class = ProjectSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    required_permissions = {
        "list": Perm.PROJECT_VIEW, "retrieve": Perm.PROJECT_VIEW,
        "create": Perm.PROJECT_MANAGE, "partial_update": Perm.PROJECT_MANAGE,
    }

    def perform_create(self, serializer):
        project = serializer.save(org=self.request.org, created_by=self.request.user)
        record(org=self.request.org, actor=self.request.user, action="project.created", entity=project,
               request=self.request)


class VersionSerializer(serializers.ModelSerializer):
    uploaded_by = serializers.EmailField(source="uploaded_by.email", read_only=True, default=None)

    class Meta:
        model = DocumentVersion
        fields = ["id", "project", "version_number", "original_filename", "mime_type", "size_bytes",
                  "content_sha256", "uploaded_by", "created_at"]


class VersionDetailSerializer(VersionSerializer):
    facts = serializers.SerializerMethodField()

    class Meta(VersionSerializer.Meta):
        fields = VersionSerializer.Meta.fields + ["content_text", "facts"]

    def get_facts(self, obj):
        return [{"key": f.key, "label": f.label, "value": f.value} for f in VersionFact.objects.filter(version=obj)]


class ProjectVersionsView(APIView):
    required_permissions = {"GET": Perm.VERSION_VIEW, "POST": Perm.VERSION_UPLOAD}
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = "upload"

    def get(self, request, project_id):
        project = get_scoped_or_404(Project, request.org, pk=project_id)
        versions = DocumentVersion.objects.for_org(request.org).filter(project=project).select_related("uploaded_by")
        return Response(VersionSerializer(versions, many=True).data)

    def post(self, request, project_id):
        project = get_scoped_or_404(Project, request.org, pk=project_id)
        upload = request.FILES.get("file")
        if upload is None:
            raise ServiceError("file_required", "Attach a file in the 'file' form field.", 422)
        version = create_version(project=project, user=request.user, uploaded_file=upload, request=request)
        return Response(VersionSerializer(version).data, status=201)


class VersionDetailView(APIView):
    required_permissions = {"GET": Perm.VERSION_VIEW}

    def get(self, request, version_id):
        version = get_scoped_or_404(DocumentVersion, request.org, pk=version_id)
        return Response(VersionDetailSerializer(version).data)


class CurrentStateView(APIView):
    required_permissions = {"GET": Perm.PROJECT_VIEW}

    def get(self, request, project_id):
        project = get_scoped_or_404(Project, request.org, pk=project_id)
        return Response({"project": project.code, "state": current_state(project)})


class ProjectComparisonsView(APIView):
    required_permissions = {"GET": Perm.COMPARISON_VIEW, "POST": Perm.COMPARISON_RUN}
    parser_classes = [JSONParser]
    throttle_scope = "compare"

    def get(self, request, project_id):
        from apps.changes.views import ComparisonSerializer

        project = get_scoped_or_404(Project, request.org, pk=project_id)
        qs = Comparison.objects.for_org(request.org).filter(project=project)
        return Response(ComparisonSerializer(qs, many=True).data)

    def post(self, request, project_id):
        from apps.changes.views import ComparisonSerializer

        project = get_scoped_or_404(Project, request.org, pk=project_id)
        try:
            from_id, to_id = request.data["from_version"], request.data["to_version"]
        except (KeyError, TypeError):
            raise ServiceError("validation_error", "from_version and to_version are required.", 422)
        from_v = get_scoped_or_404(DocumentVersion, request.org, pk=from_id, project=project)
        to_v = get_scoped_or_404(DocumentVersion, request.org, pk=to_id, project=project)
        comparison, ran = start_comparison(membership=request.membership, project=project,
                                           from_version=from_v, to_version=to_v, request=request)
        # 201 = a new comparison was created; 200 = existing/cached. A failed AI run is still a stored,
        # retryable resource: inspect `status` / `error_code` in the body.
        return Response(ComparisonSerializer(comparison).data, status=201 if comparison.attempt_count == 1 and ran else 200)
