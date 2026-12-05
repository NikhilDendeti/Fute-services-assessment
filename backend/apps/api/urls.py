from django.conf import settings
from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny
from rest_framework.routers import SimpleRouter

from apps.accounts.views import (CsrfView, DemoAccountsView, DemoLoginView, LoginView, LogoutView, MeView,
                                 SessionView)
from apps.alerts.views import AlertViewSet
from apps.api.views import HealthView, ReadyView
from apps.audit.views import AuditLogListView
from apps.changes.views import (ChangeViewSet, ComparisonDetailView, ComparisonRetryView, ComparisonRunsView,
                                FeedView)
from apps.projects.views import (CurrentStateView, ProjectComparisonsView, ProjectVersionsView, ProjectViewSet,
                                 VersionDetailView)
from apps.rbac.views import MemberViewSet, PermissionListView, RoleViewSet
from apps.tenancy.routing_views import RoutingPreviewView, RoutingRuleViewSet
from apps.tenancy.views import DepartmentViewSet, OrgSettingsView, OrgView

router = SimpleRouter(trailing_slash=False)
router.register("projects", ProjectViewSet, basename="project")
router.register("changes", ChangeViewSet, basename="change")
router.register("alerts", AlertViewSet, basename="alert")
router.register("org/departments", DepartmentViewSet, basename="department")
router.register("org/members", MemberViewSet, basename="member")
router.register("org/roles", RoleViewSet, basename="role")
router.register("org/routing-rules", RoutingRuleViewSet, basename="routing-rule")

public = {"authentication_classes": [], "permission_classes": [AllowAny]}

urlpatterns = [
    # auth
    path("auth/csrf", CsrfView.as_view()),
    path("auth/login", LoginView.as_view()),
    path("auth/logout", LogoutView.as_view()),
    path("auth/demo-accounts", DemoAccountsView.as_view()),
    path("auth/demo-login", DemoLoginView.as_view()),
    path("auth/session", SessionView.as_view()),
    path("me", MeView.as_view()),
    # organisation
    path("org", OrgView.as_view()),
    path("org/settings", OrgSettingsView.as_view()),
    path("org/permissions", PermissionListView.as_view()),
    path("org/routing-preview", RoutingPreviewView.as_view()),
    # projects -> versions / comparisons / state
    path("projects/<uuid:project_id>/versions", ProjectVersionsView.as_view()),
    path("projects/<uuid:project_id>/comparisons", ProjectComparisonsView.as_view()),
    path("projects/<uuid:project_id>/current-state", CurrentStateView.as_view()),
    path("versions/<uuid:version_id>", VersionDetailView.as_view()),
    # comparisons
    path("comparisons/<uuid:comparison_id>", ComparisonDetailView.as_view()),
    path("comparisons/<uuid:comparison_id>/retry", ComparisonRetryView.as_view()),
    path("comparisons/<uuid:comparison_id>/runs", ComparisonRunsView.as_view()),
    # feed + audit
    path("feed", FeedView.as_view()),
    path("audit-logs", AuditLogListView.as_view()),
    # system
    path("health", HealthView.as_view()),
    path("health/ready", ReadyView.as_view()),
] + router.urls

# API schema and Swagger UI describe every endpoint, so they are not public in production
# (ENABLE_API_DOCS=true to expose them, or DEBUG for local development).
if settings.ENABLE_API_DOCS:
    urlpatterns += [
        path("schema", SpectacularAPIView.as_view(**public), name="schema"),
        path("docs", SpectacularSwaggerView.as_view(url_name="schema", **public)),
    ]
