from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import Utilisateur
from vehicules.models import Voiture
from .models import Reservation


class ReservationWorkflowTest(TestCase):
    def setUp(self):
        self.client_user = Utilisateur.objects.create_user(
            username='client1',
            email='client1@example.com',
            password='StrongPassword123!',
        )
        self.staff_user = Utilisateur.objects.create_user(
            username='staff_admin',
            email='staff_admin@example.com',
            password='StrongPassword123!',
            is_staff=True,
            is_superuser=False,
        )
        self.car_available = Voiture.objects.create(
            marque='Peugeot',
            nom='208',
            prix_par_jour=Decimal('400.00'),
            disponible=True,
            est_promo=True,
            reduction_promo=10,
        )
        self.car_unavailable = Voiture.objects.create(
            marque='Renault',
            nom='Megane',
            prix_par_jour=Decimal('450.00'),
            disponible=False,
        )

    def test_create_reservation_computes_promo_total_and_blocks_overlap(self):
        self.client.force_login(self.client_user)
        d1 = date.today() + timedelta(days=2)
        d2 = date.today() + timedelta(days=5)

        resp = self.client.post(
            reverse('creer_reservation', args=[self.car_available.id]),
            {'date_debut': d1.isoformat(), 'date_fin': d2.isoformat()},
        )
        self.assertRedirects(resp, reverse('mes_reservations'))
        res = Reservation.objects.get()
        self.assertEqual(res.montant_total, Decimal('1080.00'))

        # Overlapping booking must be rejected
        resp_overlap = self.client.post(
            reverse('creer_reservation', args=[self.car_available.id]),
            {'date_debut': (d1 + timedelta(days=1)).isoformat(), 'date_fin': (d2 + timedelta(days=1)).isoformat()},
        )
        self.assertRedirects(resp_overlap, reverse('voiture_detail', args=[self.car_available.id]))
        self.assertEqual(Reservation.objects.count(), 1)

    def test_cannot_book_unavailable_vehicle(self):
        self.client.force_login(self.client_user)
        d1 = date.today() + timedelta(days=2)
        d2 = date.today() + timedelta(days=4)

        resp = self.client.post(
            reverse('creer_reservation', args=[self.car_unavailable.id]),
            {'date_debut': d1.isoformat(), 'date_fin': d2.isoformat()},
        )
        self.assertRedirects(resp, reverse('voiture_detail', args=[self.car_unavailable.id]))
        self.assertEqual(Reservation.objects.count(), 0)

    def test_cancel_reservation_sets_status_annulee_instead_of_deleting(self):
        self.client.force_login(self.client_user)
        res = Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_available,
            date_debut=date.today() + timedelta(days=3),
            date_fin=date.today() + timedelta(days=5),
            statut='en_attente',
        )
        resp = self.client.post(reverse('annuler_reservation', args=[res.id]))
        self.assertRedirects(resp, reverse('mes_reservations'))
        res.refresh_from_db()
        self.assertEqual(res.statut, 'annulee')

    def test_staff_user_can_manage_validate_finish_and_export_pdf(self):
        self.client.force_login(self.staff_user)
        res = Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_available,
            date_debut=date.today() + timedelta(days=3),
            date_fin=date.today() + timedelta(days=6),
            statut='en_attente',
        )

        # Dashboard accessible to is_staff (non-superuser)
        self.assertEqual(self.client.get(reverse('admin_dashboard')).status_code, 200)

        # Manage reservations username filter must not 500
        manage_resp = self.client.get(reverse('admin_manage_reservations'), {'user': 'client1'})
        self.assertEqual(manage_resp.status_code, 200)
        self.assertIn(res, list(manage_resp.context['reservations']))

        # Validate -> confirmee
        self.client.post(reverse('admin_validate_reservation', args=[res.id]))
        res.refresh_from_db()
        self.assertEqual(res.statut, 'confirmee')

        # Finish -> terminee
        self.client.post(reverse('admin_finish_reservation', args=[res.id]))
        res.refresh_from_db()
        self.assertEqual(res.statut, 'terminee')

        # Contract PDF generation
        pdf_resp = self.client.get(reverse('admin_reservation_contract_pdf', args=[res.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF'))

    def test_refuse_reservation_requires_motif(self):
        self.client.force_login(self.staff_user)
        res = Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_available,
            date_debut=date.today() + timedelta(days=10),
            date_fin=date.today() + timedelta(days=12),
            statut='en_attente',
        )
        self.client.post(reverse('admin_refuse_reservation', args=[res.id]), {'motif': '   '})
        res.refresh_from_db()
        self.assertEqual(res.statut, 'en_attente')

        self.client.post(reverse('admin_refuse_reservation', args=[res.id]), {'motif': 'Maintenance prévue'})
        res.refresh_from_db()
        self.assertEqual(res.statut, 'refusee')
        self.assertEqual(res.motif_refus, 'Maintenance prévue')

    def test_booking_recalculates_optional_extras_server_side(self):
        self.client.force_login(self.client_user)
        d1 = date.today() + timedelta(days=4)
        d2 = date.today() + timedelta(days=7)  # 3 days
        # car_available promo price = 360/day; gps (+40) + assurance_complete (+80) = +120/day
        # Expected: 3 * (360 + 120) = 1440.00 (extras = 360.00)
        resp = self.client.post(
            reverse('creer_reservation', args=[self.car_available.id]),
            {
                'date_debut': d1.isoformat(),
                'date_fin': d2.isoformat(),
                'extras': ['gps', 'assurance_complete', 'fake_hacked_extra'],
            },
        )
        self.assertRedirects(resp, reverse('mes_reservations'))
        res = Reservation.objects.get()
        self.assertEqual(res.options_choisies, ['gps', 'assurance_complete'])
        self.assertEqual(res.montant_options, Decimal('360.00'))
        self.assertEqual(res.montant_total, Decimal('1440.00'))

    def test_maintenance_vehicle_blocks_online_booking(self):
        maint_car = Voiture.objects.create(
            marque='Volvo',
            nom='XC60',
            prix_par_jour=Decimal('700.00'),
            statut_vehicule='maintenance',
        )
        self.client.force_login(self.client_user)
        resp = self.client.post(
            reverse('creer_reservation', args=[maint_car.id]),
            {
                'date_debut': (date.today() + timedelta(days=2)).isoformat(),
                'date_fin': (date.today() + timedelta(days=4)).isoformat(),
            },
        )
        self.assertRedirects(resp, reverse('voiture_detail', args=[maint_car.id]))
        self.assertEqual(Reservation.objects.count(), 0)

    def test_client_pdf_contract_download_ownership_and_status_guards(self):
        other_client = Utilisateur.objects.create_user(
            username='client2',
            email='client2@example.com',
            password='StrongPassword123!',
        )
        res = Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_available,
            date_debut=date.today() + timedelta(days=3),
            date_fin=date.today() + timedelta(days=5),
            statut='en_attente',
        )

        # Pending reservation cannot download PDF yet
        self.client.force_login(self.client_user)
        r_pending = self.client.get(reverse('client_reservation_contract_pdf', args=[res.id]))
        self.assertRedirects(r_pending, reverse('mes_reservations'))

        # Confirm reservation -> owner gets 200 PDF
        res.statut = 'confirmee'
        res.save(update_fields=['statut'])
        r_owner = self.client.get(reverse('client_reservation_contract_pdf', args=[res.id]))
        self.assertEqual(r_owner.status_code, 200)
        self.assertEqual(r_owner['Content-Type'], 'application/pdf')
        self.assertTrue(r_owner.content.startswith(b'%PDF'))

        # Other client receives 403 Forbidden
        self.client.force_login(other_client)
        r_other = self.client.get(reverse('client_reservation_contract_pdf', args=[res.id]))
        self.assertEqual(r_other.status_code, 403)

    def test_admin_payment_status_update_and_csv_export_bom(self):
        self.client.force_login(self.staff_user)
        res = Reservation.objects.create(
            utilisateur=self.client_user,
            voiture=self.car_available,
            date_debut=date.today() + timedelta(days=6),
            date_fin=date.today() + timedelta(days=9),
            statut='confirmee',
            options_choisies=['gps'],
        )
        self.client.post(
            reverse('admin_update_payment_status', args=[res.id]),
            {'statut_paiement': 'paye'},
        )
        res.refresh_from_db()
        self.assertEqual(res.statut_paiement, 'paye')

        csv_resp = self.client.get(reverse('admin_export_reservations_csv'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])
        self.assertTrue(csv_resp.content.startswith(b'\xef\xbb\xbf'))
        decoded = csv_resp.content.decode('utf-8-sig')
        self.assertIn('Peugeot 208', decoded)
        self.assertIn('Payé', decoded)

    def test_profile_driving_license_photo_upload(self):
        from io import BytesIO
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from PIL import Image

        buf = BytesIO()
        Image.new('RGB', (200, 120), color=(15, 23, 42)).save(buf, format='JPEG')
        buf.seek(0)
        license_img = SimpleUploadedFile('permis.jpg', buf.read(), content_type='image/jpeg')

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                self.client.force_login(self.client_user)
                resp = self.client.post(
                    reverse('update_profile'),
                    {
                        'first_name': 'Youssef',
                        'last_name': 'Driver',
                        'email': 'client1@example.com',
                        'numero_permis': 'MA-9999',
                        'photo_permis': license_img,
                    },
                )
                self.assertRedirects(resp, reverse('profile'))
                self.client_user.refresh_from_db()
                self.assertTrue(bool(self.client_user.photo_permis.name))
                self.assertTrue(self.client_user.photo_permis.name.startswith('permis/'))
