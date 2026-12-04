from django.conf import settings
from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("apps.api.urls")),
]

# The Django admin is a high-value brute-force target, so it is only mounted when explicitly enabled
# (ENABLE_ADMIN=true, or DEBUG for local development).
if settings.ENABLE_ADMIN:
    from django.contrib import admin

    urlpatterns.append(path("admin/", admin.site.urls))
