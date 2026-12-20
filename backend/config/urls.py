from django.contrib import admin
from django.urls import include, path
from incidents.views import DashboardView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/users/", include("accounts.user_urls")),
    path("api/incidents/", include("incidents.urls")),
    path("api/dashboard/", DashboardView.as_view(), name="dashboard"),
    path("api/", include("health.urls")),
]
