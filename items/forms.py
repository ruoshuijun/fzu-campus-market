from django import forms

from core.models import Listing


class ListingForm(forms.ModelForm):
    class Meta:
        model = Listing
        fields = ("title", "description", "price", "category", "campus", "meeting_place")
        labels = {
            "title": "物品名称",
            "description": "物品描述",
            "price": "价格（元）",
            "category": "分类",
            "campus": "校区",
            "meeting_place": "公开交接地点",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "price": forms.NumberInput(attrs={"min": "0", "max": "99999.99", "step": "0.01"}),
        }
