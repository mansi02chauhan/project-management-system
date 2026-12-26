from django.db.models.signals import m2m_changed, post_save
from django.dispatch import receiver

from comments.models import Comment
from tasks.models import Task
from .models import Notification


@receiver(m2m_changed, sender=Task.assigned_to.through)
def create_task_assignment_notification(
    sender,
    instance,
    action,
    reverse,
    model,
    pk_set,
    **kwargs
):
    # Run only after employees are added to a task
    if action == 'post_add' and not reverse:

        notifications = []

        for user_id in pk_set:
            notifications.append(
                Notification(
                    recipient_id=user_id,
                    task=instance,
                    message=f'You have been assigned a new task: {instance.title}'
                )
            )

        Notification.objects.bulk_create(notifications)


@receiver(post_save, sender=Comment)
def create_comment_notification(sender, instance, created, **kwargs):
    # Editing a comment does not notify anyone again.
    if not created:
        return

    task = instance.task

    # Assigned employees, the team lead and the task's creator.
    recipients = set(task.assigned_to.values_list('id', flat=True))
    recipients.add(task.project.team.manager_id)
    recipients.add(task.created_by_id)

    # The author does not need a notification about their own comment.
    recipients -= {None, instance.user_id}

    message = f'{instance.user.username} commented on: {task.title}'[:255]

    Notification.objects.bulk_create(
        Notification(recipient_id=user_id, task=task, message=message)
        for user_id in recipients
    )
