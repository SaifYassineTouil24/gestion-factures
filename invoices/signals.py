"""Signaux Django pour automatiser les actions"""
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Payment
from .tasks import send_payment_confirmation_email


@receiver(post_save, sender=Payment)
def on_payment_created(sender, instance, created, **kwargs):
    """Envoie une confirmation d'e-mail quand un paiement est créé"""
    if created:
        # Envoyer la confirmation de paiement de manière asynchrone
        send_payment_confirmation_email.delay(instance.id)
