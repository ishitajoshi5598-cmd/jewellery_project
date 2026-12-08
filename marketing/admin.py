from django.contrib import admin

from .models import SocialPost


@admin.register(SocialPost)
class SocialPostAdmin(admin.ModelAdmin):
    list_display = ('product_name', 'platform', 'scheduled_time', 'published')
    list_filter = ('platform', 'published')
    search_fields = ('product_name', 'caption')
