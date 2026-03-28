"""
Membership-domain models for tenant user access.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import pgettext, pgettext_lazy

from core.models import ActiveManager, TimeStampedModel, UUIDModel


class Membership(UUIDModel, TimeStampedModel):
    """
    Represents a user's membership in an organization with a specific role.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    role = models.ForeignKey("organizations.Role", on_delete=models.CASCADE, related_name="memberships")
    scope_unit = models.ForeignKey(
        "organizations.OrgUnit",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    title = models.CharField(max_length=100, blank=True)
    employee_id = models.CharField(max_length=50, blank=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_memberships",
    )
    is_primary = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    objects = models.Manager()
    active = ActiveManager()

    class Meta:
        ordering = ["-is_primary", "role__level"]
        unique_together = [["user", "organization", "role", "scope_unit"]]
        verbose_name = pgettext_lazy("organizations.model.membership.meta", "singular")
        verbose_name_plural = pgettext_lazy("organizations.model.membership.meta", "plural")
        indexes = [
            models.Index(fields=["user", "organization"]),
            models.Index(fields=["organization", "role"]),
            models.Index(fields=["user", "is_primary"]),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.role.display_name} @ {self.organization.name}"

    def save(self, *args, **kwargs):
        # Ensure only one primary membership per user per organization
        if self.is_primary:
            Membership.objects.filter(user=self.user, organization=self.organization, is_primary=True).exclude(
                pk=self.pk
            ).update(is_primary=False)
        super().save(*args, **kwargs)

    def clean(self):
        """Validate scope_unit belongs to the same organization."""
        from django.core.exceptions import ValidationError

        if self.scope_unit and self.scope_unit.organization != self.organization:
            raise ValidationError(pgettext("organizations.model.membership.error", "scope_unit_must_match_org"))

    def can_manage(self, target_membership):
        """Check if this membership can manage another membership."""
        if not self.is_active:
            return False

        # Must be in same organization
        if self.organization != target_membership.organization:
            return False

        # Must have higher level
        if self.role.level <= target_membership.role.level:
            return False

        return True
