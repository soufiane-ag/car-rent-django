from django.contrib import admin
from .models import Favorite, Review, Voiture


@admin.register(Voiture)
class VoitureAdmin(admin.ModelAdmin):
    list_display = ('marque', 'nom', 'categorie', 'carburant', 'transmission', 'prix_par_jour', 'statut_vehicule', 'disponible', 'est_promo')
    list_filter = ('categorie', 'carburant', 'transmission', 'statut_vehicule', 'disponible', 'est_promo')
    search_fields = ('marque', 'nom', 'description')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('voiture', 'utilisateur', 'note', 'date_creation')
    list_filter = ('note',)
    search_fields = ('voiture__marque', 'voiture__nom', 'utilisateur__username', 'commentaire')


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('utilisateur', 'voiture', 'date_ajout')
