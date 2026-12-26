from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from reservations.models import RESERVATION_EXTRAS, Reservation
from .forms import ReviewForm, VoitureForm
from .models import Favorite, Review, Voiture


def voiture_detail(request, id):
    car = get_object_or_404(
        Voiture.objects.annotate(
            avg_note=Avg('reviews__note'),
            nb_avis=Count('reviews', distinct=True),
        ),
        id=id,
    )
    reviews = car.reviews.select_related('utilisateur').all()

    is_favorite = False
    eligible_reservation = None
    if request.user.is_authenticated:
        is_favorite = Favorite.objects.filter(utilisateur=request.user, voiture=car).exists()
        eligible_reservation = (
            Reservation.objects.filter(
                utilisateur=request.user,
                voiture=car,
                statut='terminee',
                review__isnull=True,
            )
            .order_by('-date_fin')
            .first()
        )

    extras_catalog = [
        {
            'key': key,
            'label': meta['label'],
            'price_per_day': meta['price_per_day'],
            'icon': meta['icon'],
        }
        for key, meta in RESERVATION_EXTRAS.items()
    ]

    similar_cars = (
        Voiture.objects.filter(disponible=True)
        .exclude(statut_vehicule='maintenance')
        .exclude(id=car.id)
        .annotate(avg_note=Avg('reviews__note'), nb_avis=Count('reviews', distinct=True))
        .order_by('-est_promo', '-date_ajout')[:3]
    )

    return render(request, 'voiture_detail.html', {
        'car': car,
        'reviews': reviews,
        'is_favorite': is_favorite,
        'eligible_reservation': eligible_reservation,
        'review_form': ReviewForm(),
        'extras_catalog': extras_catalog,
        'booked_dates_url': reverse('vehicle_booked_dates_api', args=[car.id]),
        'similar_cars': similar_cars,
    })


def vehicle_booked_dates_api(request, id):
    """Return active booked date intervals as JSON for the interactive Flatpickr calendar."""
    car = get_object_or_404(Voiture, id=id)
    today = timezone.localdate()
    active_bookings = Reservation.objects.filter(
        voiture=car,
        statut__in=['en_attente', 'confirmee'],
        date_fin__gte=today,
    ).order_by('date_debut')

    booked_ranges = [
        {
            'from': res.date_debut.isoformat(),
            'to': res.date_fin.isoformat(),
            'status': res.statut,
        }
        for res in active_bookings
    ]

    return JsonResponse({
        'vehicle_id': car.id,
        'available': car.est_reservable,
        'status': car.statut_vehicule,
        'booked_ranges': booked_ranges,
    })


@login_required
@require_POST
def submit_review(request, id):
    """Allow a verified client with a completed reservation to submit one review."""
    car = get_object_or_404(Voiture, id=id)
    eligible_reservation = (
        Reservation.objects.filter(
            utilisateur=request.user,
            voiture=car,
            statut='terminee',
            review__isnull=True,
        )
        .order_by('-date_fin')
        .first()
    )

    if not eligible_reservation:
        messages.error(
            request,
            "Seuls les clients ayant une location terminée (et non encore évaluée) pour ce véhicule peuvent laisser un avis.",
        )
        return redirect('voiture_detail', id=car.id)

    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.voiture = car
        review.utilisateur = request.user
        review.reservation = eligible_reservation
        review.save()
        messages.success(request, "Merci ! Votre avis vérifié a été publié.")
    else:
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)

    return redirect('voiture_detail', id=car.id)


@login_required
@require_POST
def toggle_favorite(request, id):
    """Toggle a vehicle in the user's wishlist (AJAX or regular POST)."""
    car = get_object_or_404(Voiture, id=id)
    existing = Favorite.objects.filter(utilisateur=request.user, voiture=car).first()
    if existing:
        existing.delete()
        favorited = False
    else:
        Favorite.objects.create(utilisateur=request.user, voiture=car)
        favorited = True

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'favorited': favorited,
            'count': Favorite.objects.filter(utilisateur=request.user).count(),
        })

    messages.success(
        request,
        f"{car.marque} {car.nom} {'ajouté aux' if favorited else 'retiré des'} favoris.",
    )
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or reverse('voiture_list')
    return redirect(next_url)


