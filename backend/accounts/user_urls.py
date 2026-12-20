from django.urls import path

from .user_management_views import UserDetailView, UserListCreateView, UserPasswordResetView

urlpatterns = [
    path("", UserListCreateView.as_view(), name="user-list-create"),
    path("<int:pk>/", UserDetailView.as_view(), name="user-detail"),
    path("<int:pk>/password/", UserPasswordResetView.as_view(), name="user-password-reset"),
]
