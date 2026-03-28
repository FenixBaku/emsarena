"""
Course topic forms.
"""

from django import forms
from django.utils.translation import pgettext_lazy

from ..models.material import CourseTopic


class CourseTopicForm(forms.ModelForm):
    """
    Mövzu əlavə etmə forması.

    Nə edər:
    - Müəllim mövzu adı, sıra, açıqlaması daxil edir
    - Order otomatik hesablanır (sonuncu mövzu + 1)

    Misal:
    - Course: Python 101
    - Topic 1: Həftə 1: Giriş (order=1)
    - Topic 2: Həftə 2: Dəyişkənlər (order=2)
    """

    class Meta:
        model = CourseTopic
        fields = ["title", "description"]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": pgettext_lazy("courses.form.topic.placeholder", "title"),
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": pgettext_lazy("courses.form.topic.placeholder", "description"),
                }
            ),
        }

    def clean_title(self):
        """Title validasiyası."""
        title = self.cleaned_data.get("title", "").strip()

        if not title:
            raise forms.ValidationError(pgettext_lazy("courses.form.topic.error", "title_required"))

        return title