@login_required
def favorites_list(request):
    """Display the authenticated client's saved wishlist vehicles."""
    favorites = (
        Favorite.objects.select_related('voiture')
        .filter(utilisateur=request.user)
        .order_by('-date_ajout')
    )
    return render(request, 'favorites.html', {'favorites': favorites})


def compare_vehicles(request):
    """Side-by-side comparison of 2 to 3 selected vehicles."""
    raw_ids = request.GET.get('ids', '')
    id_list = []
    for part in raw_ids.split(','):
        part = part.strip()
        if part.isdigit():
            val = int(part)
            if val not in id_list:
                id_list.append(val)
        if len(id_list) >= 3:
            break

    cars = list(
        Voiture.objects.filter(id__in=id_list)
        .annotate(avg_note=Avg('reviews__note'), nb_avis=Count('reviews', distinct=True))
    )
    # Preserve selection order
    cars_by_id = {c.id: c for c in cars}
    ordered_cars = [cars_by_id[i] for i in id_list if i in cars_by_id]

    all_cars = Voiture.objects.filter(disponible=True).exclude(statut_vehicule='maintenance').order_by('marque', 'nom')
    return render(request, 'voiture_compare.html', {
        'cars': ordered_cars,
        'selected_ids': [c.id for c in ordered_cars],
        'all_cars': all_cars,
    })


