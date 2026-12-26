from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_user, name='login'),
    path('register/', views.register_user, name='register'),
    path('logout/', views.logout_view, name='logout_view'),

    path('profile/', views.profile, name='profile'),
    path('profile/update/', views.update_profile, name='update_profile'),

    path('admin-login-redirect/', views.admin_login_redirect, name='admin_login_redirect'),

    path('admin/users/', views.admin_users_list, name='admin_users_list'),
    path('admin/user/toggle-active/<int:id>/', views.admin_user_toggle_active, name='admin_user_toggle_active'),
    path('admin/user/toggle-staff/<int:id>/', views.admin_user_toggle_staff, name='admin_user_toggle_staff'),
    path('admin/user/verify-license/<int:id>/', views.admin_user_verify_license, name='admin_user_verify_license'),
    path('admin/user/delete/<int:id>/', views.admin_user_delete, name='admin_user_delete'),
]