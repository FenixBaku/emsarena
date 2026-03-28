"""Admin registration for shared organization reference models."""

from django.contrib import admin

from ..models import Country, Institution
from .base import SuperadminBypassAdminMixin


@admin.register(Country)
class CountryAdmin(SuperadminBypassAdminMixin, admin.ModelAdmin):
    list_display = ["code", "name", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["code", "name"]


@admin.register(Institution)
class InstitutionAdmin(SuperadminBypassAdminMixin, admin.ModelAdmin):
    list_display = ["name", "institution_type", "country", "code", "is_active"]
    list_filter = ["institution_type", "country", "is_active"]
    search_fields = ["name", "code", "country__name", "country__code"]