def voiture_list(request):
    """Liste des véhicules avec filtres, disponibilité par dates, notes moyennes et pagination."""
    voitures = (
        Voiture.objects.filter(disponible=True)
        .exclude(statut_vehicule='maintenance')
        .annotate(
            avg_note=Avg('reviews__note'),
            nb_avis=Count('reviews', distinct=True),
        )
    )

    q = request.GET.get('q', '').strip()
    if q:
        voitures = voitures.filter(
            Q(marque__icontains=q) |
            Q(nom__icontains=q) |
            Q(categorie__icontains=q)
        )

    categorie = request.GET.get('categorie', '').strip()
    if categorie:
        voitures = voitures.filter(categorie__iexact=categorie)

    carburant = request.GET.get('carburant', '').strip()
    if carburant:
        if carburant.lower() in ('electrique', 'électrique'):
            voitures = voitures.filter(
                Q(carburant__iexact='electrique')
                | Q(carburant__iexact='électrique')
                | Q(carburant__in=['Électrique', 'électrique', 'ÉLECTRIQUE'])
            )
        else:
            voitures = voitures.filter(carburant__iexact=carburant)

    transmission = request.GET.get('transmission', '').strip()
    if transmission:
        voitures = voitures.filter(transmission__iexact=transmission)

    prix_min = request.GET.get('prix_min', '').strip()
    if prix_min:
        try:
            voitures = voitures.filter(prix_par_jour__gte=Decimal(prix_min))
        except InvalidOperation:
            prix_min = ''

    prix_max = request.GET.get('prix_max', '').strip()
    if prix_max:
        try:
            voitures = voitures.filter(prix_par_jour__lte=Decimal(prix_max))
        except InvalidOperation:
            prix_max = ''

    places = request.GET.get('places', '').strip()
    if places:
        try:
            voitures = voitures.filter(nb_places=int(places))
        except ValueError:
            places = ''

    date_debut_str = request.GET.get('date_debut', '').strip()
    date_fin_str = request.GET.get('date_fin', '').strip()
    date_debut = parse_date(date_debut_str) if date_debut_str else None
    date_fin = parse_date(date_fin_str) if date_fin_str else None
    if date_debut and date_fin and date_fin > date_debut:
        voitures = voitures.exclude(
            reservations__statut__in=['en_attente', 'confirmee'],
            reservations__date_debut__lt=date_fin,
            reservations__date_fin__gt=date_debut,
        ).distinct()

    tri = request.GET.get('tri', '-date_ajout').strip()
    if tri == 'prix_asc':
        voitures = voitures.order_by('prix_par_jour')
    elif tri == 'prix_desc':
        voitures = voitures.order_by('-prix_par_jour')
    elif tri == 'annee_desc':
        voitures = voitures.order_by('-annee')
    elif tri == 'note_desc':
        voitures = voitures.order_by('-avg_note', '-nb_avis')
    else:
        tri = '-date_ajout'
        voitures = voitures.order_by('-date_ajout')

    total_voitures = voitures.count()
    paginator = Paginator(voitures, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    favorite_ids = set()
    if request.user.is_authenticated:
        favorite_ids = set(
            Favorite.objects.filter(utilisateur=request.user).values_list('voiture_id', flat=True)
        )

    context = {
        'voitures': page_obj,
        'total_voitures': total_voitures,
        'favorite_ids': favorite_ids,
        'search_params': {
            'q': q,
            'categorie': categorie,
            'carburant': carburant,
            'transmission': transmission,
            'prix_min': prix_min,
            'prix_max': prix_max,
            'places': places,
            'date_debut': date_debut_str if date_debut else '',
            'date_fin': date_fin_str if date_fin else '',
            'tri': tri,
        },
    }
    return render(request, 'voiture_list.html', context)


@staff_member_required(login_url='login')
def admin_vehicles_list(request):
    vehicles = (
        Voiture.objects.all()
        .annotate(avg_note=Avg('reviews__note'), nb_avis=Count('reviews', distinct=True))
        .order_by('-date_ajout')
    )

    q = request.GET.get('q', '').strip()
    if q:
        vehicles = vehicles.filter(Q(marque__icontains=q) | Q(nom__icontains=q))

    categorie = request.GET.get('categorie', '').strip()
    if categorie:
        vehicles = vehicles.filter(categorie__iexact=categorie)

    disponible = request.GET.get('disponible', '').strip()
    if disponible in ('0', '1'):
        vehicles = vehicles.filter(disponible=(disponible == '1'))

    statut_vehicule = request.GET.get('statut_vehicule', '').strip()
    if statut_vehicule in ('disponible', 'louee', 'maintenance'):
        vehicles = vehicles.filter(statut_vehicule=statut_vehicule)

    paginator = Paginator(vehicles, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'vehicles': page_obj,
        'total_vehicles': vehicles.count(),
        'search_q': q,
        'filter_categorie': categorie,
        'filter_disponible': disponible,
        'filter_statut': statut_vehicule,
    }
    return render(request, 'admin/admin_vehicles_list.html', context)


@staff_member_required(login_url='login')
def admin_vehicle_add(request):
    if request.method == 'POST':
        form = VoitureForm(request.POST, request.FILES)
        if form.is_valid():
            vehicle = form.save()
            messages.success(
                request,
                f"Le véhicule {vehicle.marque} {vehicle.nom} a été ajouté avec succès.",
            )
            return redirect('admin_vehicles_list')

        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
    else:
        form = VoitureForm()

    return render(request, 'admin/admin_vehicle_form.html', {
        'title': 'Ajouter un véhicule',
        'vehicle': None,
        'form': form,
    })


@staff_member_required(login_url='login')
def admin_vehicle_edit(request, id):
    vehicle = get_object_or_404(Voiture, id=id)

    if request.method == 'POST':
        form = VoitureForm(request.POST, request.FILES, instance=vehicle)
        if form.is_valid():
            updated_vehicle = form.save()
            messages.success(
                request,
                f"Le véhicule {updated_vehicle.marque} {updated_vehicle.nom} a été modifié avec succès.",
            )
            return redirect('admin_vehicles_list')

        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
    else:
        form = VoitureForm(instance=vehicle)

    return render(request, 'admin/admin_vehicle_form.html', {
        'title': 'Modifier le véhicule',
        'vehicle': vehicle,
        'form': form,
    })


@staff_member_required(login_url='login')
def admin_vehicle_delete(request, id):
    vehicle = get_object_or_404(Voiture, id=id)

    if request.method == 'POST':
        label = f"{vehicle.marque} {vehicle.nom}"
        vehicle.delete()
        messages.success(request, f"Véhicule {label} supprimé avec succès !")
        return redirect('admin_vehicles_list')

    return render(request, 'admin/confirm_delete.html', {'vehicle': vehicle})
