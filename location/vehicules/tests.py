from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Utilisateur
from reservations.models import Reservation
from .models import Favorite, Review, Voiture


def _make_test_image(name='test_car.png', size=(120, 80), color=(37, 99, 235)):
    buf = BytesIO()
    img = Image.new('RGB', size, color=color)
    img.save(buf, format='PNG')
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type='image/png')


class VoitureModelAndViewsTest(TestCase):
    def setUp(self):
        self.staff_user = Utilisateur.objects.create_user(
            username='staff_veh',
            email='staff_veh@example.com',
            password='StrongPassword123!',
            is_staff=True,
        )
        self.client_user = Utilisateur.objects.create_user(
            username='client_veh',
            email='client_veh@example.com',
            password='StrongPassword123!',
        )
        self.car_promo = Voiture.objects.create(
            marque='BMW',
            nom='Serie 3',
            prix_par_jour=Decimal('500.00'),
            categorie='sedan',
            carburant='Électrique',
            nb_places=5,
            annee=2024,
            equipements='GPS, Climatisation, Caméra de recul',
            disponible=True,
            est_promo=True,
            reduction_promo=20,
        )
        self.car_standard = Voiture.objects.create(
            marque='Dacia',
            nom='Duster',
            prix_par_jour=Decimal('300.00'),
            categorie='suv',
            carburant='Diesel',
            nb_places=5,
            annee=2023,
            disponible=True,
        )

    def test_prix_final_returns_exact_decimal(self):
        self.assertEqual(self.car_promo.prix_final, Decimal('400.00'))
        self.assertIsInstance(self.car_promo.prix_final, Decimal)
        self.assertEqual(self.car_standard.prix_final, Decimal('300.00'))

    def test_equipements_list_splits_by_comma(self):
        self.assertEqual(
            self.car_promo.equipements_list,
            ['GPS', 'Climatisation', 'Caméra de recul'],
        )

    def test_voiture_list_filters_electrique_and_ignores_bad_params(self):
        response = self.client.get(
            reverse('voiture_list'),
            {'carburant': 'electrique', 'prix_min': 'not-a-number', 'places': 'abc'},
        )
        self.assertEqual(response.status_code, 200)
        voitures = list(response.context['voitures'])
        self.assertEqual(voitures, [self.car_promo])

    def test_voiture_list_excludes_cars_booked_for_requested_dates(self):
        start = date.today() + timedelta(days=5)
        end = date.today() + timedelta(days=8)
        Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_promo,
            date_debut=start,
            date_fin=end,
            statut='confirmee',
        )
        response = self.client.get(
            reverse('voiture_list'),
            {'date_debut': start.isoformat(), 'date_fin': end.isoformat()},
        )
        self.assertEqual(response.status_code, 200)
        voitures = list(response.context['voitures'])
        self.assertNotIn(self.car_promo, voitures)
        self.assertIn(self.car_standard, voitures)

    def test_admin_vehicle_add_validates_price_and_discount(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(
            reverse('admin_vehicle_add'),
            {
                'marque': 'Audi',
                'nom': 'Q5',
                'prix_par_jour': '-50',
                'reduction_promo': '150',
                'disponible': 'on',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Voiture.objects.filter(marque='Audi', nom='Q5').exists())

    def test_booked_dates_json_api_returns_active_ranges(self):
        d1 = date.today() + timedelta(days=3)
        d2 = date.today() + timedelta(days=6)
        Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_promo,
            date_debut=d1,
            date_fin=d2,
            statut='confirmee',
        )
        # Cancelled booking must NOT block calendar
        Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_promo,
            date_debut=date.today() + timedelta(days=10),
            date_fin=date.today() + timedelta(days=12),
            statut='annulee',
        )
        resp = self.client.get(reverse('vehicle_booked_dates_api', args=[self.car_promo.id]))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['available'])
        self.assertEqual(len(data['booked_ranges']), 1)
        self.assertEqual(data['booked_ranges'][0]['from'], d1.isoformat())
        self.assertEqual(data['booked_ranges'][0]['to'], d2.isoformat())

    def test_maintenance_vehicle_excluded_from_catalog(self):
        maint = Voiture.objects.create(
            marque='Porsche',
            nom='Cayenne',
            prix_par_jour=Decimal('1500.00'),
            disponible=True,
            statut_vehicule='maintenance',
        )
        self.assertFalse(maint.disponible)
        self.assertFalse(maint.est_reservable)
        resp = self.client.get(reverse('voiture_list'))
        self.assertNotIn(maint, list(resp.context['voitures']))

    def test_admin_vehicle_add_with_pillow_image_upload(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                self.client.force_login(self.staff_user)
                resp = self.client.post(
                    reverse('admin_vehicle_add'),
                    {
                        'marque': 'Mercedes',
                        'nom': 'Classe A',
                        'prix_par_jour': '620.00',
                        'categorie': 'sedan',
                        'carburant': 'Essence',
                        'transmission': 'Automatique',
                        'statut_vehicule': 'disponible',
                        'disponible': 'on',
                        'image': _make_test_image(),
                    },
                )
                self.assertRedirects(resp, reverse('admin_vehicles_list'))
                car = Voiture.objects.get(marque='Mercedes', nom='Classe A')
                self.assertTrue(bool(car.image.name))
                self.assertTrue(car.image.name.startswith('voitures/'))

    def test_admin_vehicle_rejects_corrupt_image_file(self):
        self.client.force_login(self.staff_user)
        bad_file = SimpleUploadedFile('fake.jpg', b'not-a-real-image', content_type='image/jpeg')
        resp = self.client.post(
            reverse('admin_vehicle_add'),
            {
                'marque': 'Fake',
                'nom': 'Car',
                'prix_par_jour': '300.00',
                'transmission': 'Automatique',
                'statut_vehicule': 'disponible',
                'disponible': 'on',
                'image': bad_file,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Voiture.objects.filter(marque='Fake').exists())

    def test_verified_review_allowed_only_once_for_completed_renter(self):
        other_user = Utilisateur.objects.create_user(
            username='outsider_rev',
            email='out@example.com',
            password='StrongPassword123!',
        )
        # Non-renter cannot submit a review
        self.client.force_login(other_user)
        self.client.post(
            reverse('submit_review', args=[self.car_promo.id]),
            {'note': 5, 'commentaire': 'Superbe voiture !'},
        )
        self.assertEqual(Review.objects.count(), 0)

        # Completed renter CAN submit exactly one review
        res = Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_promo,
            date_debut=date.today() - timedelta(days=5),
            date_fin=date.today() - timedelta(days=2),
            statut='terminee',
        )
        self.client.force_login(self.client_user)
        self.client.post(
            reverse('submit_review', args=[self.car_promo.id]),
            {'note': 4, 'commentaire': 'Très confortable et économique.'},
        )
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(self.car_promo.average_rating, 4.0)
        self.assertEqual(Review.objects.first().reservation, res)

        # Duplicate review on same completed reservation is blocked
        self.client.post(
            reverse('submit_review', args=[self.car_promo.id]),
            {'note': 5, 'commentaire': 'Deuxième avis interdit.'},
        )
        self.assertEqual(Review.objects.count(), 1)

    def test_wishlist_favorite_toggle_ajax_and_page(self):
        self.client.force_login(self.client_user)
        url = reverse('toggle_favorite', args=[self.car_promo.id])
        r1 = self.client.post(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(r1.status_code, 200)
        self.assertTrue(r1.json()['favorited'])
        self.assertTrue(Favorite.objects.filter(utilisateur=self.client_user, voiture=self.car_promo).exists())

        fav_page = self.client.get(reverse('favorites_list'))
        self.assertEqual(fav_page.status_code, 200)
        self.assertContains(fav_page, 'Serie 3')

        r2 = self.client.post(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertFalse(r2.json()['favorited'])

    def test_vehicle_comparison_page(self):
        resp = self.client.get(
            reverse('compare_vehicles'),
            {'ids': f'{self.car_promo.id},{self.car_standard.id}'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context['cars']), 2)
        self.assertContains(resp, 'Serie 3')
        self.assertContains(resp, 'Duster')
