from rest_framework.test import APITestCase

from accounts.models import User
from projects.models import Project
from tasks.models import Task
from teams.models import Team


class DashboardReportTests(APITestCase):

    def setUp(self):
        self.manager = self.make('lead', 'MANAGER')
        self.employee = self.make('worker', 'EMPLOYEE')
        self.outsider = self.make('other', 'EMPLOYEE')
        team = Team.objects.create(name='Core', manager=self.manager)
        project = Project.objects.create(
            name='Site', team=team,
            start_date='2020-01-01', end_date='2027-02-01'
        )
        project.members.add(self.employee)

        for status, due in [
            ('COMPLETED', '2020-02-01'),
            ('TODO', '2020-02-01'),
            ('REVIEW', '2027-01-15'),
        ]:
            task = Task.objects.create(
                title=status, project=project, status=status, due_date=due
            )
            # Being both a member and assigned must not count a task twice.
            task.assigned_to.add(self.employee)

    def make(self, username, role):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            role=role
        )

    def report(self, user):
        self.client.force_authenticate(user)
        return self.client.get('/api/reports/dashboard/').data

    def test_counts(self):
        for user in [self.manager, self.employee]:
            data = self.report(user)
            self.assertEqual(data['total_projects'], 1)
            self.assertEqual(data['total_tasks'], 3)
            self.assertEqual(data['completed_tasks'], 1)
            self.assertEqual(data['todo_tasks'], 1)
            self.assertEqual(data['review_tasks'], 1)
            self.assertEqual(data['overdue_tasks'], 1)
            self.assertEqual(data['completion_percentage'], 33.33)

    def test_user_with_no_work_gets_zeros(self):
        data = self.report(self.outsider)
        self.assertEqual(data['total_tasks'], 0)
        self.assertEqual(data['completion_percentage'], 0)

    def test_project_report(self):
        for user in [self.manager, self.employee]:
            self.client.force_authenticate(user)
            data = self.client.get('/api/reports/projects/').data
            self.assertEqual(len(data), 1)
            self.assertEqual(data[0]['project_name'], 'Site')
            self.assertEqual(data[0]['total_tasks'], 3)
            self.assertEqual(data[0]['overdue_tasks'], 1)
            self.assertEqual(data[0]['completion_percentage'], 33.33)

        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get('/api/reports/projects/').data, [])

    def test_employee_report(self):
        def rows(user):
            self.client.force_authenticate(user)
            return self.client.get('/api/reports/employees/').data

        own = rows(self.employee)
        self.assertEqual([row['employee_name'] for row in own], ['worker'])
        self.assertEqual(own[0]['total_tasks'], 3)
        self.assertEqual(own[0]['completed_tasks'], 1)
        self.assertEqual(own[0]['todo_tasks'], 1)

        # A manager sees only employees with tasks in their own teams.
        self.assertEqual(
            [row['employee_name'] for row in rows(self.manager)], ['worker']
        )
        self.assertEqual(rows(self.outsider)[0]['total_tasks'], 0)

    def test_overdue_report(self):
        for user in [self.manager, self.employee]:
            self.client.force_authenticate(user)
            data = self.client.get('/api/reports/overdue/').data
            self.assertEqual([row['task_title'] for row in data], ['TODO'])
            self.assertEqual(data[0]['project_name'], 'Site')
            self.assertGreater(data[0]['overdue_days'], 0)

        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get('/api/reports/overdue/').data, [])

    def test_login_required(self):
        self.assertEqual(self.client.get('/api/reports/dashboard/').status_code, 401)
