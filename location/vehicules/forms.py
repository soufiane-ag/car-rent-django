from decimal import Decimal
from io import BytesIO
import os
import uuid

from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, UnidentifiedImageError

from .models import Review, Voiture

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def validate_and_process_image(uploaded_file, prefix='voiture', max_size=(1600, 1200)):
    """Validate uploaded image using Pillow and return a safely renamed, optimized file."""
    if not uploaded_file:
        return None

    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Format d'image non supporté. Utilisez JPG, PNG ou WEBP.")

    if uploaded_file.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("L'image ne doit pas dépasser 5 Mo.")

    try:
        uploaded_file.seek(0)
        img = Image.open(uploaded_file)
        img.verify()
        uploaded_file.seek(0)
        img = Image.open(uploaded_file)
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Le fichier téléversé n'est pas une image valide.")

    if img.width > max_size[0] or img.height > max_size[1]:
        img.thumbnail(max_size, Image.Resampling.LANCZOS)

    out_buf = BytesIO()
    if ext == '.png':
        save_fmt = 'PNG'
        content_type = 'image/png'
    elif ext == '.webp':
        save_fmt = 'WEBP'
        content_type = 'image/webp'
    else:
        if img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')
        save_fmt = 'JPEG'
        content_type = 'image/jpeg'
        ext = '.jpg'

    img.save(out_buf, format=save_fmt, quality=88 if save_fmt != 'PNG' else None)
    out_buf.seek(0)

    safe_name = f"{prefix}_{uuid.uuid4().hex[:12]}{ext}"
    return InMemoryUploadedFile(
        out_buf,
        'image',
        safe_name,
        content_type,
        out_buf.getbuffer().nbytes,
        None,
    )


class VoitureForm(forms.ModelForm):
    class Meta:
        model = Voiture
        fields = [
            'marque',
            'nom',
            'prix_par_jour',
            'image',
            'categorie',
            'carburant',
            'transmission',
            'nb_places',
            'nb_portes',
            'annee',
            'reduction_promo',
            'description',
            'equipements',
            'disponible',
            'statut_vehicule',
            'est_promo',
        ]

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and hasattr(image, 'content_type'):
            return validate_and_process_image(image, prefix='voiture')
        return image

    def clean_marque(self):
        marque = (self.cleaned_data.get('marque') or '').strip()
        if not marque:
            raise ValidationError("La marque est obligatoire.")
        return marque

    def clean_nom(self):
        nom = (self.cleaned_data.get('nom') or '').strip()
        if not nom:
            raise ValidationError("Le modèle est obligatoire.")
        return nom

    def clean_prix_par_jour(self):
        prix = self.cleaned_data.get('prix_par_jour')
        if prix is None or prix <= Decimal('0'):
            raise ValidationError("Le prix par jour doit être supérieur à 0.")
        return prix

    def clean_reduction_promo(self):
        reduction = self.cleaned_data.get('reduction_promo')
        if reduction is None:
            return 0
        if reduction < 0 or reduction > 100:
            raise ValidationError("La réduction doit être comprise entre 0 et 100 %.")
        return reduction

    def clean_nb_places(self):
        nb_places = self.cleaned_data.get('nb_places')
        if nb_places is not None and (nb_places < 1 or nb_places > 50):
            raise ValidationError("Le nombre de places doit être compris entre 1 et 50.")
        return nb_places

    def clean_nb_portes(self):
        nb_portes = self.cleaned_data.get('nb_portes')
        if nb_portes is not None and (nb_portes < 1 or nb_portes > 10):
            raise ValidationError("Le nombre de portes doit être compris entre 1 et 10.")
        return nb_portes

    def clean_annee(self):
        annee = self.cleaned_data.get('annee')
        if annee is not None and (annee < 1950 or annee > 2100):
            raise ValidationError("Veuillez saisir une année valide (1950 - 2100).")
        return annee


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['note', 'commentaire']
        widgets = {
            'commentaire': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Partagez votre expérience de conduite...'}),
        }

    def clean_note(self):
        note = self.cleaned_data.get('note')
        if note is None or note < 1 or note > 5:
            raise ValidationError("Veuillez sélectionner une note entre 1 et 5 étoiles.")
        return note

    def clean_commentaire(self):
        text = (self.cleaned_data.get('commentaire') or '').strip()
        if len(text) < 5:
            raise ValidationError("Votre avis doit contenir au moins 5 caractères.")
        return text
