from django.test import TestCase
from django.urls import reverse

from accounts.models import Utilisateur
from .models import ContactMessage


class ContactViewsTest(TestCase):
    def setUp(self):
        self.staff_user = Utilisateur.objects.create_user(
            username='staff_contact',
            email='staff_contact@example.com',
            password='StrongPassword123!',
            is_staff=True,
        )

    def test_public_contact_form_saves_message(self):
        resp = self.client.post(
            reverse('contact'),
            {
                'nom': 'Ali Test',
                'email': 'ali@example.com',
                'sujet': 'Demande de devis',
                'message': 'Bonjour, quels sont vos tarifs mensuels ?',
            },
        )
        self.assertRedirects(resp, reverse('contact'))
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_admin_messages_context_post_actions_and_xss_safety(self):
        msg = ContactMessage.objects.create(
            nom='<script>alert(1)</script>',
            email='xss@example.com',
            sujet='Test XSS',
            message='<img src=x onerror=alert(2)>',
        )
        self.client.force_login(self.staff_user)

        resp = self.client.get(reverse('admin_messages'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('contact_messages', resp.context)
        self.assertEqual(resp.context['unread_count'], 1)
        self.assertNotContains(resp, '<script>alert(1)</script>')

        # GET must not mutate status
        get_resp = self.client.get(reverse('admin_message_update_status', args=[msg.id]))
        self.assertEqual(get_resp.status_code, 405)

        # POST updates status to traite
        post_resp = self.client.post(
            reverse('admin_message_update_status', args=[msg.id]),
            {'status': 'traite'},
        )
        self.assertRedirects(post_resp, reverse('admin_messages'))
        msg.refresh_from_db()
        self.assertEqual(msg.status, 'traite')
        self.assertIsNotNone(msg.date_lecture)

        # POST deletes message
        del_resp = self.client.post(reverse('admin_message_delete', args=[msg.id]))
        self.assertRedirects(del_resp, reverse('admin_messages'))
        self.assertFalse(ContactMessage.objects.filter(id=msg.id).exists())
