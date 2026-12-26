from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class ProfileTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='asha', email='asha@example.com', password='Old-pass-4821'
        )
        User.objects.create_user(
            username='ravi', email='ravi@example.com', password='Old-pass-4821'
        )
        self.client.force_authenticate(self.user)

    def change(self, current='Old-pass-4821', new='New-pass-9137', confirm=None):
        return self.client.post('/api/accounts/change-password/', {
            'current_password': current,
            'new_password': new,
            'confirm_password': confirm or new,
        })

    def test_update_profile(self):
        response = self.client.patch(
            '/api/accounts/profile/',
            {'first_name': 'Asha', 'phone': '9876543210', 'role': 'ADMIN'}
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Asha')
        self.assertEqual(self.user.phone, '9876543210')
        self.assertEqual(self.user.role, 'EMPLOYEE')

    def test_cannot_take_another_email_or_username(self):
        response = self.client.patch(
            '/api/accounts/profile/',
            {'email': 'ravi@example.com', 'username': 'ravi'}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.data)
        self.assertIn('username', response.data)

    def test_change_password(self):
        old_refresh = str(RefreshToken.for_user(self.user))

        response = self.change()

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('New-pass-9137'))

        old = self.client.post('/api/accounts/refresh/', {'refresh': old_refresh})
        self.assertEqual(old.status_code, 401)
        self.assertNotIn('access', response.data)
        self.assertNotIn('refresh', response.data)

    def test_rejected_password_changes(self):
        for response in (
            self.change(current='wrong-password'),
            self.change(confirm='Something-else-55'),
            self.change(new='password'),
            self.change(new='Old-pass-4821'),
        ):
            self.assertEqual(response.status_code, 400)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Old-pass-4821'))
