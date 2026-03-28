"""Enrollment-related course models."""

from django.conf import settings
from django.db import models


class CourseMembership(models.Model):
    """
    Kurs üzvlüyü (kim bu kursda var?).

    Nə üçün:
    - Müəllim kurs yaradır (owner)
    - Tələbələr kursa qeydiyyatdan keçirlər (student)
    - Asistanlar kurs dəstəyi verir (assistant)
    - Qruplar tələbələri təşkil edir (group_name)

    Atributlar:
    - course: Hansı kurs
    - user: Hansı istifadəçi
    - role: müəllim / asistant / tələbə
    - group_name: Qrup adı (məs: "875i", "842A1")
    - joined_at: Qoşulma tarixi

    Misal:
    - CourseMembership(course=Python101, user=elvin, role='teacher')
    - CourseMembership(course=Python101, user=ayse, role='student', group_name='875i')
    - CourseMembership(course=Python101, user=ali, role='student', group_name='875i')
    """

    ROLE_CHOICES = (
        ("teacher", "Müəllim"),
        ("assistant", "Asistant"),
        ("student", "Tələbə"),
    )

    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="Kurs",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="course_memberships",
        verbose_name="İstifadəçi",
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="student", verbose_name="Rol")

    group_name = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Qrup Adı (isteğe bağlı)",
        help_text='Məs: "875i", "842A1". Tələbəyə aid qrup.',
    )

    joined_at = models.DateTimeField(auto_now_add=True, verbose_name="Qoşulma Tarixi")

    class Meta:
        verbose_name = "Kurs Üzvü"
        verbose_name_plural = "Kurs Üzvləri"
        unique_together = ("course", "user")
        indexes = [
            models.Index(fields=["course", "role"]),
            models.Index(fields=["course", "group_name"]),
        ]

    def __str__(self):
        return f"{self.user.username} → {self.course.title} ({self.get_role_display()})"
