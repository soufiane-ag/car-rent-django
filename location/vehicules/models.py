from decimal import Decimal, ROUND_HALF_UP
import os
import re

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg
from django.templatetags.static import static


class Voiture(models.Model):
    STATUT_CHOICES = [
        ('disponible', 'Disponible'),
        ('louee', 'Louée'),
        ('maintenance', 'En maintenance'),
    ]

    TRANSMISSION_CHOICES = [
        ('Automatique', 'Automatique'),
        ('Manuelle', 'Manuelle'),
    ]

    nom = models.CharField(max_length=100)
    marque = models.CharField(max_length=50)
    prix_par_jour = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='voitures/', blank=True, null=True)

    # Optional specifications
    categorie = models.CharField(max_length=50, blank=True, null=True)
    carburant = models.CharField(max_length=50, blank=True, null=True)
    transmission = models.CharField(
        max_length=20,
        choices=TRANSMISSION_CHOICES,
        default='Automatique',
    )
    nb_places = models.IntegerField(null=True, blank=True)
    nb_portes = models.IntegerField(null=True, blank=True)
    annee = models.IntegerField(null=True, blank=True)

    description = models.TextField(blank=True, null=True)
    equipements = models.TextField(blank=True, null=True, help_text="GPS, Climatisation, etc.")

    disponible = models.BooleanField(default=True)
    statut_vehicule = models.CharField(
        max_length=20,
        choices=STATUT_CHOICES,
        default='disponible',
    )
    est_promo = models.BooleanField(default=False)
    reduction_promo = models.IntegerField(
        null=True,
        blank=True,
        help_text="Pourcentage de réduction (0-100)",
    )

    date_ajout = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.marque} {self.nom}"

    def save(self, *args, **kwargs):
        # Keep boolean `disponible` synchronized with fleet status
        if self.statut_vehicule == 'maintenance':
            self.disponible = False
        elif self.statut_vehicule == 'disponible' and not self.disponible:
            self.statut_vehicule = 'louee'
        super().save(*args, **kwargs)

    @property
    def est_reservable(self):
        return bool(self.disponible and self.statut_vehicule != 'maintenance')

    @property
    def image_url(self):
        """Return safe URL from MEDIA_ROOT with fallback to legacy static/images/voitures."""
        if not self.image:
            return None
        name = str(self.image.name or '').strip()
        if not name:
            return None
        # Check MEDIA_ROOT first
        media_candidate = os.path.join(settings.MEDIA_ROOT, name)
        if os.path.isfile(media_candidate):
            return self.image.url
        # Check MEDIA_ROOT/voitures/<basename>
        basename = os.path.basename(name)
        media_voitures = os.path.join(settings.MEDIA_ROOT, 'voitures', basename)
        if os.path.isfile(media_voitures):
            return f"{settings.MEDIA_URL}voitures/{basename}"
        # Legacy static fallback
        static_candidate = os.path.join(settings.BASE_DIR, 'static', 'images', 'voitures', basename)
        if os.path.isfile(static_candidate):
            return static(f"images/voitures/{basename}")
        return None

    @property
    def prix_final(self):
        """Returns discounted price as an exact Decimal when promo is active."""
        base_price = Decimal(str(self.prix_par_jour or 0))
        if self.est_promo and self.reduction_promo:
            discount = max(0, min(int(self.reduction_promo), 100))
            factor = Decimal('1') - (Decimal(discount) / Decimal('100'))
            return (base_price * factor).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        return base_price.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @property
    def economie_par_jour(self):
        base_price = Decimal(str(self.prix_par_jour or 0))
        diff = base_price - self.prix_final
        return diff if diff > 0 else Decimal('0.00')

    @property
    def equipements_list(self):
        """Returns cleaned equipment items split by comma, semicolon, or newline."""
        if not self.equipements:
            return []
        return [item.strip() for item in re.split(r'[,;\n]+', self.equipements) if item.strip()]

    @property
    def average_rating(self):
        annotated = getattr(self, 'avg_note', None)
        if annotated is not None:
            return round(float(annotated), 1)
        agg = self.reviews.aggregate(avg=Avg('note'))['avg']
        return round(float(agg), 1) if agg is not None else None

    @property
    def reviews_count(self):
        annotated = getattr(self, 'nb_avis', None)
        if annotated is not None:
            return int(annotated)
        return self.reviews.count()

    class Meta:
        ordering = ['-date_ajout']


class Review(models.Model):
    voiture = models.ForeignKey(
        Voiture,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='vehicle_reviews',
    )
    reservation = models.OneToOneField(
        'reservations.Reservation',
        on_delete=models.CASCADE,
        related_name='review',
    )
    note = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    commentaire = models.TextField(max_length=1000)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_creation']

    def __str__(self):
        return f"Avis {self.note}/5 - {self.voiture} par {self.utilisateur}"


class Favorite(models.Model):
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='favorite_vehicles',
    )
    voiture = models.ForeignKey(
        Voiture,
        on_delete=models.CASCADE,
        related_name='favorited_by',
    )
    date_ajout = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('utilisateur', 'voiture')
        ordering = ['-date_ajout']

    def __str__(self):
        return f"{self.utilisateur} ♥ {self.voiture}"
