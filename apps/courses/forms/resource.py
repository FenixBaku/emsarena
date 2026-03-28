"""
Course resource forms.
"""

from django import forms
from django.utils.translation import pgettext_lazy

from core.upload_security import randomize_uploaded_filename, validate_uploaded_file

from ..models.material import CourseResource


class CourseResourceForm(forms.ModelForm):
    """
    Resurs əlavə etmə forması (PDF, Link, Video, və s.).

    Nə edər:
    - Müəllim resurs adı, tipi, fayl/link daxil edir
    - Validasiya: Fayl varsa URL boş olmalı (və əksinə)

    Misal:
    - Resurs 1: "Python Dokumentasiyası" (URL)
    - Resurs 2: "Giriş Slaydları" (Fayl: PDF)
    """

    class Meta:
        model = CourseResource
        fields = ["title", "description", "resource_type", "file", "url", "topic"]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": pgettext_lazy("courses.form.resource.placeholder", "title"),
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": pgettext_lazy("courses.form.resource.placeholder", "description"),
                }
            ),
            "resource_type": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),
            "file": forms.FileInput(
                attrs={
                    "class": "form-control",
                    "accept": ".pdf,.zip,.jpg,.png,.mp4",
                }
            ),
            "url": forms.URLInput(
                attrs={
                    "class": "form-control",
                    "placeholder": pgettext_lazy("courses.form.resource.placeholder", "url"),
                }
            ),
            "topic": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),
        }

    def clean(self):
        """Fayl YA URL olmalı, ama ikisi bir vaxtda deyil."""
        cleaned_data = super().clean()
        file = cleaned_data.get("file")
        url = cleaned_data.get("url")

        if not file and not url:
            raise forms.ValidationError(pgettext_lazy("courses.form.resource.error", "file_or_url_required"))

        if file and url:
            raise forms.ValidationError(pgettext_lazy("courses.form.resource.error", "file_and_url_mutually_exclusive"))

        return cleaned_data

    def clean_file(self):
        file = self.cleaned_data.get("file")
        if not file:
            return file

        validate_uploaded_file(
            file,
            allowed_extensions={
                ".pdf",
                ".zip",
                ".rar",
                ".7z",
                ".txt",
                ".doc",
                ".docx",
                ".xls",
                ".xlsx",
                ".ppt",
                ".pptx",
                ".jpg",
                ".jpeg",
                ".png",
                ".webp",
                ".mp4",
                ".webm",
                ".mov",
            },
            max_size_mb=50,
        )
        randomize_uploaded_filename(file)
        return file
