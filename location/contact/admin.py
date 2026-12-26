from django.contrib import admin

from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'nom', 'email', 'sujet', 'status', 'date_envoi')
    list_filter = ('status', 'date_envoi')
    search_fields = ('nom', 'email', 'sujet', 'message')
    date_hierarchy = 'date_envoi'
