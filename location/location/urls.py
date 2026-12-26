"""
URL configuration for location (CarRent) project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include
from accounts.views import admin_login_redirect

urlpatterns = [
    path('admin/login/', admin_login_redirect),
    path('admin/', admin.site.urls),

    path('', include('accueil.urls')),
    path('voitures/', include('vehicules.urls')),
    path('accounts/', include('accounts.urls')),
    path('reservations/', include('reservations.urls')),
    path('contact/', include('contact.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
