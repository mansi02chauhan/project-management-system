from django.contrib import admin
from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):

    list_display = [
        'id',
        'title',
        'project',
        'status',
        'priority',
        'due_date',
        'created_by'
    ]

    list_filter = [
        'status',
        'priority',
        'due_date'
    ]

    search_fields = [
        'title',
        'project__name'
    ]

    filter_horizontal = [
        'assigned_to'
    ]