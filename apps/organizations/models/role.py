"""
Role-domain models for organization RBAC.
"""

from django.db import models
from django.utils.translation import pgettext_lazy

from core.constants import RoleScopeType
from core.models import ActiveManager, TimeStampedModel, UUIDModel

from .permission import build_role_permissions_field


class Role(UUIDModel, TimeStampedModel):
    """
    Represents a role within an organization with associated permissions.
    """

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="roles")
    name = models.CharField(max_length=100)
    display_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    level = models.PositiveIntegerField(default=50, db_index=True)
    scope_type = models.CharField(max_length=50, choices=RoleScopeType.CHOICES)
    permissions = build_role_permissions_field()
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)

    objects = models.Manager()
    active = ActiveManager()

    class Meta:
        ordering = ["-level", "name"]
        unique_together = [["organization", "name"]]
        verbose_name = pgettext_lazy("organizations.model.role.meta", "singular")
        verbose_name_plural = pgettext_lazy("organizations.model.role.meta", "plural")
        indexes = [
            models.Index(fields=["organization", "-level"]),
            models.Index(fields=["organization", "is_active"]),
        ]

    def __str__(self):
        return f"{self.organization.name} - {self.display_name}"
