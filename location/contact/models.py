from django.db import models

class ContactMessage(models.Model):
    STATUS_CHOICES = [
        ('non_lu', 'Non lu'),
        ('lu', 'Lu'),
        ('traite', 'Traité'),
    ]
    
    nom = models.CharField(max_length=100)
    email = models.EmailField()
    sujet = models.CharField(max_length=200)
    message = models.TextField()
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='non_lu')
    date_envoi = models.DateTimeField(auto_now_add=True)
    date_lecture = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.nom} - {self.sujet[:50]}"
    
    class Meta:
        ordering = ['-date_envoi']
        verbose_name = "Message de contact"
        verbose_name_plural = "Messages de contact"