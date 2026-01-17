from django.db import models
from django.utils import timezone
from datetime import timedelta

class Client(models.Model):
    """Modèle pour les clients"""
    name = models.CharField(max_length=255, verbose_name="Nom du client")
    email = models.EmailField(verbose_name="Email")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Téléphone")
    address = models.TextField(blank=True, verbose_name="Adresse")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Client"
        verbose_name_plural = "Clients"
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class Invoice(models.Model):
    """Modèle pour les factures"""
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('partial', 'Partiellement payée'),
        ('paid', 'Payée'),
        ('overdue', 'Retard de paiement'),
        ('cancelled', 'Annulée'),
    ]

    invoice_number = models.CharField(max_length=100, unique=True, verbose_name="Numéro de facture")
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name='invoices', verbose_name="Client")
    
    # Invoice details
    invoice_date = models.DateField(verbose_name="Date de la facture")
    due_date = models.DateField(verbose_name="Date d'échéance")
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Montant total")
    description = models.TextField(blank=True, verbose_name="Description")
    
    # Payment tracking
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Montant payé")
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending', verbose_name="Statut de paiement")
    last_payment_date = models.DateField(null=True, blank=True, verbose_name="Date du dernier paiement")
    
    # OCR extracted data
    extracted_text = models.TextField(blank=True, verbose_name="Texte extrait par OCR")
    
    # File upload
    invoice_file = models.ImageField(upload_to='invoices/%Y/%m/%d/', verbose_name="Fichier de facture")
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    notes = models.TextField(blank=True, verbose_name="Notes")
    reminder_sent = models.BooleanField(default=False, verbose_name="Rappel envoyé")
    reminder_sent_at = models.DateTimeField(null=True, blank=True, verbose_name="Date d'envoi du rappel")

    class Meta:
        verbose_name = "Facture"
        verbose_name_plural = "Factures"
        ordering = ['-invoice_date']
        indexes = [
            models.Index(fields=['invoice_number']),
            models.Index(fields=['payment_status']),
            models.Index(fields=['due_date']),
        ]

    def __str__(self):
        return f"{self.invoice_number} - {self.client.name}"

    @property
    def remaining_amount(self):
        """Calcule le montant restant à payer"""
        return self.total_amount - self.paid_amount

    @property
    def is_overdue(self):
        """Vérifie si la facture est en retard"""
        return timezone.now().date() > self.due_date and self.payment_status != 'paid'

    @property
    def days_until_due(self):
        """Nombre de jours jusqu'à l'échéance"""
        delta = self.due_date - timezone.now().date()
        return delta.days

    @property
    def days_overdue(self):
        """Nombre de jours de retard (valeur absolue)"""
        return abs(self.days_until_due) if self.is_overdue else 0


class Payment(models.Model):
    """Modèle pour les paiements"""
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='payments', verbose_name="Facture")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Montant payé")
    payment_date = models.DateField(verbose_name="Date du paiement")
    payment_method = models.CharField(
        max_length=50,
        choices=[
            ('bank_transfer', 'Virement bancaire'),
            ('check', 'Chèque'),
            ('cash', 'Espèces'),
            ('credit_card', 'Carte de crédit'),
            ('other', 'Autre'),
        ],
        verbose_name="Méthode de paiement"
    )
    reference = models.CharField(max_length=200, blank=True, verbose_name="Référence de paiement")
    notes = models.TextField(blank=True, verbose_name="Notes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Paiement"
        verbose_name_plural = "Paiements"
        ordering = ['-payment_date']

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.amount}DH - {self.payment_date}"

    def save(self, *args, **kwargs):
        """Met à jour le statut de paiement de la facture"""
        super().save(*args, **kwargs)
        self.invoice.paid_amount = sum(p.amount for p in self.invoice.payments.all())
        
        # Update payment status
        if self.invoice.paid_amount >= self.invoice.total_amount:
            self.invoice.payment_status = 'paid'
        elif self.invoice.paid_amount > 0:
            self.invoice.payment_status = 'partial'
        
        # Check if overdue
        if self.invoice.is_overdue and self.invoice.payment_status != 'paid':
            self.invoice.payment_status = 'overdue'
        
        self.invoice.last_payment_date = self.payment_date
        self.invoice.save()


class EmailReminder(models.Model):
    """Modèle pour les rappels d'e-mail"""
    REMINDER_TYPE_CHOICES = [
        ('overdue', 'Facture en retard'),
        ('upcoming', 'Échéance à venir'),
        ('payment_confirmation', 'Confirmation de paiement'),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='email_reminders', verbose_name="Facture")
    recipient = models.EmailField(verbose_name="Destinataire")
    reminder_type = models.CharField(max_length=50, choices=REMINDER_TYPE_CHOICES, verbose_name="Type de rappel")
    subject = models.CharField(max_length=255, verbose_name="Sujet")
    message = models.TextField(verbose_name="Message")
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name="Date d'envoi")
    is_sent = models.BooleanField(default=False, verbose_name="Envoyé")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Rappel d'e-mail"
        verbose_name_plural = "Rappels d'e-mail"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.reminder_type} - {self.invoice.invoice_number}"
