from django.urls import path
from . import views

urlpatterns = [
    path('', views.voiture_list, name='voiture_list'),
    path('voiture/<int:id>/', views.voiture_detail, name='voiture_detail'),
    path('voiture/<int:id>/avis/', views.submit_review, name='submit_review'),
    path('api/<int:id>/booked-dates/', views.vehicle_booked_dates_api, name='vehicle_booked_dates_api'),
    path('favori/<int:id>/', views.toggle_favorite, name='toggle_favorite'),
    path('favoris/', views.favorites_list, name='favorites_list'),
    path('comparer/', views.compare_vehicles, name='compare_vehicles'),
    path('admin/vehicles/', views.admin_vehicles_list, name='admin_vehicles_list'),
    path('admin/vehicles/add/', views.admin_vehicle_add, name='admin_vehicle_add'),
    path('admin/vehicles/edit/<int:id>/', views.admin_vehicle_edit, name='admin_vehicle_edit'),
    path('admin/vehicles/delete/<int:id>/', views.admin_vehicle_delete, name='admin_vehicle_delete'),
]
