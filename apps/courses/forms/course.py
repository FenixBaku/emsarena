"""
Course-level forms.
"""

from django import forms
from django.apps import apps
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import pgettext_lazy

from core.upload_security import IMAGE_ALLOWED_EXTENSIONS, randomize_uploaded_filename, validate_uploaded_file

from ..models.course import Course


class CourseForm(forms.ModelForm):
    """
    Kurs yaratma/redaksiya forması.

    Nə edər:
    1. Müəllim kurs adı, təsviri, şəkli daxil edir
    2. Form validasiya edir (boşluqları yoxlayır)
    3. Kurs yaradılır/redaktə olunur

    Misal (Template):
    <form method="post">
        {{ form.title }}
        {{ form.description }}
        {{ form.cover_image }}
        <button>Kurs Yarat</button>
    </form>
    """

    organization = forms.ModelChoiceField(
        queryset=apps.get_model("organizations", "Organization").objects.none(),
        required=False,
        label=pgettext_lazy("courses.form.course.label", "organization"),
        empty_label=pgettext_lazy("courses.form.course.placeholder", "select_organization"),
    )

    def __init__(self, *args, **kwargs):
        allow_organization_selection = kwargs.pop("allow_organization_selection", False)
        organization_queryset = kwargs.pop("organization_queryset", None)
        initial_organization = kwargs.pop("initial_organization", None)
        super().__init__(*args, **kwargs)
        self._clear_missing_cover_image = False

        if allow_organization_selection:
            from apps.organizations.models import Organization

            self.fields["organization"].queryset = (
                organization_queryset
                if organization_queryset is not None
                else Organization.objects.filter(is_active=True, status="active").order_by("name")
            )
            self.fields["organization"].required = True
            self.fields["organization"].widget.attrs.update(
                {
                    "class": "form-control",
                }
            )
            if initial_organization is not None:
                self.fields["organization"].initial = initial_organization
        else:
            self.fields.pop("organization", None)

    class Meta:
        model = Course
        fields = ["title", "description", "cover_image", "status"]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": pgettext_lazy("courses.form.course.placeholder", "title"),
                    "required": True,
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "placeholder": pgettext_lazy("courses.form.course.placeholder", "description"),
                    "rows": 4,
                }
            ),
            "cover_image": forms.FileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                }
            ),
            "status": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),
        }

    def clean_title(self):
        """Title validasiyası."""
        title = self.cleaned_data.get("title", "").strip()

        if len(title) < 3:
            raise forms.ValidationError(pgettext_lazy("courses.form.course.error", "title_min_length"))

        if len(title) > 255:
            raise forms.ValidationError(pgettext_lazy("courses.form.course.error", "title_max_length"))

        return title

    def clean_cover_image(self):
        cover_image = self.cleaned_data.get("cover_image")
        if not cover_image:
            return cover_image

        if not isinstance(cover_image, UploadedFile):
            name = getattr(cover_image, "name", "")
            if not name:
                return None
            try:
                if cover_image.storage.exists(name):
                    return cover_image
            except Exception:
                pass
            self._clear_missing_cover_image = True
            return None

        validate_uploaded_file(
            cover_image,
            allowed_extensions=IMAGE_ALLOWED_EXTENSIONS,
            max_size_mb=10,
            allowed_mime_types=set(),
            allowed_mime_prefixes=("image/",),
        )
        randomize_uploaded_filename(cover_image)
        return cover_image

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self._clear_missing_cover_image:
            instance.cover_image = None

        if commit:
            instance.save()
            self.save_m2m()

        return instance
