from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ContactForm
from .models import ContactMessage


def contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Votre message a été envoyé avec succès ! Nous vous répondrons dans les plus brefs délais.',
            )
            return redirect('contact')
    else:
        form = ContactForm()

    return render(request, 'contact.html', {'form': form})


@staff_member_required(login_url='login')
def admin_messages(request):
    messages_qs = ContactMessage.objects.all()

    status_filter = request.GET.get('status', '').strip()
    valid_statuses = {choice[0] for choice in ContactMessage.STATUS_CHOICES}
    if status_filter in valid_statuses:
        messages_qs = messages_qs.filter(status=status_filter)
    else:
        status_filter = ''

    paginator = Paginator(messages_qs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'contact_messages': page_obj,
        'status_filter': status_filter,
        'total_messages': ContactMessage.objects.count(),
        'unread_count': ContactMessage.objects.filter(status='non_lu').count(),
    }
    return render(request, 'admin_messages.html', context)


@staff_member_required(login_url='login')
@require_POST
def admin_message_update_status(request, id):
    msg = get_object_or_404(ContactMessage, id=id)
    new_status = request.POST.get('status', '').strip()

    if new_status not in ('lu', 'traite'):
        messages.error(request, "Statut de message invalide.")
        return redirect('admin_messages')

    msg.status = new_status
    if msg.date_lecture is None:
        msg.date_lecture = timezone.now()
    msg.save(update_fields=['status', 'date_lecture'])

    label = 'lu' if new_status == 'lu' else 'traité'
    messages.success(request, f"Message #{msg.id} marqué comme {label}.")
    return redirect('admin_messages')


@staff_member_required(login_url='login')
@require_POST
def admin_message_delete(request, id):
    msg = get_object_or_404(ContactMessage, id=id)
    msg_id = msg.id
    msg.delete()
    messages.success(request, f"Message #{msg_id} supprimé avec succès.")
    return redirect('admin_messages')
