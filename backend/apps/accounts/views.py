from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import demo, ratelimit
from apps.accounts.models import User
from apps.api.errors import ServiceError
from apps.audit.models import record
from apps.rbac.models import Membership
from apps.rbac.permissions import resolve_membership
from apps.tenancy.services import get_org_settings


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


def me_payload(request):
    user = request.user
    memberships = (
        Membership.objects.select_related("org", "role", "department")
        .filter(user=user, is_active=True, org__is_active=True)
    )
    payload = {
        "user": {"id": str(user.id), "email": user.email, "full_name": user.full_name},
        "memberships": [
            {"org": {"slug": m.org.slug, "name": m.org.name}, "role": {"key": m.role.key, "name": m.role.name},
             "department": m.department.key if m.department else None}
            for m in memberships
        ],
        "current": None,
    }
    try:
        m = resolve_membership(request)
    except Exception:  # no org chosen / not a member: still return identity + memberships
        return payload
    s = get_org_settings(m.org)
    payload["current"] = {
        "org": {"slug": m.org.slug, "name": m.org.name, "display_name": s.display_name or m.org.name,
                "primary_color": s.primary_color, "logo_url": s.logo_url, "timezone": s.timezone},
        "role": {"key": m.role.key, "name": m.role.name},
        "department": m.department.key if m.department else None,
        "permissions": sorted(m.permission_codes()),
        "policy": {"require_review_comment": s.require_review_comment, "required_approvals": s.required_approvals},
    }
    return payload


def audit_auth_event(request, action, *, email, user=None, actor=None):
    """
    Record a sign-in event against every organisation the account belongs to, so each org's admins can see
    sign-ins, failures and lockouts for their own people. Events for emails that match no account are kept with
    no organisation (visible to nobody). This never changes the HTTP response, so it cannot leak which emails exist.
    """
    account = user or User.objects.filter(email=email).first()
    orgs = []
    if account is not None:
        orgs = [m.org for m in Membership.objects.filter(user=account, is_active=True, org__is_active=True)
                .select_related("org")]
    metadata = {"email": email}
    if not orgs:
        record(org=None, actor=actor, action=action, metadata=metadata, request=request)
    for org in orgs:
        record(org=org, actor=actor, action=action, metadata=metadata, request=request)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].lower()
        ratelimit.ensure_allowed(request, email)  # 429 while locked out (checked even for correct passwords)
        user = authenticate(request._request, username=email, password=ser.validated_data["password"])
        if user is None or not user.is_active:
            failures = ratelimit.record_failure(request, email)
            audit_auth_event(request, "auth.login_failed", email=email)
            if failures == settings.LOGIN_MAX_FAILURES_PER_EMAIL:  # the attempt that tripped the lockout
                audit_auth_event(request, "auth.locked_out", email=email)
            raise ServiceError("invalid_credentials", "Invalid email or password.", 401)
        ratelimit.clear(email)
        login(request._request, user)
        request.user = user
        audit_auth_event(request, "auth.login", email=email, user=user, actor=user)
        return Response(me_payload(request))


class DemoAccountsView(APIView):
    """Which demo accounts can be opened with one click. Empty unless demo sign-in is switched on."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"enabled": demo.demo_enabled(), "accounts": demo.demo_accounts()})


class DemoLoginView(APIView):
    """Sign in as a listed demo account using the server-held demo password. 404 when disabled or not listed."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        if not demo.is_demo_account(email):
            raise ServiceError("not_found", "Demo sign-in is not available.", 404)
        user = authenticate(request._request, username=email, password=settings.DEMO_PASSWORD)
        if user is None or not user.is_active:  # the password was changed after seeding: fall back to normal login
            raise ServiceError("demo_unavailable", "Demo sign-in is unavailable. Use your email and password.", 409)
        login(request._request, user)
        request.user = user
        audit_auth_event(request, "auth.demo_login", email=email, user=user, actor=user)
        return Response(me_payload(request))


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request._request)
        return Response(status=204)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"detail": "CSRF cookie set."})


class SessionView(APIView):
    """Is there a signed-in session? Always 200, so anonymous visitors don't trigger 401 errors in the browser."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"authenticated": bool(request.user and request.user.is_authenticated)})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(me_payload(request))
