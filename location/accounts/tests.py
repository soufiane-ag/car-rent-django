from django.test import TestCase
from django.urls import reverse

from .models import Utilisateur


class AccountsSecurityTest(TestCase):
    def setUp(self):
        self.staff_user = Utilisateur.objects.create_user(
            username='admin_staff',
            email='admin_staff@example.com',
            password='StrongPassword123!',
            is_staff=True,
        )
        self.client_user = Utilisateur.objects.create_user(
            username='client_acc',
            email='client_acc@example.com',
            password='StrongPassword123!',
        )

    def test_login_respects_safe_next_and_blocks_external_redirect(self):
        safe_resp = self.client.post(
            reverse('login'),
            {
                'username': 'client_acc',
                'password': 'StrongPassword123!',
                'next': reverse('profile'),
            },
        )
        self.assertRedirects(safe_resp, reverse('profile'))

        self.client.logout()
        evil_resp = self.client.post(
            reverse('login'),
            {
                'username': 'client_acc',
                'password': 'StrongPassword123!',
                'next': 'https://evil.example.com/phish',
            },
        )
        self.assertRedirects(evil_resp, reverse('accueil'))

    def test_admin_user_mutations_require_post_and_protect_self(self):
        self.client.force_login(self.staff_user)

        # GET must be rejected (405)
        self.assertEqual(
            self.client.get(reverse('admin_user_toggle_active', args=[self.client_user.id])).status_code,
            405,
        )
        self.assertEqual(
            self.client.get(reverse('admin_user_delete', args=[self.client_user.id])).status_code,
            405,
        )

        # Staff cannot deactivate or demote themselves
        self.client.post(reverse('admin_user_toggle_active', args=[self.staff_user.id]))
        self.staff_user.refresh_from_db()
        self.assertTrue(self.staff_user.is_active)

        self.client.post(reverse('admin_user_toggle_staff', args=[self.staff_user.id]))
        self.staff_user.refresh_from_db()
        self.assertTrue(self.staff_user.is_staff)

        # Staff can toggle another non-superuser client's license
        self.client.post(reverse('admin_user_verify_license', args=[self.client_user.id]))
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.permis_valide)
