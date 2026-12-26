from datetime import date, timedelta
from decimal import Decimal
import os
import shutil

from django.conf import settings
from django.core.management.base import BaseCommand

from accounts.models import Utilisateur
from contact.models import ContactMessage
from reservations.models import Reservation
from vehicules.models import Favorite, Review, Voiture


class Command(BaseCommand):
    help = "Charge un jeu de données de démonstration riche et idempotent pour CarRent."

    def _ensure_media_demo_images(self):
        static_dir = os.path.join(settings.BASE_DIR, 'static', 'images', 'voitures')
        media_dir = os.path.join(settings.MEDIA_ROOT, 'voitures')
        os.makedirs(media_dir, exist_ok=True)
        if os.path.isdir(static_dir):
            for fname in os.listdir(static_dir):
                src = os.path.join(static_dir, fname)
                dst = os.path.join(media_dir, fname)
                if os.path.isfile(src) and not os.path.exists(dst):
                    shutil.copy2(src, dst)

    def handle(self, *args, **options):
        self._ensure_media_demo_images()

        admin, created_admin = Utilisateur.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@carrent.ma',
                'first_name': 'Admin',
                'last_name': 'CarRent',
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
                'ville': 'Casablanca',
                'telephone': '+212 5 22 123 456',
                'permis_valide': True,
            },
        )
        if created_admin:
            admin.set_password('Admin1234!')
            admin.save()

        client, created_client = Utilisateur.objects.get_or_create(
            username='client',
            defaults={
                'email': 'client@carrent.ma',
                'first_name': 'Youssef',
                'last_name': 'Bennani',
                'is_staff': False,
                'is_superuser': False,
                'is_active': True,
                'ville': 'Casablanca',
                'adresse': "24 Boulevard d'Anfa",
                'code_postal': '20000',
                'telephone': '+212 6 12 34 56 78',
                'numero_permis': 'MA-2026-8841',
                'date_validite_permis': date.today() + timedelta(days=900),
                'permis_valide': True,
            },
        )
        if created_client:
            client.set_password('Client1234!')
            client.save()

        client2, created_client2 = Utilisateur.objects.get_or_create(
            username='sara_driver',
            defaults={
                'email': 'sara@carrent.ma',
                'first_name': 'Sara',
                'last_name': 'Alami',
                'is_staff': False,
                'is_superuser': False,
                'is_active': True,
                'ville': 'Rabat',
                'adresse': '15 Avenue Mohammed V',
                'code_postal': '10000',
                'telephone': '+212 6 55 44 33 22',
                'numero_permis': 'MA-2025-3310',
                'date_validite_permis': date.today() + timedelta(days=650),
                'permis_valide': False,
            },
        )
        if created_client2:
            client2.set_password('Client1234!')
            client2.save()

        sample_cars = [
            {
                'marque': 'Hyundai',
                'nom': 'i30 N Line',
                'prix_par_jour': Decimal('420.00'),
                'image': 'voitures/I30.webp',
                'categorie': 'citadine',
                'carburant': 'Essence',
                'transmission': 'Automatique',
                'nb_places': 5,
                'nb_portes': 5,
                'annee': 2024,
                'description': 'Compacte dynamique et économique, idéale pour la ville et les trajets autoroutiers.',
                'equipements': 'GPS, Climatisation automatique, Apple CarPlay, Caméra de recul, Régulateur de vitesse',
                'disponible': True,
                'statut_vehicule': 'disponible',
                'est_promo': True,
                'reduction_promo': 15,
            },
            {
                'marque': 'BMW',
                'nom': 'Série 3 320d',
                'prix_par_jour': Decimal('780.00'),
                'image': '',
                'categorie': 'sedan',
                'carburant': 'Diesel',
                'transmission': 'Automatique',
                'nb_places': 5,
                'nb_portes': 4,
                'annee': 2025,
                'description': 'Berline premium offrant un excellent confort de conduite pour vos déplacements professionnels.',
                'equipements': 'Boîte automatique, Sièges cuir, GPS Pro, Radar de stationnement, Bluetooth',
                'disponible': True,
                'statut_vehicule': 'disponible',
                'est_promo': False,
                'reduction_promo': 0,
            },
            {
                'marque': 'Tesla',
                'nom': 'Model Y',
                'prix_par_jour': Decimal('890.00'),
                'image': '',
                'categorie': 'suv',
                'carburant': 'Électrique',
                'transmission': 'Automatique',
                'nb_places': 5,
                'nb_portes': 5,
                'annee': 2025,
                'description': 'SUV 100 % électrique silencieux et spacieux avec grande autonomie et aides à la conduite.',
                'equipements': 'Autopilot, Toit panoramique, Écran tactile 15", Recharge rapide, Caméras 360°',
                'disponible': True,
                'statut_vehicule': 'disponible',
                'est_promo': True,
                'reduction_promo': 10,
            },
            {
                'marque': 'Audi',
                'nom': 'RS5 Sportback',
                'prix_par_jour': Decimal('1450.00'),
                'image': 'voitures/b6ac26e6ddbcf4adc924c95083089f45.jpg',
                'categorie': 'sport',
                'carburant': 'Essence',
                'transmission': 'Automatique',
                'nb_places': 4,
                'nb_portes': 5,
                'annee': 2024,
                'description': 'Coupé sportif haut de gamme alliant performances, transmission Quattro et finitions raffinées.',
                'equipements': 'Transmission Quattro, Virtual Cockpit, Sono Bang & Olufsen, Sièges sport',
                'disponible': True,
                'statut_vehicule': 'disponible',
                'est_promo': False,
                'reduction_promo': 0,
            },
            {
                'marque': 'Mercedes-Benz',
                'nom': 'GLC 220d AMG',
                'prix_par_jour': Decimal('1120.00'),
                'image': '',
                'categorie': 'suv',
                'carburant': 'Diesel',
                'transmission': 'Automatique',
                'nb_places': 5,
                'nb_portes': 5,
                'annee': 2025,
                'description': 'SUV luxueux au confort royal, idéal pour les longs voyages en famille ou affaires.',
                'equipements': 'Pack AMG, Toit ouvrant, MBUX, Sièges chauffants, Affichage tête haute',
                'disponible': True,
                'statut_vehicule': 'disponible',
                'est_promo': True,
                'reduction_promo': 12,
            },
            {
                'marque': 'Dacia',
                'nom': 'Duster Prestige',
                'prix_par_jour': Decimal('360.00'),
                'image': '',
                'categorie': 'suv',
                'carburant': 'Diesel',
                'transmission': 'Manuelle',
                'nb_places': 5,
                'nb_portes': 5,
                'annee': 2024,
                'description': 'SUV robuste et économique, parfait pour explorer les routes de l’Atlas et de la côte.',
                'equipements': 'Climatisation, Caméra multivues, Régulateur, Barres de toit, Android Auto',
                'disponible': True,
                'statut_vehicule': 'disponible',
                'est_promo': False,
                'reduction_promo': 0,
            },
            {
                'marque': 'Renault',
                'nom': 'Clio 5 Techno',
                'prix_par_jour': Decimal('290.00'),
                'image': '',
                'categorie': 'citadine',
                'carburant': 'Hybride',
                'transmission': 'Automatique',
                'nb_places': 5,
                'nb_portes': 5,
                'annee': 2024,
                'description': 'Citadine hybride agile et ultra-sobre pour circuler sereinement en centre-ville.',
                'equipements': 'Écran 9.3", Radar avant/arrière, Aide au maintien de voie, Carte mains-libres',
                'disponible': True,
                'statut_vehicule': 'disponible',
                'est_promo': True,
                'reduction_promo': 8,
            },
            {
                'marque': 'Porsche',
                'nom': 'Macan S',
                'prix_par_jour': Decimal('1690.00'),
                'image': '',
                'categorie': 'sport',
                'carburant': 'Essence',
                'transmission': 'Automatique',
                'nb_places': 5,
                'nb_portes': 5,
                'annee': 2024,
                'description': 'SUV sportif d’exception — actuellement en révision programmée à notre atelier.',
                'equipements': 'Pack Sport Chrono, Suspension PASM, Cuir étendu, Sono Bose',
                'disponible': False,
                'statut_vehicule': 'maintenance',
                'est_promo': False,
                'reduction_promo': 0,
            },
        ]

        cars = []
        for car_data in sample_cars:
            car, created = Voiture.objects.get_or_create(
                marque=car_data['marque'],
                nom=car_data['nom'],
                defaults=car_data,
            )
            # Upgrade legacy bare image names (e.g. 'I30.webp') to 'voitures/I30.webp'
            if not created and car_data['image'] and car.image and not str(car.image).startswith('voitures/'):
                car.image = car_data['image']
                car.save(update_fields=['image'])
            cars.append(car)

        # Reservations across all statuses (terminee, confirmee, en_attente, refusee, annulee)
        res_specs = [
            (client, cars[0], date.today() - timedelta(days=12), date.today() - timedelta(days=8), 'terminee', 'paye', ['gps']),
            (client, cars[3], date.today() - timedelta(days=25), date.today() - timedelta(days=22), 'terminee', 'paye', ['assurance_complete']),
            (client, cars[0], date.today() + timedelta(days=4), date.today() + timedelta(days=7), 'confirmee', 'acompte', ['gps', 'siege_bebe']),
            (client, cars[2], date.today() + timedelta(days=10), date.today() + timedelta(days=13), 'en_attente', 'non_paye', ['assurance_complete']),
            (client2, cars[4], date.today() + timedelta(days=6), date.today() + timedelta(days=9), 'en_attente', 'non_paye', ['conducteur_supp']),
            (client2, cars[1], date.today() + timedelta(days=15), date.today() + timedelta(days=17), 'refusee', 'non_paye', []),
            (client, cars[6], date.today() + timedelta(days=20), date.today() + timedelta(days=22), 'annulee', 'non_paye', []),
        ]

        created_res = []
        for user_obj, car_obj, d1, d2, st, pay, opts in res_specs:
            existing = Reservation.objects.filter(
                utilisateur=user_obj, voiture=car_obj, date_debut=d1, date_fin=d2
            ).first()
            if not existing:
                existing = Reservation(
                    utilisateur=user_obj,
                    voiture=car_obj,
                    date_debut=d1,
                    date_fin=d2,
                    statut=st,
                    statut_paiement=pay,
                    options_choisies=opts,
                    motif_refus="Permis de conduire non encore vérifié." if st == 'refusee' else None,
                )
                existing.montant_total = existing.calculer_montant()
                existing.save()
            created_res.append(existing)

        # Verified customer reviews tied to completed reservations
        if not Review.objects.filter(reservation=created_res[0]).exists():
            Review.objects.create(
                voiture=cars[0],
                utilisateur=client,
                reservation=created_res[0],
                note=5,
                commentaire="Voiture impeccable, propre et très agréable sur autoroute. Prise en main rapide !",
            )
        if not Review.objects.filter(reservation=created_res[1]).exists():
            Review.objects.create(
                voiture=cars[3],
                utilisateur=client,
                reservation=created_res[1],
                note=5,
                commentaire="Expérience exceptionnelle au volant de la RS5. Service CarRent très professionnel.",
            )

        Favorite.objects.get_or_create(utilisateur=client, voiture=cars[2])
        Favorite.objects.get_or_create(utilisateur=client, voiture=cars[3])

        ContactMessage.objects.get_or_create(
            email='visiteur@example.com',
            sujet='Location longue durée entreprise',
            defaults={
                'nom': 'Salma El Idrissi',
                'message': 'Bonjour, proposez-vous des tarifs préférentiels pour une location mensuelle à Casablanca ?',
                'status': 'non_lu',
            },
        )

        self.stdout.write(self.style.SUCCESS(
            "Données de démonstration CarRent PRO chargées (8 véhicules, avis, favoris, réservations multi-statuts)."
        ))
