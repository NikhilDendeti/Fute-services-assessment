from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework import mixins, serializers, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api.errors import ServiceError
from apps.api.mixins import OrgScopedMixin
from apps.audit.models import record
from apps.rbac.constants import Perm
from apps.rbac.models import Membership, Permission, Role, RolePermission
from apps.tenancy.models import Department

User = get_user_model()


class PermissionListView(APIView):
    required_permissions = {"GET": Perm.ROLE_MANAGE}

    def get(self, request):
        return Response(list(Permission.objects.order_by("code").values("code", "description")))


def _assert_can_grant(membership, codes):
    """Privilege-escalation guard: you can only hand out permissions you hold yourself."""
    missing = set(codes) - membership.permission_codes()
    if missing:
        raise ServiceError("cannot_grant", f"You cannot grant permissions you do not hold: {sorted(missing)}", 403)


class RoleSerializer(serializers.ModelSerializer):
    permissions = serializers.SlugRelatedField(many=True, slug_field="code", queryset=Permission.objects.all())

    class Meta:
        model = Role
        fields = ["id", "key", "name", "is_system", "permissions"]
        read_only_fields = ["id", "is_system"]


class RoleViewSet(OrgScopedMixin, mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin,
                  mixins.DestroyModelMixin, viewsets.GenericViewSet):
    serializer_class = RoleSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    required_permissions = {k: Perm.ROLE_MANAGE for k in ("list", "create", "partial_update", "destroy")}

    def get_queryset(self):  # system roles (org NULL) + this org's custom roles
        if getattr(self, "swagger_fake_view", False):
            return Role.objects.none()
        return (Role.objects.filter(Q(org__isnull=True) | Q(org=self.request.org))
                .prefetch_related("permissions").order_by("-is_system", "key"))

    def _guard_mutable(self, role):
        if role.is_system or role.org_id != self.request.org.id:
            raise ServiceError("system_role_immutable", "System roles cannot be modified.", 403)

    def perform_create(self, serializer):
        _assert_can_grant(self.request.membership, [p.code for p in serializer.validated_data["permissions"]])
        if Role.objects.filter(Q(org__isnull=True) | Q(org=self.request.org), key=serializer.validated_data["key"]).exists():
            raise ServiceError("role_key_exists", "A role with this key already exists.", 409)
        perms = serializer.validated_data.pop("permissions")
        with transaction.atomic():
            role = serializer.save(org=self.request.org, is_system=False)
            RolePermission.objects.bulk_create([RolePermission(role=role, permission=p) for p in perms])
        record(org=self.request.org, actor=self.request.user, action="role.created", entity=role,
               metadata={"role": role.key, "name": role.name, "permissions": len(perms)}, request=self.request)

    def perform_update(self, serializer):
        self._guard_mutable(serializer.instance)
        perms = serializer.validated_data.pop("permissions", None)
        with transaction.atomic():
            role = serializer.save()
            if perms is not None:
                _assert_can_grant(self.request.membership, [p.code for p in perms])
                RolePermission.objects.filter(role=role).delete()
                RolePermission.objects.bulk_create([RolePermission(role=role, permission=p) for p in perms])
        record(org=self.request.org, actor=self.request.user, action="role.updated", entity=role,
               metadata={"role": role.key, "name": role.name, "permissions": None if perms is None else len(perms)},
               request=self.request)

    def perform_destroy(self, instance):
        self._guard_mutable(instance)
        if instance.memberships.exists():
            raise ServiceError("role_in_use", "Role is assigned to members.", 409)
        record(org=self.request.org, actor=self.request.user, action="role.deleted", entity=instance,
               metadata={"role": instance.key, "name": instance.name}, request=self.request)
        instance.delete()


class MemberSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)
    email = serializers.EmailField(source="user.email")
    full_name = serializers.CharField(source="user.full_name", required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, required=False)
    role = serializers.SlugRelatedField(slug_field="key", queryset=Role.objects.all())
    department = serializers.SlugRelatedField(slug_field="key", queryset=Department.objects.all(),
                                              required=False, allow_null=True)

    class Meta:
        model = Membership
        fields = ["id", "email", "full_name", "password", "role", "department", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and hasattr(request, "org"):  # restrict choices to this org
            self.fields["role"].queryset = Role.objects.filter(Q(org__isnull=True) | Q(org=request.org))
            self.fields["department"].queryset = Department.objects.for_org(request.org)


class MemberViewSet(OrgScopedMixin, mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin,
                    mixins.DestroyModelMixin, viewsets.GenericViewSet):
    model = Membership
    serializer_class = MemberSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    required_permissions = {k: Perm.MEMBER_MANAGE for k in ("list", "create", "partial_update", "destroy")}

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Membership.objects.none()
        return Membership.objects.filter(org=self.request.org).select_related("user", "role", "department")

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        role = data["role"]
        _assert_can_grant(request.membership, role.permissions.values_list("code", flat=True))
        email = data["user"]["email"].lower()
        with transaction.atomic():
            user = User.objects.filter(email=email).first()
            if user is None:
                password = data.get("password")
                if not password:
                    raise ServiceError("password_required", "A password is required for a new user.", 422)
                try:
                    # an unsaved User lets the similarity validator compare the password with the email and name
                    validate_password(password, user=User(email=email, full_name=data["user"].get("full_name", "")))
                except DjangoValidationError as exc:  # weak/common/short password -> a clear 400, not a 500
                    raise serializers.ValidationError({"password": list(exc.messages)})
                user = User.objects.create_user(email, password, full_name=data["user"].get("full_name", ""))
            try:
                membership = Membership.objects.create(
                    user=user, org=request.org, role=role, department=data.get("department"))
            except IntegrityError:
                raise ServiceError("already_member", "This user is already a member of the organisation.", 409)
        record(org=request.org, actor=request.user, action="member.added", entity=membership,
               metadata={"member": user.email, "role": role.key}, request=request)
        return Response(self.get_serializer(membership).data, status=201)

    def perform_update(self, serializer):
        instance = serializer.instance
        role = serializer.validated_data.get("role")
        if role is not None:
            _assert_can_grant(self.request.membership, role.permissions.values_list("code", flat=True))
        if instance.user_id == self.request.user.id and (
            serializer.validated_data.get("is_active") is False or (role and role.id != instance.role_id)
        ):
            raise ServiceError("self_change_forbidden", "You cannot deactivate or change your own role.", 409)
        user_data = serializer.validated_data.pop("user", {})
        serializer.validated_data.pop("password", None)  # passwords are set on creation only
        serializer.save()
        if "full_name" in user_data:
            instance.user.full_name = user_data["full_name"]
            instance.user.save(update_fields=["full_name"])
        record(org=self.request.org, actor=self.request.user, action="member.updated", entity=instance,
               metadata={"member": instance.user.email, "role": instance.role.key, "is_active": instance.is_active},
               request=self.request)

    def perform_destroy(self, instance):  # soft delete: deactivate the membership
        if instance.user_id == self.request.user.id:
            raise ServiceError("self_change_forbidden", "You cannot deactivate yourself.", 409)
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        record(org=self.request.org, actor=self.request.user, action="member.deactivated", entity=instance,
               metadata={"member": instance.user.email, "role": instance.role.key}, request=self.request)
