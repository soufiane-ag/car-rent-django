from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'is_active', 'permis_valide')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'permis_valide')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'telephone', 'numero_permis')
    fieldsets = UserAdmin.fieldsets + (
        ('Coordonnées & Permis', {
            'fields': (
                'telephone', 'adresse', 'ville', 'code_postal', 'pays',
                'date_naissance', 'permis_valide', 'numero_permis', 'date_validite_permis',
            )
        }),
    )
