from rest_framework.test import APITestCase

from accounts.models import User
from comments.models import Comment
from projects.models import Project
from tasks.models import Task
from teams.models import Team
from .models import Notification


class AssignmentNotificationTests(APITestCase):

    def test_assigned_employee_is_notified_once(self):
        employee = User.objects.create_user(
            username='worker', email='worker@example.com'
        )
        team = Team.objects.create(name='Core')
        project = Project.objects.create(
            name='Site', team=team,
            start_date='2027-01-01', end_date='2027-02-01'
        )
        task = Task.objects.create(
            title='Home page', project=project, due_date='2027-01-15'
        )

        task.assigned_to.add(employee)
        task.assigned_to.add(employee)

        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, employee)
        self.assertIn('Home page', notification.message)

    def test_recipient_reads_only_own_notifications(self):
        owner = User.objects.create_user(username='a', email='a@example.com')
        other = User.objects.create_user(username='b', email='b@example.com')
        team = Team.objects.create(name='Core')
        project = Project.objects.create(
            name='Site', team=team,
            start_date='2027-01-01', end_date='2027-02-01'
        )
        task = Task.objects.create(
            title='Home page', project=project, due_date='2027-01-15'
        )
        task.assigned_to.add(owner)
        url = f'/api/notifications/{Notification.objects.get().id}/mark_read/'

        self.client.force_authenticate(other)
        self.assertEqual(self.client.get('/api/notifications/').data, [])
        self.assertEqual(self.client.post(url).status_code, 404)

        self.client.force_authenticate(owner)
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertTrue(self.client.get('/api/notifications/').data[0]['is_read'])
        self.assertEqual(
            self.client.post('/api/notifications/mark_all_read/').status_code, 200
        )

    def test_manager_assigns_task_through_api(self):
        manager = User.objects.create_user(
            username='lead', email='lead@example.com', role='MANAGER'
        )
        first = User.objects.create_user(username='a', email='a@example.com')
        second = User.objects.create_user(username='b', email='b@example.com')
        team = Team.objects.create(name='Core', manager=manager)
        project = Project.objects.create(
            name='Site', team=team,
            start_date='2027-01-01', end_date='2027-02-01'
        )
        project.members.add(first, second)

        self.client.force_authenticate(manager)
        response = self.client.post('/api/tasks/', {
            'title': 'Create Login API',
            'project': project.id,
            'assigned_to': [first.id],
            'due_date': '2027-01-15',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            Notification.objects.get().message,
            'You have been assigned a new task: Create Login API'
        )

        # Adding someone later notifies only the new person.
        self.client.patch(
            f"/api/tasks/{response.data['id']}/",
            {'assigned_to': [first.id, second.id]},
            format='json'
        )
        self.assertEqual(Notification.objects.filter(recipient=first).count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=second).count(), 1)

    def test_comment_notifies_everyone_on_the_task_except_the_author(self):
        def make(username, role='EMPLOYEE'):
            return User.objects.create_user(
                username=username, email=f'{username}@example.com', role=role
            )

        admin = make('boss', 'ADMIN')
        lead = make('lead', 'MANAGER')
        author = make('a')
        other = make('b')
        team = Team.objects.create(name='Core', manager=lead)
        project = Project.objects.create(
            name='Site', team=team,
            start_date='2027-01-01', end_date='2027-02-01'
        )
        task = Task.objects.create(
            title='Home page', project=project,
            due_date='2027-01-15', created_by=admin
        )
        task.assigned_to.add(author, other)
        Notification.objects.all().delete()

        comment = Comment.objects.create(task=task, user=author, content='Done')
        comment.content = 'Done now'
        comment.save()

        recipients = sorted(
            Notification.objects.values_list('recipient__username', flat=True)
        )
        self.assertEqual(recipients, ['b', 'boss', 'lead'])
        self.assertEqual(
            Notification.objects.first().message, 'a commented on: Home page'
        )
