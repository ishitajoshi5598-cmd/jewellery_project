from django import forms
from .models import SocialPost


class SocialPostForm(forms.ModelForm):

    class Meta:
        model = SocialPost

        fields = [
            'product_name',
            'image',
            'caption',
            'platform',
            'scheduled_time',
        ]

        widgets = {
            'scheduled_time': forms.DateTimeInput(
                attrs={'type': 'datetime-local'}
            ),
        }