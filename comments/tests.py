from rest_framework.test import APITestCase

from accounts.models import User
from projects.models import Project
from tasks.models import Task
from teams.models import Team


class CommentTests(APITestCase):

    def setUp(self):
        self.manager = self.make('lead', 'MANAGER')
        self.employee = self.make('worker', 'EMPLOYEE')
        self.outsider = self.make('other', 'EMPLOYEE')
        team = Team.objects.create(name='Core', manager=self.manager)
        project = Project.objects.create(
            name='Site', team=team,
            start_date='2027-01-01', end_date='2027-02-01'
        )
        project.members.add(self.employee)
        self.task = Task.objects.create(
            title='Home page', project=project, due_date='2027-01-15'
        )
        self.task.assigned_to.add(self.employee)

    def make(self, username, role):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            role=role
        )

    def add(self, user, content='Started'):
        self.client.force_authenticate(user)
        return self.client.post(
            '/api/comments/', {'task': self.task.id, 'content': content}
        )

    def test_member_and_lead_see_each_comment_once(self):
        self.assertEqual(self.add(self.employee).status_code, 201)
        for user in [self.employee, self.manager]:
            self.client.force_authenticate(user)
            response = self.client.get(f'/api/comments/?task={self.task.id}')
            self.assertEqual(len(response.data), 1)

    def test_outsider_cannot_read_or_comment(self):
        self.add(self.employee)
        self.assertEqual(self.add(self.outsider).status_code, 403)
        self.assertEqual(len(self.client.get('/api/comments/').data), 0)

    def test_only_author_edits(self):
        url = f"/api/comments/{self.add(self.employee).data['id']}/"
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.patch(url, {'content': 'x'}).status_code, 403)
        self.client.force_authenticate(self.employee)
        self.assertEqual(self.client.patch(url, {'content': 'Done'}).status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 204)
