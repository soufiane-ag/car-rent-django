from django.urls import path
from . import views

urlpatterns = [
    path('', views.contact, name='contact'),
    path('admin/messages/', views.admin_messages, name='admin_messages'),
    path('admin/messages/<int:id>/status/', views.admin_message_update_status, name='admin_message_update_status'),
    path('admin/messages/<int:id>/delete/', views.admin_message_delete, name='admin_message_delete'),
]
