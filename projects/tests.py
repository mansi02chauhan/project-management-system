from rest_framework.test import APITestCase

from accounts.models import User
from teams.models import Team


class ProjectTests(APITestCase):

    def setUp(self):
        self.manager = self.make('lead', 'MANAGER')
        self.employee = self.make('worker', 'EMPLOYEE')
        self.team = Team.objects.create(name='Core', manager=self.manager)
        self.team.members.add(self.employee)
        self.data = {
            'name': 'Site',
            'description': '',
            'team': self.team.id,
            'members': [self.employee.id],
            'start_date': '2027-01-01',
            'end_date': '2027-02-01',
            'status': 'PLANNING',
        }

    def make(self, username, role):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            role=role
        )

    def test_manager_creates_updates_and_deletes(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post('/api/projects/', self.data, format='json')
        self.assertEqual(response.status_code, 201)

        url = f"/api/projects/{response.data['id']}/"
        response = self.client.patch(url, {'status': 'COMPLETED'}, format='json')
        self.assertEqual(response.data['status'], 'COMPLETED')
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_employee_cannot_create(self):
        self.client.force_authenticate(self.employee)
        response = self.client.post('/api/projects/', self.data, format='json')
        self.assertEqual(response.status_code, 403)

    def test_end_date_before_start_date_is_rejected(self):
        self.client.force_authenticate(self.manager)
        self.data['end_date'] = '2026-01-01'
        response = self.client.post('/api/projects/', self.data, format='json')
        self.assertEqual(response.status_code, 400)
