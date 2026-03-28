"""Custom Django admin site definition."""

from django.contrib import admin

from .otp import AdminOTPSiteMixin


class EMSArenaAdminSite(AdminOTPSiteMixin, admin.AdminSite):
    """Custom Django AdminSite with enforced OTP verification for admin users."""

    site_header = "EMS Arena Administration"
    site_title = "EMS Arena Admin"
    index_title = "Platform administration"
