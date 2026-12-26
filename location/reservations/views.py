import csv
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO
import json

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounts.models import Utilisateur
from vehicules.models import Voiture
from .models import RESERVATION_EXTRAS, Reservation


def _filter_admin_reservations(request):
    """Shared queryset filtering for admin reservations list and CSV export."""
    reservations = Reservation.objects.select_related('utilisateur', 'voiture').order_by('-date_reservation')

    q = request.GET.get('q', '').strip()
    user_q = request.GET.get('user', '').strip()
    status = request.GET.get('status', '').strip()
    payment = request.GET.get('payment', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()
    price_min = request.GET.get('price_min', '').strip()
    price_max = request.GET.get('price_max', '').strip()

    if q:
        reservations = reservations.filter(
            Q(voiture__nom__icontains=q) | Q(voiture__marque__icontains=q)
        )

    if user_q:
        user_filter = (
            Q(utilisateur__username__icontains=user_q) |
            Q(utilisateur__email__icontains=user_q)
        )
        if user_q.isdigit():
            user_filter |= Q(utilisateur_id=int(user_q))
        reservations = reservations.filter(user_filter)

    valid_statuses = {choice[0] for choice in Reservation.STATUT_CHOICES}
    if status in valid_statuses:
        reservations = reservations.filter(statut=status)
    else:
        status = ''

    valid_payments = {choice[0] for choice in Reservation.PAIEMENT_CHOICES}
    if payment in valid_payments:
        reservations = reservations.filter(statut_paiement=payment)
    else:
        payment = ''

    if date_from:
        parsed_from = parse_date(date_from)
        if parsed_from:
            reservations = reservations.filter(date_debut__gte=parsed_from)
        else:
            date_from = ''

    if date_to:
        parsed_to = parse_date(date_to)
        if parsed_to:
            reservations = reservations.filter(date_fin__lte=parsed_to)
        else:
            date_to = ''

    if price_min:
        try:
            reservations = reservations.filter(montant_total__gte=Decimal(price_min))
        except InvalidOperation:
            price_min = ''

    if price_max:
        try:
            reservations = reservations.filter(montant_total__lte=Decimal(price_max))
        except InvalidOperation:
            price_max = ''

    return reservations, {
        'current_q': q,
        'current_user': user_q,
        'current_status': status,
        'current_payment': payment,
        'current_date_from': date_from,
        'current_date_to': date_to,
        'current_price_min': price_min,
        'current_price_max': price_max,
    }


def _build_contract_pdf(reservation):
    """Build a branded, itemized ReportLab rental contract PDF for both staff and clients."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name='BannerTitle',
        parent=styles['Title'],
        textColor=colors.white,
        fontSize=19,
        leading=24,
        spaceAfter=2,
    ))
    styles.add(ParagraphStyle(
        name='BannerSub',
        parent=styles['Normal'],
        textColor=colors.HexColor('#cbd5e1'),
        fontSize=9.5,
    ))
    styles.add(ParagraphStyle(
        name='SectionHeading',
        parent=styles['Heading2'],
        textColor=colors.HexColor('#0f172a'),
        fontSize=12.5,
        spaceBefore=12,
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name='SmallMuted',
        parent=styles['Normal'],
        textColor=colors.HexColor('#475569'),
        fontSize=8.5,
        leading=12.5,
    ))
    styles.add(ParagraphStyle(
        name='RightBold',
        parent=styles['Normal'],
        alignment=TA_RIGHT,
        fontName='Helvetica-Bold',
        fontSize=10,
    ))

    story = []

    # Obsidian luxury header banner
    banner = Table(
        [[
            Paragraph("CARRENT — CONTRAT DE LOCATION", styles['BannerTitle']),
            Paragraph(
                f"<b>Référence :</b> CR-{reservation.id:05d}<br/>"
                f"<b>Émis le :</b> {reservation.date_reservation.strftime('%d/%m/%Y')}<br/>"
                f"<b>Statut :</b> {reservation.get_statut_display()}",
                ParagraphStyle('BannerMeta', parent=styles['BannerSub'], alignment=TA_RIGHT),
            ),
        ]],
        colWidths=[11.2 * cm, 6.2 * cm],
    )
    banner.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#0b1120')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 16),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 16),
        ('LEFTPADDING', (0, 0), (-1, -1), 16),
        ('RIGHTPADDING', (0, 0), (-1, -1), 16),
    ]))
    story.append(banner)
    story.append(Spacer(1, 14))

    # Client & Vehicle side-by-side summary
    permis_label = "Vérifié" if reservation.utilisateur.permis_valide else "À vérifier à l'agence"
    client_vehicle_table = Table(
        [
            ["LOCATAIRE (CLIENT)", "VÉHICULE LOUÉ"],
            [
                Paragraph(
                    f"<b>{reservation.utilisateur.full_name}</b> (@{reservation.utilisateur.username})<br/>"
                    f"Email : {reservation.utilisateur.email or '-'}<br/>"
                    f"Téléphone : {reservation.utilisateur.telephone or '-'}<br/>"
                    f"Adresse : {reservation.utilisateur.adresse or '-'}<br/>"
                    f"Permis : {reservation.utilisateur.numero_permis or 'Non renseigné'} ({permis_label})",
                    styles['SmallMuted'],
                ),
                Paragraph(
                    f"<b>{reservation.voiture.marque} {reservation.voiture.nom}</b><br/>"
                    f"Catégorie : {reservation.voiture.categorie or '-'} | Année : {reservation.voiture.annee or '-'}<br/>"
                    f"Carburant : {reservation.voiture.carburant or '-'} | Boîte : {reservation.voiture.transmission}<br/>"
                    f"Capacité : {reservation.voiture.nb_places or '-'} places / {reservation.voiture.nb_portes or '-'} portes<br/>"
                    f"Période : <b>{reservation.date_debut.strftime('%d/%m/%Y')} → {reservation.date_fin.strftime('%d/%m/%Y')}</b> ({reservation.nombre_jours} j)",
                    styles['SmallMuted'],
                ),
            ],
        ],
        colWidths=[8.7 * cm, 8.7 * cm],
    )
    client_vehicle_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eff6ff')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#1e3a8a')),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9.5),
        ('BOX', (0, 0), (-1, -1), 0.8, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.6, colors.HexColor('#e2e8f0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('PADDING', (0, 0), (-1, -1), 9),
    ]))
    story.append(client_vehicle_table)
    story.append(Spacer(1, 14))

    # Itemized pricing table
    story.append(Paragraph("Détail tarifaire & Paiement", styles['SectionHeading']))

    days = reservation.nombre_jours
    base_unit = reservation.voiture.prix_par_jour
    final_unit = reservation.voiture.prix_final
    base_line_total = (Decimal(days) * final_unit).quantize(Decimal('0.01'))

    price_rows = [
        ["Désignation", "Quantité", "Tarif unitaire", "Sous-total"],
        [
            f"Location {reservation.voiture.marque} {reservation.voiture.nom}",
            f"{days} jour(s)",
            f"{final_unit:.2f} DH / j",
            f"{base_line_total:.2f} DH",
        ],
    ]

    if reservation.voiture.est_promo and reservation.voiture.reduction_promo:
        savings = ((base_unit - final_unit) * Decimal(days)).quantize(Decimal('0.01'))
        price_rows.append([
            f"Remise promotionnelle incluse (-{reservation.voiture.reduction_promo}%)",
            f"{days} jour(s)",
            f"-{(base_unit - final_unit):.2f} DH / j",
            f"Économie {savings:.2f} DH",
        ])

    for opt in reservation.options_details:
        opt_sub = (Decimal(days) * opt['price_per_day']).quantize(Decimal('0.01'))
        price_rows.append([
            f"Option : {opt['label']}",
            f"{days} jour(s)",
            f"{opt['price_per_day']:.2f} DH / j",
            f"{opt_sub:.2f} DH",
        ])

    montant = reservation.montant_total if reservation.montant_total is not None else reservation.calculer_montant()
    price_rows.append([
        f"Statut du paiement : {reservation.get_statut_paiement_display()}",
        "",
        "TOTAL TTC",
        f"{montant:.2f} DH",
    ])

    pricing_table = Table(price_rows, colWidths=[8.4 * cm, 2.5 * cm, 3.3 * cm, 3.2 * cm])
    pricing_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
        ('BOX', (0, 0), (-1, -1), 0.8, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#f1f5f9')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (2, -1), (-1, -1), colors.HexColor('#1d4ed8')),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(pricing_table)
    story.append(Spacer(1, 14))

    # Terms & Conditions
    story.append(Paragraph("Conditions générales de mise à disposition", styles['SectionHeading']))
    story.append(Paragraph(
        "1. Le locataire s'engage à présenter un permis de conduire original en cours de validité et une pièce d'identité lors de la remise des clés.<br/>"
        "2. Le véhicule doit être restitué à la date convenue, dans le même état mécanique et de propreté, avec le niveau de carburant constaté au départ.<br/>"
        "3. Toute prolongation doit faire l'objet d'un accord préalable de CarRent. En cas de sinistre, le locataire s'engage à prévenir l'agence sous 24 heures.",
        styles['SmallMuted'],
    ))
    story.append(Spacer(1, 22))

    signatures = Table(
        [
            ["Signature du Locataire (Lu et approuvé)", "Cachet & Signature CarRent"],
            ["\n\n\n______________________________", "\n\n\n______________________________"],
        ],
        colWidths=[8.7 * cm, 8.7 * cm],
    )
    signatures.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('BOX', (0, 0), (-1, -1), 0.6, colors.HexColor('#e2e8f0')),
        ('INNERGRID', (0, 0), (-1, -1), 0.6, colors.HexColor('#e2e8f0')),
        ('PADDING', (0, 0), (-1, -1), 10),
    ]))
    story.append(signatures)

    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    return pdf


@login_required
def creer_reservation(request, voiture_id):
    voiture = get_object_or_404(Voiture, id=voiture_id)

    if request.method == 'POST':
        if not voiture.est_reservable:
            messages.error(request, "Ce véhicule n'est actuellement pas disponible à la location.")
            return redirect('voiture_detail', id=voiture.id)

        date_debut_str = request.POST.get('date_debut')
        date_fin_str = request.POST.get('date_fin')

        if not date_debut_str or not date_fin_str:
            messages.error(request, "Veuillez choisir une date de début et une date de fin.")
            return redirect('voiture_detail', id=voiture.id)

        date_debut = parse_date(date_debut_str)
        date_fin = parse_date(date_fin_str)

        if not date_debut or not date_fin:
            messages.error(request, "Les dates sont invalides.")
            return redirect('voiture_detail', id=voiture.id)

        if date_debut < date.today():
            messages.error(request, "La date de début ne peut pas être dans le passé.")
            return redirect('voiture_detail', id=voiture.id)

        if date_fin <= date_debut:
            messages.error(request, "La date de fin doit être après la date de début.")
            return redirect('voiture_detail', id=voiture.id)

        raw_extras = request.POST.getlist('extras')
        valid_extras = []
        for k in raw_extras:
            if k in RESERVATION_EXTRAS and k not in valid_extras:
                valid_extras.append(k)

        with transaction.atomic():
            conflit = Reservation.objects.filter(
                voiture=voiture,
                statut__in=['en_attente', 'confirmee'],
                date_debut__lt=date_fin,
                date_fin__gt=date_debut,
            ).exists()

            if conflit:
                messages.error(request, "Cette voiture est déjà réservée pour cette période.")
                return redirect('voiture_detail', id=voiture.id)

            reservation = Reservation(
                utilisateur=request.user,
                voiture=voiture,
                date_debut=date_debut,
                date_fin=date_fin,
                statut='en_attente',
                statut_paiement='non_paye',
                options_choisies=valid_extras,
            )
            reservation.montant_total = reservation.calculer_montant()
            reservation.save()

        messages.success(request, "Votre réservation a bien été enregistrée.")
        return redirect('mes_reservations')

    return redirect('voiture_detail', id=voiture.id)


@login_required
def mes_reservations(request):
    reservations = (
        Reservation.objects
        .select_related('voiture', 'review')
        .filter(utilisateur=request.user)
        .order_by('-date_reservation')
    )
    return render(request, 'mes_reservations.html', {'reservations': reservations})


@login_required
def client_reservation_contract_pdf(request, reservation_id):
    """Allow clients to download their own PDF contract for confirmed/completed reservations."""
    reservation = get_object_or_404(
        Reservation.objects.select_related('utilisateur', 'voiture'),
        id=reservation_id,
    )

    if reservation.utilisateur_id != request.user.id and not (request.user.is_staff or request.user.is_superuser):
        return HttpResponseForbidden("Accès refusé : ce contrat ne vous appartient pas.")

    if reservation.statut not in ('confirmee', 'terminee'):
        messages.error(
            request,
            "Le contrat PDF est disponible uniquement pour les réservations confirmées ou terminées.",
        )
        return redirect('mes_reservations')

    pdf = _build_contract_pdf(reservation)
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="contrat_carrent_{reservation.id}.pdf"'
    return response


@login_required
@require_POST
def annuler_reservation(request, reservation_id):
    reservation = get_object_or_404(
        Reservation,
        id=reservation_id,
        utilisateur=request.user,
    )

    if reservation.statut != 'en_attente':
        messages.error(request, "Vous ne pouvez annuler qu'une réservation en attente.")
        return redirect('mes_reservations')

    reservation.statut = 'annulee'
    reservation.save(update_fields=['statut'])
    messages.success(request, "La réservation a été annulée avec succès.")
    return redirect('mes_reservations')


@login_required
def modifier_reservation(request, reservation_id):
    reservation = get_object_or_404(
        Reservation,
        id=reservation_id,
        utilisateur=request.user,
    )

    if reservation.statut != 'en_attente':
        messages.error(request, "Impossible de modifier une réservation déjà confirmée, annulée, refusée ou terminée.")
        return redirect('mes_reservations')

    if request.method == 'POST':
        date_debut_str = request.POST.get('date_debut')
        date_fin_str = request.POST.get('date_fin')

        if not date_debut_str or not date_fin_str:
            messages.error(request, "Veuillez renseigner les deux dates.")
            return redirect('mes_reservations')

        date_debut = parse_date(date_debut_str)
        date_fin = parse_date(date_fin_str)

        if not date_debut or not date_fin:
            messages.error(request, "Les dates fournies sont invalides.")
            return redirect('mes_reservations')

        if date_debut < date.today():
            messages.error(request, "La date de début ne peut pas être dans le passé.")
            return redirect('mes_reservations')

        if date_fin <= date_debut:
            messages.error(request, "La date de fin doit être après la date de début.")
            return redirect('mes_reservations')

        with transaction.atomic():
            conflit = Reservation.objects.filter(
                voiture=reservation.voiture,
                statut__in=['en_attente', 'confirmee'],
                date_debut__lt=date_fin,
                date_fin__gt=date_debut,
            ).exclude(id=reservation.id).exists()

            if conflit:
                messages.error(request, "Cette voiture est déjà réservée pour cette nouvelle période.")
                return redirect('mes_reservations')

            reservation.date_debut = date_debut
            reservation.date_fin = date_fin
            reservation.montant_total = reservation.calculer_montant()
            reservation.save()

        messages.success(request, "Votre réservation a bien été modifiée.")
        return redirect('mes_reservations')

    return redirect('mes_reservations')


@staff_member_required(login_url='login')
def admin_dashboard(request):
    today = timezone.localdate()
    total_reservations = Reservation.objects.count()
    total_cars = Voiture.objects.count()
    total_users = Utilisateur.objects.count()
    pending_reservations = Reservation.objects.filter(statut='en_attente').count()
    confirmed_reservations = Reservation.objects.filter(statut='confirmee').count()
    finished_reservations = Reservation.objects.filter(statut='terminee').count()
    maintenance_cars = Voiture.objects.filter(statut_vehicule='maintenance').count()
    unverified_licenses = Utilisateur.objects.filter(is_staff=False, permis_valide=False).count()

    # Revenue (confirmed + finished)
    revenue_agg = Reservation.objects.filter(
        statut__in=['confirmee', 'terminee']
    ).aggregate(total=Sum('montant_total'))
    total_revenue = revenue_agg['total'] or Decimal('0.00')

    # Occupancy rate: distinct cars either currently rented today or marked louee
    active_rented_car_ids = set(
        Reservation.objects.filter(
            statut='confirmee',
            date_debut__lte=today,
            date_fin__gte=today,
        ).values_list('voiture_id', flat=True)
    )
    marked_rented_ids = set(
        Voiture.objects.filter(statut_vehicule='louee').values_list('id', flat=True)
    )
    occupied_count = len(active_rented_car_ids | marked_rented_ids)
    usable_cars = max(0, total_cars - maintenance_cars)
    fleet_occupancy_rate = round((occupied_count / usable_cars) * 100, 1) if usable_cars > 0 else 0.0

    recent_reservations = Reservation.objects.select_related('utilisateur', 'voiture').order_by('-date_reservation')[:6]

    status_counts = Reservation.objects.values('statut').annotate(total=Count('id'))
    status_labels = []
    status_values = []
    status_map = dict(Reservation.STATUT_CHOICES)
    for item in status_counts:
        status_labels.append(status_map.get(item['statut'], item['statut']))
        status_values.append(item['total'])

    six_months_ago = timezone.now() - timedelta(days=180)
    monthly_data = (
        Reservation.objects.filter(date_reservation__gte=six_months_ago)
        .annotate(month=TruncMonth('date_reservation'))
        .values('month')
        .annotate(
            total=Count('id'),
            revenue=Sum('montant_total', filter=Q(statut__in=['confirmee', 'terminee'])),
        )
        .order_by('month')
    )

    month_labels = []
    month_values = []
    revenue_values = []
    for item in monthly_data:
        if item['month']:
            month_labels.append(item['month'].strftime('%b %Y'))
            month_values.append(item['total'])
            revenue_values.append(float(item['revenue'] or 0))

    top_cars = (
        Reservation.objects.exclude(statut__in=['annulee', 'refusee'])
        .values('voiture__marque', 'voiture__nom')
        .annotate(total=Count('id'), rev=Sum('montant_total'))
        .order_by('-total')[:5]
    )
    top_cars_labels = [f"{c['voiture__marque']} {c['voiture__nom']}" for c in top_cars]
    top_cars_values = [c['total'] for c in top_cars]

    context = {
        'total_reservations': total_reservations,
        'total_cars': total_cars,
        'total_users': total_users,
        'pending_reservations': pending_reservations,
        'confirmed_reservations': confirmed_reservations,
        'finished_reservations': finished_reservations,
        'maintenance_cars': maintenance_cars,
        'unverified_licenses': unverified_licenses,
        'total_revenue': total_revenue,
        'fleet_occupancy_rate': fleet_occupancy_rate,
        'recent_reservations': recent_reservations,
        'status_labels_json': json.dumps(status_labels),
        'status_values_json': json.dumps(status_values),
        'month_labels_json': json.dumps(month_labels),
        'month_values_json': json.dumps(month_values),
        'revenue_values_json': json.dumps(revenue_values),
        'top_cars_labels_json': json.dumps(top_cars_labels),
        'top_cars_values_json': json.dumps(top_cars_values),
    }
    return render(request, 'admin/dashboard.html', context)


@staff_member_required(login_url='login')
def admin_manage_reservations(request):
    reservations, filter_ctx = _filter_admin_reservations(request)

    paginator = Paginator(reservations, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    users = Utilisateur.objects.order_by('username')
    validated_history = (
        Reservation.objects.select_related('utilisateur', 'voiture')
        .filter(statut='confirmee')
        .order_by('-date_reservation')[:20]
    )

    context = {
        'reservations': page_obj,
        'users': users,
        'validated_history': validated_history,
        **filter_ctx,
    }
    return render(request, 'admin/manage_reservations.html', context)


@staff_member_required(login_url='login')
def admin_export_reservations_csv(request):
    """Export filtered reservations to UTF-8 BOM CSV for Excel/BI tools."""
    reservations, _ = _filter_admin_reservations(request)

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="carrent_reservations.csv"'
    response.write('\ufeff')  # UTF-8 BOM

    writer = csv.writer(response)
    writer.writerow([
        'ID',
        'Client',
        'Email',
        'Permis vérifié',
        'Véhicule',
        'Date début',
        'Date fin',
        'Jours',
        'Options',
        'Montant options (DH)',
        'Montant total (DH)',
        'Statut',
        'Paiement',
    ])

    for res in reservations:
        opts_text = ', '.join(opt['label'] for opt in res.options_details) or '-'
        writer.writerow([
            res.id,
            res.utilisateur.username,
            res.utilisateur.email or '',
            'Oui' if res.utilisateur.permis_valide else 'Non',
            f"{res.voiture.marque} {res.voiture.nom}",
            res.date_debut.isoformat(),
            res.date_fin.isoformat(),
            res.nombre_jours,
            opts_text,
            f"{res.montant_options:.2f}",
            f"{(res.montant_total or Decimal('0.00')):.2f}",
            res.get_statut_display(),
            res.get_statut_paiement_display(),
        ])

    return response


@staff_member_required(login_url='login')
@require_POST
def admin_update_payment_status(request, reservation_id):
    reservation = get_object_or_404(Reservation, id=reservation_id)
    new_status = request.POST.get('statut_paiement', '').strip()
    valid_payments = {choice[0] for choice in Reservation.PAIEMENT_CHOICES}

    if new_status not in valid_payments:
        messages.error(request, "Statut de paiement invalide.")
        return redirect('admin_manage_reservations')

    reservation.statut_paiement = new_status
    reservation.save(update_fields=['statut_paiement'])
    messages.success(
        request,
        f"Paiement de la réservation #{reservation.id} mis à jour : {reservation.get_statut_paiement_display()}.",
    )
    return redirect('admin_manage_reservations')


@staff_member_required(login_url='login')
@require_POST
def admin_validate_reservation(request, reservation_id):
    reservation = get_object_or_404(Reservation, id=reservation_id)

    if reservation.statut != 'en_attente':
        messages.error(request, "Cette réservation ne peut pas être validée.")
        return redirect('admin_manage_reservations')

    with transaction.atomic():
        conflit = Reservation.objects.filter(
            voiture=reservation.voiture,
            statut='confirmee',
            date_debut__lt=reservation.date_fin,
            date_fin__gt=reservation.date_debut,
        ).exclude(id=reservation.id).exists()

        if conflit:
            messages.error(
                request,
                "Impossible de valider : une autre réservation confirmée chevauche ces dates.",
            )
            return redirect('admin_manage_reservations')

        reservation.statut = 'confirmee'
        reservation.save(update_fields=['statut'])

    if not reservation.utilisateur.permis_valide:
        messages.warning(
            request,
            f"Réservation #{reservation.id} validée, mais le permis de {reservation.utilisateur.username} n'est pas encore vérifié !",
        )
    else:
        messages.success(request, "La réservation a été validée avec succès.")
    return redirect('admin_manage_reservations')


@staff_member_required(login_url='login')
@require_POST
def admin_finish_reservation(request, reservation_id):
    reservation = get_object_or_404(Reservation, id=reservation_id)

    if reservation.statut != 'confirmee':
        messages.error(request, "Seule une réservation confirmée peut être marquée comme terminée.")
        return redirect('admin_manage_reservations')

    reservation.statut = 'terminee'
    reservation.save(update_fields=['statut'])
    messages.success(request, f"Réservation #{reservation.id} marquée comme terminée.")
    return redirect('admin_manage_reservations')


@staff_member_required(login_url='login')
@require_POST
def admin_refuse_reservation(request, reservation_id):
    reservation = get_object_or_404(Reservation, id=reservation_id)

    if reservation.statut != 'en_attente':
        messages.error(request, "Seule une réservation en attente peut être refusée.")
        return redirect('admin_manage_reservations')

    motif = request.POST.get('motif', '').strip()
    if not motif:
        messages.error(request, "Veuillez indiquer un motif pour refuser cette réservation.")
        return redirect('admin_manage_reservations')

    reservation.statut = 'refusee'
    reservation.motif_refus = motif
    reservation.save(update_fields=['statut', 'motif_refus'])
    messages.success(request, f"Réservation #{reservation.id} refusée.")
    return redirect('admin_manage_reservations')


@staff_member_required(login_url='login')
def admin_reservation_contract_pdf(request, reservation_id):
    reservation = get_object_or_404(
        Reservation.objects.select_related('utilisateur', 'voiture'),
        id=reservation_id,
    )
    pdf = _build_contract_pdf(reservation)
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="contrat_reservation_{reservation.id}.pdf"'
    return response
