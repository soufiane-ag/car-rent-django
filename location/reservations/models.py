from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import models

from accounts.models import Utilisateur
from vehicules.models import Voiture


RESERVATION_EXTRAS = {
    'gps': {
        'label': 'GPS Intégré',
        'price_per_day': Decimal('40.00'),
        'icon': 'fa-location-arrow',
    },
    'siege_bebe': {
        'label': 'Siège bébé',
        'price_per_day': Decimal('30.00'),
        'icon': 'fa-baby',
    },
    'conducteur_supp': {
        'label': 'Conducteur supplémentaire',
        'price_per_day': Decimal('50.00'),
        'icon': 'fa-user-plus',
    },
    'assurance_complete': {
        'label': 'Assurance tous risques',
        'price_per_day': Decimal('80.00'),
        'icon': 'fa-shield-halved',
    },
}


class Reservation(models.Model):
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('confirmee', 'Confirmée'),
        ('annulee', 'Annulée'),
        ('refusee', 'Refusée'),
        ('terminee', 'Terminée'),
    ]

    PAIEMENT_CHOICES = [
        ('non_paye', 'Non payé'),
        ('acompte', 'Acompte versé'),
        ('paye', 'Payé'),
    ]

    utilisateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.CASCADE,
        related_name='reservations',
    )
    voiture = models.ForeignKey(
        Voiture,
        on_delete=models.CASCADE,
        related_name='reservations',
    )

    date_debut = models.DateField()
    date_fin = models.DateField()
    statut = models.CharField(
        max_length=20,
        choices=STATUT_CHOICES,
        default='en_attente',
    )
    statut_paiement = models.CharField(
        max_length=20,
        choices=PAIEMENT_CHOICES,
        default='non_paye',
    )
    options_choisies = models.JSONField(default=list, blank=True)
    montant_options = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    montant_total = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
    )
    date_reservation = models.DateTimeField(auto_now_add=True)
    motif_refus = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.utilisateur.username} - {self.voiture}"

    @property
    def nombre_jours(self):
        if self.date_debut and self.date_fin:
            return max(1, (self.date_fin - self.date_debut).days)
        return 0

    @property
    def options_details(self):
        keys = self.options_choisies or []
        details = []
        for key in keys:
            meta = RESERVATION_EXTRAS.get(key)
            if meta:
                details.append({
                    'key': key,
                    'label': meta['label'],
                    'price_per_day': meta['price_per_day'],
                    'icon': meta['icon'],
                })
        return details

    def clean(self):
        super().clean()
        if self.date_debut and self.date_fin and self.date_fin <= self.date_debut:
            raise ValidationError("La date de fin doit être postérieure à la date de début.")

    def calculer_montant_options(self):
        jours = (self.date_fin - self.date_debut).days
        if jours <= 0:
            return Decimal('0.00')
        daily_extras = sum(
            (RESERVATION_EXTRAS[k]['price_per_day'] for k in (self.options_choisies or []) if k in RESERVATION_EXTRAS),
            Decimal('0.00'),
        )
        return (Decimal(jours) * daily_extras).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def calculer_montant(self):
        jours = (self.date_fin - self.date_debut).days
        if jours <= 0:
            raise ValidationError("La durée de location doit être d'au moins 1 jour.")
        base_total = Decimal(jours) * self.voiture.prix_final
        extras_total = self.calculer_montant_options()
        self.montant_options = extras_total
        return (base_total + extras_total).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def save(self, *args, **kwargs):
        if self.options_choisies:
            self.options_choisies = [k for k in self.options_choisies if k in RESERVATION_EXTRAS]
        if self.montant_total is None and self.date_debut and self.date_fin and self.voiture_id:
            self.montant_total = self.calculer_montant()
        super().save(*args, **kwargs)
