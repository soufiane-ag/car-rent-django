from django.urls import path
from . import views

urlpatterns = [
    path('creer/<int:voiture_id>/', views.creer_reservation, name='creer_reservation'),
    path('mes-reservations/', views.mes_reservations, name='mes_reservations'),
    path('contrat/<int:reservation_id>/', views.client_reservation_contract_pdf, name='client_reservation_contract_pdf'),
    path('annuler/<int:reservation_id>/', views.annuler_reservation, name='annuler_reservation'),
    path('modifier/<int:reservation_id>/', views.modifier_reservation, name='modifier_reservation'),

    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/manage-reservations/', views.admin_manage_reservations, name='admin_manage_reservations'),
    path('admin/export-csv/', views.admin_export_reservations_csv, name='admin_export_reservations_csv'),
    path('admin/payment-status/<int:reservation_id>/', views.admin_update_payment_status, name='admin_update_payment_status'),
    path('admin/validate-reservation/<int:reservation_id>/', views.admin_validate_reservation, name='admin_validate_reservation'),
    path('admin/finish-reservation/<int:reservation_id>/', views.admin_finish_reservation, name='admin_finish_reservation'),
    path('admin/contract/<int:reservation_id>/', views.admin_reservation_contract_pdf, name='admin_reservation_contract_pdf'),
    path('admin/refuse-reservation/<int:reservation_id>/', views.admin_refuse_reservation, name='admin_refuse_reservation'),
]
