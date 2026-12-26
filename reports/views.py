from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from projects.models import Project
from tasks.models import Task

User = get_user_model()


def get_visible_projects(user):
    if user.role == 'ADMIN':
        return Project.objects.all()

    if user.role == 'MANAGER':
        return Project.objects.filter(team__manager=user)

    return Project.objects.filter(members=user)


def get_visible_tasks(user):
    if user.role == 'ADMIN':
        return Task.objects.all()

    if user.role == 'MANAGER':
        return Task.objects.filter(project__team__manager=user)

    return Task.objects.filter(
        Q(project__members=user) | Q(assigned_to=user)
    ).distinct()


class DashboardReportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        projects = get_visible_projects(request.user)
        tasks = get_visible_tasks(request.user)

        today = timezone.localdate()

        total_projects = projects.count()
        total_tasks = tasks.count()

        completed_tasks = tasks.filter(
            status='COMPLETED'
        ).count()

        todo_tasks = tasks.filter(
            status='TODO'
        ).count()

        in_progress_tasks = tasks.filter(
            status='IN_PROGRESS'
        ).count()

        review_tasks = tasks.filter(
            status='REVIEW'
        ).count()

        overdue_tasks = tasks.filter(
            due_date__lt=today
        ).exclude(status='COMPLETED').count()

        completion_percentage = (
            round((completed_tasks / total_tasks) * 100, 2)
            if total_tasks > 0 else 0
        )

        data = {
            'total_projects': total_projects,
            'total_tasks': total_tasks,
            'completed_tasks': completed_tasks,
            'todo_tasks': todo_tasks,
            'in_progress_tasks': in_progress_tasks,
            'review_tasks': review_tasks,
            'overdue_tasks': overdue_tasks,
            'completion_percentage': completion_percentage
        }

        return Response(data)


class ProjectReportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        today = timezone.localdate()

        projects = get_visible_projects(request.user)

        projects = projects.annotate(
            total_tasks=Count('tasks', distinct=True),

            completed_tasks=Count(
                'tasks',
                filter=Q(tasks__status='COMPLETED'),
                distinct=True
            ),

            todo_tasks=Count(
                'tasks',
                filter=Q(tasks__status='TODO'),
                distinct=True
            ),

            in_progress_tasks=Count(
                'tasks',
                filter=Q(tasks__status='IN_PROGRESS'),
                distinct=True
            ),

            review_tasks=Count(
                'tasks',
                filter=Q(tasks__status='REVIEW'),
                distinct=True
            ),

            overdue_tasks=Count(
                'tasks',
                filter=(
                    Q(tasks__due_date__lt=today)
                    & ~Q(tasks__status='COMPLETED')
                ),
                distinct=True
            )
        ).order_by('id')

        data = []

        for project in projects:

            percentage = (
                round(
                    project.completed_tasks /
                    project.total_tasks * 100, 2
                )
                if project.total_tasks > 0 else 0
            )

            data.append({
                'project_id': project.id,
                'project_name': project.name,
                'total_tasks': project.total_tasks,
                'completed_tasks': project.completed_tasks,
                'todo_tasks': project.todo_tasks,
                'in_progress_tasks': project.in_progress_tasks,
                'review_tasks': project.review_tasks,
                'overdue_tasks': project.overdue_tasks,
                'completion_percentage': percentage
            })

        return Response(data)


class EmployeeReportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        if user.role == 'EMPLOYEE':
            employees = User.objects.filter(id=user.id)
        else:
            employees = User.objects.filter(role='EMPLOYEE')

            if user.role == 'MANAGER':
                employees = employees.filter(
                    assigned_tasks__project__team__manager=user
                ).distinct()

        tasks = get_visible_tasks(user)

        employees = employees.annotate(
            total_tasks=Count(
                'assigned_tasks',
                filter=Q(assigned_tasks__in=tasks),
                distinct=True
            ),

            completed_tasks=Count(
                'assigned_tasks',
                filter=(
                    Q(assigned_tasks__in=tasks)
                    & Q(assigned_tasks__status='COMPLETED')
                ),
                distinct=True
            ),

            in_progress_tasks=Count(
                'assigned_tasks',
                filter=(
                    Q(assigned_tasks__in=tasks)
                    & Q(assigned_tasks__status='IN_PROGRESS')
                ),
                distinct=True
            ),

            todo_tasks=Count(
                'assigned_tasks',
                filter=(
                    Q(assigned_tasks__in=tasks)
                    & Q(assigned_tasks__status='TODO')
                ),
                distinct=True
            )
        ).order_by('id')

        data = []

        for employee in employees:

            data.append({
                'employee_id': employee.id,
                'employee_name': employee.username,
                'total_tasks': employee.total_tasks,
                'completed_tasks': employee.completed_tasks,
                'in_progress_tasks': employee.in_progress_tasks,
                'todo_tasks': employee.todo_tasks
            })

        return Response(data)


class OverdueReportView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        today = timezone.localdate()

        tasks = get_visible_tasks(request.user).filter(
            due_date__lt=today
        ).exclude(
            status='COMPLETED'
        ).select_related(
            'project',
            'created_by'
        ).order_by('due_date')

        data = []

        for task in tasks:

            data.append({
                'task_id': task.id,
                'task_title': task.title,
                'project_name': task.project.name,
                'status': task.status,
                'due_date': task.due_date,
                'overdue_days': (today - task.due_date).days
            })

        return Response(data)
