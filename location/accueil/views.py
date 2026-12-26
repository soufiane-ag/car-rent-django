from django.db.models import Avg, Count
from django.shortcuts import render
from vehicules.models import Voiture


def accueil(request):
    available_qs = (
        Voiture.objects.filter(disponible=True)
        .exclude(statut_vehicule='maintenance')
        .annotate(avg_note=Avg('reviews__note'), nb_avis=Count('reviews', distinct=True))
    )
    total_vehicules = available_qs.count()
    showcase_cars = available_qs.order_by('-est_promo', '-id')[:8]

    return render(request, 'accueil.html', {
        'total_vehicules': total_vehicules,
        'showcase_cars': showcase_cars,
    })
