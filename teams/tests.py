from rest_framework.test import APITestCase

from accounts.models import User
from .models import Team


class TeamManagementTests(APITestCase):

    def setUp(self):
        self.admin = self.make('boss', 'ADMIN')
        self.manager = self.make('lead', 'MANAGER')
        self.employee = self.make('worker', 'EMPLOYEE')

    def make(self, username, role):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            role=role
        )

    def create_team(self, user, **data):
        self.client.force_authenticate(user)
        return self.client.post('/api/teams/', {'name': 'Core', **data}, format='json')

    def test_manager_creates_team_with_members(self):
        response = self.create_team(self.manager, members=[self.employee.id])
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['manager'], self.manager.id)
        self.assertEqual(response.data['members'], [self.employee.id])

    def test_employee_cannot_create_team(self):
        self.assertEqual(self.create_team(self.employee).status_code, 403)

    def test_members_must_be_employees(self):
        response = self.create_team(self.admin, members=[self.manager.id])
        self.assertEqual(response.status_code, 400)

    def test_manager_must_not_be_an_employee(self):
        response = self.create_team(self.admin, manager=self.employee.id)
        self.assertEqual(response.status_code, 400)

    def test_employee_sees_only_own_teams(self):
        Team.objects.create(name='Mine').members.add(self.employee)
        Team.objects.create(name='Other')
        self.client.force_authenticate(self.employee)
        names = [team['name'] for team in self.client.get('/api/teams/').data]
        self.assertEqual(names, ['Mine'])

    def test_only_admin_changes_roles(self):
        url = f'/api/accounts/roles/{self.employee.id}/'
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.patch(url, {'role': 'ADMIN'}).status_code, 403)

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(url, {'role': 'MANAGER'}).status_code, 200)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.role, 'MANAGER')

    def test_admin_cannot_change_own_role(self):
        self.client.force_authenticate(self.admin)
        url = f'/api/accounts/roles/{self.admin.id}/'
        self.assertEqual(self.client.patch(url, {'role': 'EMPLOYEE'}).status_code, 400)

    def test_admin_adds_updates_and_deletes_user(self):
        self.client.force_authenticate(self.admin)
        data = {'username': 'new', 'email': 'new@example.com'}
        self.assertEqual(self.client.post('/api/accounts/roles/', data).status_code, 400)

        data['password'] = 'Sample-pass-91'
        response = self.client.post('/api/accounts/roles/', data)
        self.assertEqual(response.status_code, 201)
        self.assertTrue(User.objects.get(username='new').check_password('Sample-pass-91'))

        url = f"/api/accounts/roles/{response.data['id']}/"
        response = self.client.patch(url, {'first_name': 'Neo', 'password': 'Other-pass-92'})
        self.assertEqual(response.data['first_name'], 'Neo')
        self.assertTrue(User.objects.get(username='new').check_password('Other-pass-92'))

        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(User.objects.filter(username='new').exists())

    def test_delete_is_restricted(self):
        self.client.force_authenticate(self.manager)
        url = f'/api/accounts/roles/{self.employee.id}/'
        self.assertEqual(self.client.delete(url).status_code, 403)

        self.client.force_authenticate(self.admin)
        url = f'/api/accounts/roles/{self.admin.id}/'
        self.assertEqual(self.client.delete(url).status_code, 403)
