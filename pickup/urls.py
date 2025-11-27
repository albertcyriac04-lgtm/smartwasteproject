from django.urls import path
from . import views

app_name = 'pickup'

urlpatterns = [
    path('', views.public_homepage, name='home'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('register/', views.register, name='register'),
    path('account/edit/', views.edit_profile, name='edit_profile'),
    path('account/password/', views.change_password, name='change_password'),
    path('citizen/dashboard/', views.citizen_dashboard, name='citizen_dashboard'),
    path('driver/dashboard/', views.driver_dashboard, name='driver_dashboard'),
    path('app-admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('app-admin/manage/', views.admin_manage, name='admin_manage'),
    path('app-admin/user/<int:user_id>/edit/', views.admin_edit_user, name='admin_edit_user'),
    path('app-admin/user/<int:user_id>/delete/', views.admin_delete_user, name='admin_delete_user'),
    path('app-admin/pickup/<int:pk>/edit/', views.admin_edit_pickup, name='admin_edit_pickup'),
    path('app-admin/pickup/<int:pk>/delete/', views.admin_delete_pickup, name='admin_delete_pickup'),
    path('app-admin/report/', views.admin_report, name='admin_report'),
    path('app-admin/report/pdf/', views.admin_report_pdf, name='admin_report_pdf'),
    path('app-admin/report/csv/', views.admin_report_csv, name='admin_report_csv'),
    path('pickup/create/', views.create_pickup, name='create_pickup'),
    path('subscribe/', views.subscribe, name='subscribe'),
    path('pickup/assign/<int:pk>/', views.assign_driver, name='assign_driver'),
    path('pickup/collect/<int:pk>/', views.mark_collected, name='mark_collected'),
    path('pickup/<int:pk>/delete/', views.citizen_delete_pickup, name='citizen_delete_pickup'),
    path('pickup/<int:pk>/edit-date/', views.citizen_edit_pickup_date, name='citizen_edit_pickup_date'),
    path('pickup/<int:pk>/edit/', views.citizen_edit_pickup, name='citizen_edit_pickup'),
    path('app-admin/pickup/<int:pk>/status/', views.staff_update_pickup_status, name='staff_update_pickup_status'),
    # Bulk assignment
    path('app-admin/bulk-assign/', views.admin_bulk_assign_pickups, name='admin_bulk_assign_pickups'),
    path('api/admin/bulk-assign/', views.admin_bulk_assign_action, name='admin_bulk_assign_action'),
    # Password Reset URLs
    path('password-reset/', views.CustomPasswordResetView.as_view(), name='password_reset'),
    path('password-reset/done/', views.CustomPasswordResetDoneView.as_view(), name='password_reset_done'),
    path('password-reset/confirm/<uidb64>/<token>/', views.CustomPasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('password-reset/complete/', views.CustomPasswordResetCompleteView.as_view(), name='password_reset_complete'),
]
