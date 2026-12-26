from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from projects.models import Project
from teams.models import Team
from .models import Task


class TaskTests(APITestCase):

    def setUp(self):
        self.manager = self.make('lead', 'MANAGER')
        self.employee = self.make('worker', 'EMPLOYEE')
        team = Team.objects.create(name='Core', manager=self.manager)
        project = Project.objects.create(
            name='Site', team=team,
            start_date='2020-01-01', end_date='2027-02-01'
        )
        project.members.add(self.employee)
        self.data = {
            'title': 'Home page',
            'project': project.id,
            'assigned_to': [self.employee.id],
            'due_date': '2027-01-15',
        }

    def make(self, username, role):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            role=role
        )

    def test_manager_creates_moves_and_deletes(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post('/api/tasks/', self.data, format='json')
        self.assertEqual(response.status_code, 201)

        url = f"/api/tasks/{response.data['id']}/"
        response = self.client.patch(url, {'status': 'REVIEW'}, format='json')
        self.assertEqual(response.data['status'], 'REVIEW')
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_employee_can_view_but_not_change(self):
        self.client.force_authenticate(self.manager)
        task = self.client.post('/api/tasks/', self.data, format='json').data

        self.client.force_authenticate(self.employee)
        self.assertEqual(len(self.client.get('/api/tasks/').data), 1)
        url = f"/api/tasks/{task['id']}/"
        self.assertEqual(self.client.patch(url, {'status': 'REVIEW'}).status_code, 403)

    def test_past_due_date_is_rejected(self):
        self.client.force_authenticate(self.manager)
        self.data['due_date'] = '2020-01-01'
        response = self.client.post('/api/tasks/', self.data, format='json')
        self.assertEqual(response.status_code, 400)

    def test_overdue_task_can_still_be_edited(self):
        self.client.force_authenticate(self.manager)
        task = self.client.post('/api/tasks/', self.data, format='json').data
        Task.objects.filter(id=task['id']).update(due_date='2020-01-01')

        response = self.client.patch(
            f"/api/tasks/{task['id']}/",
            {'title': 'New title', 'due_date': '2020-01-01'},
            format='json'
        )
        self.assertEqual(response.status_code, 200)

    def test_overdue_fields(self):
        self.client.force_authenticate(self.manager)
        task = self.client.post('/api/tasks/', self.data, format='json').data
        self.assertFalse(task['is_overdue'])
        self.assertEqual(task['overdue_days'], 0)

        url = f"/api/tasks/{task['id']}/"
        Task.objects.filter(id=task['id']).update(
            due_date=timezone.localdate() - timedelta(days=3)
        )
        data = self.client.get(url).data
        self.assertTrue(data['is_overdue'])
        self.assertEqual(data['overdue_days'], 3)

        data = self.client.patch(url, {'status': 'COMPLETED'}).data
        self.assertFalse(data['is_overdue'])
        self.assertEqual(data['overdue_days'], 0)

    def test_due_date_must_be_within_project_dates(self):
        self.client.force_authenticate(self.manager)
        self.data['due_date'] = '2027-03-01'
        response = self.client.post('/api/tasks/', self.data, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('due_date', response.data)

    def test_status_can_change_after_project_end_date_moves(self):
        self.client.force_authenticate(self.manager)
        task = self.client.post('/api/tasks/', self.data, format='json').data
        Project.objects.update(end_date='2027-01-01')
        url = f"/api/tasks/{task['id']}/"

        response = self.client.patch(
            url, {'status': 'REVIEW', 'due_date': '2027-01-15'}, format='json'
        )
        self.assertEqual(response.status_code, 200)

        # A new deadline must still be inside the project dates.
        response = self.client.patch(url, {'due_date': '2027-01-10'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_filter_by_due_date(self):
        self.client.force_authenticate(self.manager)
        self.client.post('/api/tasks/', self.data, format='json')

        def count(query):
            return len(self.client.get(f'/api/tasks/?{query}').data)

        # The limits include the date itself.
        self.assertEqual(count('due_before=2027-01-15&due_after=2027-01-15'), 1)
        self.assertEqual(count('due_before=2027-01-14'), 0)
        self.assertEqual(count('due_after=2027-01-16'), 0)

        for bad in ['tomorrow', '2027-02-30']:
            response = self.client.get(f'/api/tasks/?due_before={bad}')
            self.assertEqual(response.status_code, 400)

    def test_overdue_list(self):
        self.client.force_authenticate(self.manager)
        task = self.client.post('/api/tasks/', self.data, format='json').data
        self.assertEqual(self.client.get('/api/tasks/overdue/').data, [])

        Task.objects.filter(id=task['id']).update(due_date='2020-01-01')
        response = self.client.get('/api/tasks/overdue/')
        self.assertEqual([item['id'] for item in response.data], [task['id']])

        Task.objects.filter(id=task['id']).update(status='COMPLETED')
        self.assertEqual(self.client.get('/api/tasks/overdue/').data, [])

    def test_upcoming_list(self):
        self.client.force_authenticate(self.manager)
        task = self.client.post('/api/tasks/', self.data, format='json').data
        Task.objects.filter(id=task['id']).update(
            due_date=timezone.localdate() + timedelta(days=10)
        )

        self.assertEqual(self.client.get('/api/tasks/upcoming/').data, [])
        self.assertEqual(len(self.client.get('/api/tasks/upcoming/?days=10').data), 1)

        for bad in ['abc', '0', '366']:
            response = self.client.get(f'/api/tasks/upcoming/?days={bad}')
            self.assertEqual(response.status_code, 400)

    def test_due_today_list(self):
        self.client.force_authenticate(self.manager)
        task = self.client.post('/api/tasks/', self.data, format='json').data
        self.assertEqual(self.client.get('/api/tasks/due_today/').data, [])

        Task.objects.filter(id=task['id']).update(due_date=timezone.localdate())
        self.assertEqual(len(self.client.get('/api/tasks/due_today/').data), 1)

        Task.objects.filter(id=task['id']).update(status='COMPLETED')
        self.assertEqual(self.client.get('/api/tasks/due_today/').data, [])
