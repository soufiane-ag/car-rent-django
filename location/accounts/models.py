from django.db import models
from django.contrib.auth.models import AbstractUser


class Utilisateur(AbstractUser):
    # Contact
    telephone = models.CharField(max_length=20, blank=True, null=True)
    adresse = models.TextField(blank=True, null=True)
    ville = models.CharField(max_length=100, blank=True, null=True)
    code_postal = models.CharField(max_length=10, blank=True, null=True)
    pays = models.CharField(max_length=50, default='Maroc', blank=True, null=True)

    # Informations personnelles
    date_naissance = models.DateField(null=True, blank=True)

    # Permis de conduire
    permis_valide = models.BooleanField(default=False)
    numero_permis = models.CharField(max_length=50, blank=True, null=True)
    date_validite_permis = models.DateField(null=True, blank=True)
    photo_permis = models.ImageField(upload_to='permis/', blank=True, null=True)

    def __str__(self):
        return self.username

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.username
