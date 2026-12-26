from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import models as db_models
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    UserRegistrationForm,
    UserLoginForm,
    ProfileUpdateForm,
    AdminAddUserForm,
)
from .models import Utilisateur


def register_user(request):
    if request.user.is_authenticated:
        return redirect('accueil')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Votre compte a été créé avec succès ! Vous pouvez maintenant vous connecter.',
            )
            return redirect('login')
    else:
        form = UserRegistrationForm()

    return render(request, 'register.html', {'form': form})


def login_user(request):
    next_url = request.POST.get('next') or request.GET.get('next') or ''

    if request.user.is_authenticated and request.method == 'GET':
        if request.user.is_superuser or request.user.is_staff:
            return redirect('admin_dashboard')
        return redirect('accueil')

    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)

            if not request.POST.get('remember'):
                request.session.set_expiry(0)

            messages.success(request, f'Bonjour {user.username}, vous êtes connecté !')

            if next_url and url_has_allowed_host_and_scheme(
                url=next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)

            if user.is_superuser or user.is_staff:
                return redirect('admin_dashboard')

            return redirect('accueil')
    else:
        form = UserLoginForm()

    return render(request, 'login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'Vous avez été déconnecté.')
    return redirect('accueil')


@login_required(login_url='login')
def profile(request):
    return render(request, 'profile.html')


@login_required(login_url='login')
def update_profile(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, 'Votre profil a été mis à jour avec succès !')
            return redirect('profile')
    else:
        form = ProfileUpdateForm(instance=request.user)

    return render(request, 'update_profile.html', {'form': form})


def admin_login_redirect(request):
    login_url = reverse('login')
    next_param = request.GET.get('next')
    if next_param:
        return redirect(f"{login_url}?{urlencode({'next': next_param})}")
    return redirect(login_url)


@staff_member_required(login_url='login')
def admin_users_list(request):
    add_form = AdminAddUserForm()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add_user':
            add_form = AdminAddUserForm(request.POST)

            if add_form.is_valid():
                new_user = add_form.save()
                messages.success(
                    request,
                    f"L'utilisateur {new_user.username} a été ajouté avec succès.",
                )
                return redirect('admin_users_list')
            else:
                messages.error(
                    request,
                    "Veuillez corriger les erreurs dans le formulaire d'ajout.",
                )

    users_queryset = Utilisateur.objects.all().order_by('-date_joined')

    q = request.GET.get('q', '').strip()
    if q:
        users_queryset = users_queryset.filter(
            db_models.Q(username__icontains=q) |
            db_models.Q(email__icontains=q) |
            db_models.Q(first_name__icontains=q) |
            db_models.Q(last_name__icontains=q) |
            db_models.Q(telephone__icontains=q)
        )

    is_staff = request.GET.get('is_staff', '').strip()
    if is_staff in ('0', '1'):
        users_queryset = users_queryset.filter(is_staff=(is_staff == '1'))

    is_active = request.GET.get('is_active', '').strip()
    if is_active in ('0', '1'):
        users_queryset = users_queryset.filter(is_active=(is_active == '1'))

    permis_valide = request.GET.get('permis_valide', '').strip()
    if permis_valide in ('0', '1'):
        users_queryset = users_queryset.filter(permis_valide=(permis_valide == '1'))

    paginator = Paginator(users_queryset, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'users': page_obj,
        'total_users': users_queryset.count(),
        'search_q': q,
        'filter_is_staff': is_staff,
        'filter_is_active': is_active,
        'filter_permis_valide': permis_valide,
        'add_form': add_form,
    }

    return render(request, 'admin/users_list.html', context)


@staff_member_required(login_url='login')
@require_POST
def admin_user_toggle_active(request, id):
    user = get_object_or_404(Utilisateur, id=id)

    if user.is_superuser:
        messages.error(request, "Impossible de modifier un superutilisateur.")
    elif user == request.user:
        messages.error(request, "Vous ne pouvez pas désactiver votre propre compte.")
    else:
        user.is_active = not user.is_active
        user.save(update_fields=['is_active'])

        status = "activé" if user.is_active else "désactivé"
        messages.success(request, f"L'utilisateur {user.username} a été {status}.")

    return redirect('admin_users_list')


@staff_member_required(login_url='login')
@require_POST
def admin_user_toggle_staff(request, id):
    user = get_object_or_404(Utilisateur, id=id)

    if user.is_superuser:
        messages.error(request, "Impossible de modifier un superutilisateur.")
    elif user == request.user:
        messages.error(request, "Vous ne pouvez pas modifier votre propre rôle.")
    else:
        user.is_staff = not user.is_staff
        user.save(update_fields=['is_staff'])

        status = "administrateur" if user.is_staff else "utilisateur standard"
        messages.success(request, f"L'utilisateur {user.username} est maintenant {status}.")

    return redirect('admin_users_list')


@staff_member_required(login_url='login')
@require_POST
def admin_user_verify_license(request, id):
    user = get_object_or_404(Utilisateur, id=id)

    if user.is_superuser:
        messages.error(request, "Action non disponible pour un superutilisateur.")
    else:
        user.permis_valide = not user.permis_valide
        user.save(update_fields=['permis_valide'])

        status = "vérifié" if user.permis_valide else "non vérifié"
        messages.success(request, f"Le permis de {user.username} a été marqué comme {status}.")

    return redirect('admin_users_list')


@staff_member_required(login_url='login')
@require_POST
def admin_user_delete(request, id):
    user = get_object_or_404(Utilisateur, id=id)

    if user.is_superuser:
        messages.error(request, "Impossible de supprimer un superutilisateur.")
    elif user == request.user:
        messages.error(request, "Vous ne pouvez pas supprimer votre propre compte.")
    else:
        username = user.username
        user.delete()
        messages.success(request, f"L'utilisateur {username} a été supprimé.")

    return redirect('admin_users_list')
