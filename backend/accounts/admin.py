from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class OpsDeskUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("OpsDesk role", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("OpsDesk role", {"fields": ("role",)}),
    )
    list_display = (*UserAdmin.list_display, "role")
    list_filter = (*UserAdmin.list_filter, "role")
