from .models import ContactMessage


def unread_messages_count(request):
    """Expose unread contact message count on admin pages."""
    user = getattr(request, 'user', None)
    if user and user.is_authenticated and user.is_staff:
        return {'unread_count': ContactMessage.objects.filter(status='non_lu').count()}
    return {'unread_count': 0}
