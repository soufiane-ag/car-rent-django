# Migration ajoutée pour autoriser le statut "refusee".

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('reservations', '0002_reservation_motif_refus'),
    ]

    operations = [
        migrations.AlterField(
            model_name='reservation',
            name='statut',
            field=models.CharField(
                choices=[
                    ('en_attente', 'En attente'),
                    ('confirmee', 'Confirmée'),
                    ('annulee', 'Annulée'),
                    ('refusee', 'Refusée'),
                    ('terminee', 'Terminée'),
                ],
                default='en_attente',
                max_length=20,
            ),
        ),
    ]