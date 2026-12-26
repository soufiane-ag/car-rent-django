from django.contrib import admin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ('id', 'utilisateur', 'voiture', 'date_debut', 'date_fin', 'montant_total', 'statut', 'date_reservation')
    list_filter = ('statut', 'date_debut', 'date_reservation')
    search_fields = ('utilisateur__username', 'utilisateur__email', 'voiture__marque', 'voiture__nom')
    date_hierarchy = 'date_reservation'
