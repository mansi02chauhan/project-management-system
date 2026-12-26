from django.urls import path

from .views import (
    DashboardReportView,
    ProjectReportView,
    EmployeeReportView,
    OverdueReportView
)

urlpatterns = [
    path('dashboard/', DashboardReportView.as_view(), name='dashboard-report'),
    path('projects/', ProjectReportView.as_view(), name='project-report'),
    path('employees/', EmployeeReportView.as_view(), name='employee-report'),
    path('overdue/', OverdueReportView.as_view(), name='overdue-report'),
]
